"""Keeps a long headless film render going through a GPU hang. It runs the render command (a render_queue.py
command, so renders still go one at a time) and watches the frames folder. When no new frame has appeared for
--stall seconds and the render's Blender has used no CPU for --idle seconds, it reads where that Blender's main thread
waits (`sample`). Unless a script is waiting there on purpose, it stops that Blender (the exact PID, looked for only
among this command's own child processes) and runs the command again, which resumes at the first missing frame.

    python3 render_watchdog.py --frames DIR [--pattern f_####.png] [--first F] [--total L] [--stall 300]
        [--idle 120] [--poll 30] [--tries 6] -- python3 render_queue.py --name FILM -- RENDER COMMAND...
    e.g. python3 $SKILL/scripts/render_watchdog.py --frames renders/frames -- \\
             python3 $SKILL/scripts/render_queue.py --name fire -- caffeinate -is blender -b scenes/film.blend \\
             --factory-startup -P scripts/render_setup.py -P $SKILL/scripts/render_guard.py -s 1 -e 4368 -a

  --frames    the folder the frames are written to; --pattern their file name, with Blender's #### (or {:04d}) where
              the frame number goes (default f_####.png).
  --first, --total   the first and the last frame to finish (default: the -s and -e in the Blender command; first 1).
  --stall     seconds without a new frame before it counts as a stall (default 300).
  --idle      seconds the render's Blender must also have used no CPU, under 0.5 s in all (default 120).
  --poll      seconds between looks (default 30).
  --tries     runs in all (default 6). A frame that stalls 3 times makes it give up.
Exit status: 0 once every frame from first to total is on disk; 1 when it gives up; the command's own status when the
render ends by itself with frames missing (render_guard refusing the settings, a crash), which is not restarted.

Why (2026-11-15): the fire film's EEVEE render froze on frame 2297, 4.5 h in, for 9 minutes with no error. Blender
sat in state S with its CPU time not moving, the log ending at "Rendering 1 / 32 samples". `sample PID` showed the
main thread in eevee::ShadowModule::shadow_update_finished -> gpu::MTLStorageBuf::read -> usleep: a GPU readback whose
fence never signals. It doesn't recover by itself. Killing that PID and running the same command again resumed at
the first missing frame, with no visible jump.

The render must skip frames already on disk: scene.render.use_overwrite = False in the render setup. Without it every
restart renders from the first frame again. Before each run the watchdog deletes the leftovers of an interrupted
frame in the range (an empty file, which is what Blender's placeholders leave, or a PNG cut off before its end),
because Blender would skip them as done.

Not stalls, left running:
- the render waiting in render_queue.py: there is no Blender yet;
- a slow frame: a working Blender uses CPU;
- a script's own wait: render_guard.py pausing for power or for an older render, or a project's render setup pausing
  on battery. That looks just like a hang (no new frame, no CPU), so before stopping anything the watchdog samples
  the Blender's stack: a main thread inside Python is a script waiting, and the stall clock starts again. If the
  stack can't be read, it leaves the render alone while the Mac is on battery or under 12 % (where the guards pause).
Each stall's stack is saved next to the frames folder, as watchdog_stall_f<frame>_pid<pid>.txt.

A restart goes through the queue again with a new ticket, so a render queued in the meantime goes first. Expect
stopping the watchdog's background task to kill its render too: stopping a task that ran render_queue.py did (see
render_queue.py). To stop a render, stop its Blender by PID.
"""
import os, re, signal, subprocess, sys, tempfile, time

PNG_END = b"IEND\xaeB`\x82"                         # the last 8 bytes of every complete PNG
PY_WAIT = ("PyEval_EvalFrameDefault", "PyEval_EvalCode", "bpy_app_generic_callback", "time_sleep")


def log(msg):
    print(f"WATCHDOG {time.strftime('%H:%M:%S')}: {msg}", flush=True)


def usage(msg):
    sys.exit(f"render_watchdog.py: {msg}\n\n{__doc__}")


