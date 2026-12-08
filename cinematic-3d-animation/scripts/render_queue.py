"""Starts a video render only when no other video render is running, so renders go one at a time, in the order they
were queued. The user's rule (2026-11-14): if a render is already going, the next video must not be sent to render;
once that render finishes, the next one starts.

    python3 render_queue.py [--name LABEL] [--poll 30] -- COMMAND...
    e.g. python3 render_queue.py --name tsunami -- caffeinate -is blender -b scene.blend --factory-startup \\
             -P render_setup.py -P render_guard.py -s 1 -e 5386 -a
    python3 render_queue.py --status             what is rendering now, and what is waiting (only reads: it makes
                                                 no folder and removes no ticket)

A video render counts as running when a Blender process renders in the background with -a (a whole film or a frame
range), whoever started it: this queue, another session, or a person. Each queued job takes a ticket in
~/.render_queue. The oldest live ticket starts first, once nothing renders. It keeps its ticket until its render
ends, so two waiting jobs never start together, and a render that takes a few seconds to appear in the process list
is still counted.
It prints a line when it starts waiting (then every 10 minutes, and whenever the render ahead changes) and when it
starts. It exits with the render's own exit status. Start it from a background shell: it lasts as long as the wait
plus the render.
Stopping the queue while it waits gives up its place. Stopping it while its render runs kills the render too (this
docstring said the opposite until 2026-11-15). Stopping the Claude Code background task that ran it killed its
Blender and caffeinate. A plain kill (SIGTERM) does the same: the queue then exits through subprocess.call, which
SIGKILLs its child, and that child is Blender, because caffeinate hands its process to Blender (ps shows
render_queue -> Blender -> caffeinate). Only SIGKILL to the queue alone leaves the render running (and still
counted). To stop or restart a render, stop its Blender by PID and check ps; render_watchdog.py restarts a hung one
by itself.
For tests, RENDER_QUEUE_DIR sets another ticket folder and RENDER_QUEUE_ONLY (a regular expression) counts only
renders whose command matches it, so a test can run beside real renders.
Not counted: single frames (-f), stills and renders a Python script starts by itself (unless they came through
this queue). They are short; still, keep extra Blender jobs off the machine during a film render (extra jobs
beside film renders cut their speed 3-20x on this Mac).
"""
import os, re, signal, subprocess, sys, time

QDIR = os.environ.get("RENDER_QUEUE_DIR") or os.path.expanduser("~/.render_queue")
ONLY = os.environ.get("RENDER_QUEUE_ONLY")          # tests: count only renders whose command matches this