def blender_args(cmd):
    """Blender's own arguments in a command: after the blender executable, before Blender's "--"."""
    for i, t in enumerate(cmd):
        if os.path.basename(t).lower() == "blender":
            rest = cmd[i + 1:]
            return rest[:rest.index("--")] if "--" in rest else rest
    return []


def value_after(args, *names):
    for n in names:
        if n in args and args.index(n) + 1 < len(args):
            return args[args.index(n) + 1]
    return None


def as_int(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def name_format(pattern):
    """'f_####.png' (Blender's #s; the last run of them is the frame number) or 'f_{:04d}.png' -> a str.format
    pattern."""
    if "{" in pattern:
        return pattern
    runs = list(re.finditer(r"#+", pattern))
    if not runs:
        usage("--pattern needs #### (or {:04d}) where the frame number goes")
    s, e = runs[-1].span()
    esc = lambda t: t.replace("{", "{{").replace("}", "}}")
    return f"{esc(pattern[:s])}{{:0{e - s}d}}{esc(pattern[e:])}"


class Job:
    def __init__(self, argv):
        if "--" not in argv or argv.index("--") == len(argv) - 1:
            usage("give the render command after --")
        cut = argv.index("--")
        opts, self.cmd = argv[:cut], argv[cut + 1:]
        known = ("--frames", "--pattern", "--first", "--total", "--last", "--stall", "--idle", "--poll", "--tries")
        for o in opts[::2]:
            if o not in known:
                usage(f"unknown option {o}")

        def opt(name, default=None, cast=str):
            if name not in opts:
                return default
            try:
                return cast(opts[opts.index(name) + 1])
            except (IndexError, ValueError):
                usage(f"{name} needs a value")

        self.frames = opt("--frames")
        if not self.frames:
            usage("give --frames, the folder the frames are written to")
        self.fmt = name_format(opt("--pattern", "f_####.png"))
        self.ext = os.path.splitext(self.fmt.format(1))[1]
        bargs = blender_args(self.cmd)
        first = opt("--first", None, int)
        self.first = first if first is not None else (as_int(value_after(bargs, "-s", "--frame-start")) or 1)
        last = opt("--total", None, int)
        last = last if last is not None else opt("--last", None, int)
        last = last if last is not None else as_int(value_after(bargs, "-e", "--frame-end"))
        if last is None:
            usage("give --total (the last frame), or put -s and -e in the Blender command")
        if last < self.first:
            usage(f"the last frame ({last}) comes before the first ({self.first})")
        self.last = last
        self.stall = opt("--stall", 300.0, float)
        self.idle = opt("--idle", 120.0, float)
        self.poll = opt("--poll", 30.0, float)
        self.tries = opt("--tries", 6, int)
        try:                                        # render_guard's own low mark, after Blender's "--"
            self.low = float(value_after(self.cmd, "--low") or 12)
        except ValueError:
            self.low = 12.0

    def path(self, f):
        return os.path.join(self.frames, self.fmt.format(f))


def frame_ok(path):
    """A finished frame: not empty (a placeholder), and a PNG ends with its IEND chunk (not cut off mid-write)."""
    try:
        if os.path.getsize(path) == 0:
            return False
        if path.lower().endswith(".png"):
            with open(path, "rb") as fh:
                fh.seek(-8, os.SEEK_END)
                return fh.read(8) == PNG_END
        return True
    except OSError:
        return False


def first_missing(job):
    for f in range(job.first, job.last + 1):
        if not frame_ok(job.path(f)):
            return f
    return None


def clear_leftovers(job):
    """Deletes unfinished frame files in the range (empty placeholders, PNGs cut off), which Blender would skip."""
    gone = []
    for f in range(job.first, job.last + 1):
        p = job.path(f)
        if os.path.lexists(p) and not frame_ok(p):
            try:
                os.remove(p)
                gone.append(f)
            except OSError:
                pass
    if gone:
        log(f"deleted {len(gone)} unfinished frame file(s), empty or cut off, so they render again: "
            f"{', '.join(map(str, gone[:20]))}{' ...' if len(gone) > 20 else ''}")


def newest(job):
    """Modification time of the newest frame file in the folder (0 if none yet)."""
    best = 0.0
    try:
        with os.scandir(job.frames) as it:
            for e in it:
                if e.name.endswith(job.ext):
                    try:
                        best = max(best, e.stat().st_mtime)
                    except OSError:
                        pass
    except OSError:
        pass
    return best


def cpu_seconds(t):
    days = 0
    if "-" in t:
        d, t = t.split("-", 1)
        days = int(d)
    s = 0.0
    for part in t.split(":"):
        s = s * 60 + float(part)
    return s + days * 86400


def is_render(command):
    """A Blender process rendering with -a (Blender's own arguments, before any "--")."""
    tok = command.split()
    own = tok[:tok.index("--")] if "--" in tok else tok
    return bool(tok) and os.path.basename(tok[0]).lower() == "blender" and ("-a" in own or "--render-anim" in own)


def renders_under(root):
    """[(pid, cpu seconds)] of the Blender processes rendering with -a among root's descendants, nearest first;
    None when ps can't be read."""
    try:
        out = subprocess.run(["ps", "-axww", "-o", "pid=,ppid=,time=,command="], capture_output=True, text=True,
                             timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    rows, kids = {}, {}
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) < 4:
            continue
        try:
            pid, ppid, cpu = int(parts[0]), int(parts[1]), cpu_seconds(parts[2])
        except ValueError:
            continue
        rows[pid] = (cpu, parts[3])
        kids.setdefault(ppid, []).append(pid)
    if not rows:
        return None
    found, todo, seen = [], [root], {root}
    while todo:
        for c in kids.get(todo.pop(0), []):
            if c not in seen:
                seen.add(c)
                todo.append(c)
                if is_render(rows[c][1]):
                    found.append((c, rows[c][0]))
    return found


def mine(pid, root):
    """True while pid is a Blender rendering under root, False once it isn't, None when ps can't be read."""
    found = renders_under(root)
    return None if found is None else pid in dict(found)


def sample_stack(pid):
    """`sample`'s report of where each thread of the process waits (a 1 s sample), or None if it can't be read."""
    fd, path = tempfile.mkstemp(prefix=f"render_watchdog_{pid}_", suffix=".txt")
    os.close(fd)
    try:
        subprocess.run(["sample", str(pid), "1", "-mayDie", "-file", path], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=180)
        with open(path, errors="replace") as fh:
            text = fh.read()
        return text if "Call graph:" in text else None
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def main_thread(text):
    """The main thread's part of sample's call graph (the thread on com.apple.main-thread, else the first one)."""
    lines = text.split("Call graph:", 1)[-1].splitlines()
    heads = [i for i, l in enumerate(lines) if re.match(r"\s*\d+\s+Thread_", l)]
    if not heads:
        return ""
    pick = next((i for i in heads if "com.apple.main-thread" in lines[i]), heads[0])
    out = []
    for l in lines[pick:]:
        if out and (not l.strip() or re.match(r"\s*\d+\s+Thread_", l)):
            break
        out.append(l)
    return "\n".join(out)


def power_pause(job):
    """Where the guards may be pausing for power (on battery, or under the low mark), for when the stack can't be
    read; None otherwise."""
    try:
        out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"(\d+)%;", out)
    pct = int(m.group(1)) if m else 100
    if "Battery Power" in out:
        return f"the Mac is on battery ({pct} %)"
    if pct < job.low:
        return f"the charge is {pct} %, under {job.low:g} %"
    return None