def ps():
    out = subprocess.run(["ps", "-axww", "-o", "pid=,lstart=,command="], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        m = re.match(r"\s*(\d+)\s+(\w{3} \w{3}\s+\d+ [\d:]{8} \d{4})\s+(.*)", line)
        if m:
            try:
                start = time.mktime(time.strptime(re.sub(r"\s+", " ", m.group(2)), "%a %b %d %H:%M:%S %Y"))
            except ValueError:
                continue
            rows.append((int(m.group(1)), start, m.group(3)))
    return rows


def video_renders(exclude=()):
    """[(pid, start time, command)] of background Blender processes rendering with -a (Blender's own arguments,
    before any "--")."""
    found = []
    for pid, start, cmd in ps():
        tok = cmd.split()
        if not tok or os.path.basename(tok[0]).lower() != "blender" or pid in exclude:
            continue
        own = tok[:tok.index("--")] if "--" in tok else tok
        if ("-b" in own or "--background" in own) and ("-a" in own or "--render-anim" in own) and \
                (not ONLY or re.search(ONLY, cmd)):
            found.append((pid, start, cmd))
    return found


def cwd(pid):
    out = subprocess.run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
    return next((l[1:] for l in out.splitlines() if l.startswith("n")), "?")


def describe(pid, start, cmd):
    rng = re.search(r"-s (\d+) -e (\d+)", cmd)
    scene = next((t for t in cmd.split() if t.endswith(".blend")), "?")
    return (f"pid {pid} since {time.strftime('%H:%M', time.localtime(start))}: {cwd(pid).replace(os.path.expanduser('~'), '~')}"
            f" {scene}" + (f" frames {rng.group(1)}-{rng.group(2)}" if rng else ""))


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def tickets(tidy=True):
    """Live tickets, oldest first, as (path, pid, text). The queue itself (tidy) makes the folder and removes stale
    tickets (their queue process gone); --status (tidy=False) only reads: until 2026-12-06 a look at the queue made
    the folder and deleted tickets. A ticket whose job ends while this reads is skipped (it was the job's to remove)."""
    if not tidy and not os.path.isdir(QDIR):
        return []
    os.makedirs(QDIR, exist_ok=True)
    live = []
    for n in sorted(os.listdir(QDIR)):
        m = re.match(r"([\d.]+)_(\d+)\.ticket$", n)
        if not m:
            continue
        path, pid = os.path.join(QDIR, n), int(m.group(2))
        if alive(pid):
            try:
                live.append((path, pid, open(path).read().strip()))
            except FileNotFoundError:
                pass
        elif tidy:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
    return live


def status():
    rs = video_renders()
    print(f"rendering now: {len(rs)}")
    for r in rs:
        print("  ", describe(*r))
    ts = tickets(tidy=False)
    print(f"queued: {len(ts)}")
    for path, pid, text in ts:
        print("  ", text.splitlines()[0] if text else path)


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["--status"]:
        return status()
    if "--" not in argv:
        sys.exit(__doc__)
    k = argv.index("--")
    opts, cmd = argv[:k], argv[k + 1:]
    name = opts[opts.index("--name") + 1] if "--name" in opts else os.path.basename(os.getcwd())
    poll = float(opts[opts.index("--poll") + 1]) if "--poll" in opts else 30.0
    # --at EPOCH: take the ticket with that time instead of now, to keep the place of a ticket this job replaces
    # (e.g. a range-by-range render re-queued as one slot keeps the time its waiting range had queued at)
    at = float(opts[opts.index("--at") + 1]) if "--at" in opts else time.time()
    if not cmd:
        sys.exit("render_queue.py: give the render command after --")
    os.makedirs(QDIR, exist_ok=True)
    me = os.path.join(QDIR, f"{at:.6f}_{os.getpid()}.ticket")
    with open(me, "w") as fh:
        fh.write(f"{name}: queued {time.strftime('%H:%M')} in {os.getcwd()}\n{' '.join(cmd)}\n")

    def give_up(*_):
        try:
            os.remove(me)
        except FileNotFoundError:
            pass
        sys.exit(130)
    signal.signal(signal.SIGTERM, give_up)
    signal.signal(signal.SIGINT, give_up)

    last_said, last_key = 0.0, None
    while True:
        ts = tickets()
        ahead = [t for t in ts if t[0] < me]
        running = video_renders()
        if not ahead and not running:
            break
        key = (tuple(r[0] for r in running), len(ahead))
        if key != last_key or time.time() - last_said > 600:
            what = "; ".join(describe(*r) for r in running) or "nothing yet (a queued job is starting)"
            print(f"RENDER QUEUE {time.strftime('%H:%M:%S')}: {name} waits. Rendering: {what}. "
                  f"{len(ahead)} queued ahead.", flush=True)
            last_said, last_key = time.time(), key
        time.sleep(poll)

    print(f"RENDER QUEUE {time.strftime('%H:%M:%S')}: {name} starts: {' '.join(cmd)}", flush=True)
    with open(me, "a") as fh:
        fh.write(f"started {time.strftime('%H:%M')}\n")
    signal.signal(signal.SIGINT, signal.SIG_IGN)       # Ctrl-C now goes to the render alone
    try:
        rc = subprocess.call(cmd)
    finally:
        try:
            os.remove(me)
        except FileNotFoundError:
            pass
    print(f"RENDER QUEUE {time.strftime('%H:%M:%S')}: {name} finished (exit {rc})", flush=True)
    sys.exit(rc)


main()