def save_stack(job, stack, label, pid):
    if not stack:
        return None
    path = os.path.join(os.path.dirname(os.path.abspath(job.frames)), f"watchdog_stall_f{label}_pid{pid}.txt")
    try:
        with open(path, "w") as fh:
            fh.write(stack)
        return path
    except OSError:
        return None


def stop(pid, root):
    """SIGTERM, then SIGKILL 20 s later, each sent only while pid is still a Blender rendering under root (checked
    just before). True once it has gone."""
    for sig, grace in ((signal.SIGTERM, 20), (signal.SIGKILL, 10)):
        state = mine(pid, root)
        if state is False:
            return True
        if state:
            if sig == signal.SIGKILL:
                log(f"pid {pid} is still there 20 s after SIGTERM; sending SIGKILL")
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                return True
        for _ in range(grace):
            time.sleep(1)
            if mine(pid, root) is False:
                return True
    return mine(pid, root) is False


def watch(job, proc, stalls):
    """Watches one run of the command. Returns (True, frame) after stopping a stalled Blender, (False, None) when the
    run ends by itself."""
    seen, seen_at, hist = None, 0.0, []
    while proc.poll() is None:
        time.sleep(job.poll)
        found = renders_under(proc.pid)
        now = time.time()
        if not found:                               # waiting in the queue, between commands, or ps unreadable
            seen, hist = None, []
            continue
        bpid, cpu = found[0]
        if bpid != seen:
            seen, seen_at, hist = bpid, now, []
        hist = [(t, c) for t, c in hist if now - t <= job.idle + 2 * job.poll] + [(now, cpu)]
        idle = now - hist[0][0] >= job.idle and hist[-1][1] - hist[0][1] < 0.5
        quiet = now - max(newest(job), seen_at)
        if quiet <= job.stall or not idle:
            continue
        frame, last_frame = first_missing(job), newest(job)
        stack = sample_stack(bpid)
        main = main_thread(stack) if stack else ""
        if not main:                                # no thread in it: the process ended or couldn't be read
            stack = None
        now_found = renders_under(proc.pid)
        if newest(job) > last_frame or not now_found or dict(now_found).get(bpid) is None or \
                dict(now_found)[bpid] - cpu >= 0.5:
            continue                                # it moved on while being sampled: a frame, CPU, or it ended
        what = f"no new frame for {f'{quiet / 60:.1f} min' if quiet >= 120 else f'{quiet:.0f} s'} and no CPU use"
        if any(s in main for s in PY_WAIT):
            log(f"{what}, but Blender's main thread is in a Python script, waiting on purpose (render_guard or the "
                f"render setup: for power, or for an older render): not a stall")
            seen_at = time.time()
            continue
        if not stack:
            why = power_pause(job)
            if why:
                log(f"{what}; Blender's stack can't be read and {why}, where the guards pause: not counted as a "
                    f"stall")
                seen_at = time.time()
                continue
        label = frame if frame is not None else "end"
        stalls[label] = stalls.get(label, 0) + 1
        saved = save_stack(job, stack, label, bpid)
        where = (" (main thread in a Metal GPU readback: the known EEVEE hang)"
                 if re.search(r"MTLStorageBuf|shadow_update_finished", main) else "")
        log(f"render stalled on frame {label}: {what}{where}; stopping its Blender, pid {bpid} (stall "
            f"{stalls[label]} on this frame)" + (f"; stack saved to {saved}" if saved else ""))
        if not stop(bpid, proc.pid):
            log(f"pid {bpid} is still there after SIGKILL; giving up")
            sys.exit(1)
        return True, label
    return False, None


def main():
    job = Job(sys.argv[1:])
    if not any(os.path.basename(t) == "render_queue.py" for t in job.cmd):
        log("note: this command doesn't go through render_queue.py; video renders go one at a time, through the "
            "queue")
    stalls, status = {}, 1
    for run in range(1, job.tries + 1):
        clear_leftovers(job)
        first = first_missing(job)
        if first is None:
            log(f"all frames {job.first}-{job.last} are there")
            return 0
        log(f"run {run}: first missing frame {first} of {job.first}-{job.last}")
        proc = subprocess.Popen(job.cmd)
        stalled, label = watch(job, proc, stalls)
        status = proc.wait()
        if first_missing(job) is None:
            log(f"all frames {job.first}-{job.last} are there")
            return 0
        if not stalled:
            log(f"render ended by itself (exit {status}) with frame {first_missing(job)} missing; not restarting")
            return status or 1
        if stalls[label] >= 3:
            log(f"frame {label} stalled 3 times; giving up")
            return 1
    log(f"used all {job.tries} runs; frame {first_missing(job)} still missing")
    return status or 1


if __name__ == "__main__":
    sys.exit(main())
