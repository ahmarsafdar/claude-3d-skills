# The user's 3D asset quality guide

Given by the user on 2026-11-15, with the rule: when a project starts, search the free 3D assets across the internet
(CGTrader, Sketchfab, TurboSquid, and the free-model sites Dreemar lists), use the best model found, and build a model
only when the needed one isn't there. This is their guide, tidied for reading (page clutter removed). The workflow
that applies it is in SKILL.md, step 3b; the tools are `asset_search.py` (search) and `asset_check.py` (inspect and
score).

## 1. The 10 attributes of a high-quality 3D model

1. **Geometry and topology.** The model should have clean geometry, properly distributed polygons, and no strange
   distortions.
   - Good: clean topology, smooth curves, proper edge loops.
   - Bad: broken faces, stretched polygons, messy geometry.
2. **Texture quality.** Textures give the model its surface appearance.
   - Good: high-resolution, detailed, realistic textures.
   - Bad: blurry, stretched, pixelated textures.
   - Look for 2K, 4K or 8K textures when appropriate.
3. **Materials and shaders.** Materials determine how an object reacts to light.
   - Good: realistic roughness, reflections, metallic properties and transparency.
   - Bad: plastic-looking surfaces, incorrect reflections, flat colours.
4. **Proportions and anatomy.** Especially important for humans, animals, vehicles and machinery.
   - Good: accurate dimensions and natural proportions.
   - Bad: deformed anatomy, unrealistic shapes and inconsistent scale.
5. **UV mapping.** UV mapping determines how textures fit onto geometry.
   - Good: proper UV islands with minimal distortion.
   - Bad: overlapping or stretched UVs and visible texture seams.
6. **Fine details.** Small details make a huge difference in realism.
   - Good: bevels, seams, bolts, scratches, stitching and surface variation.
   - Bad: basic shapes with no secondary details.
7. **Polygon optimisation.** More polygons don't automatically mean better quality.
   - Good: enough polygons to preserve the silhouette and details.
   - Bad: too few polygons causing visible edges, or excessive polygons with no visual benefit.
8. **Rigging and deformation.** Important for animated characters and objects.
   - Good: proper skeleton, weights and natural deformation.
   - Bad: broken joints, mesh collapsing during movement.
9. **Lighting compatibility.** A model should look good under different lighting conditions.
   - Good: materials respond naturally to lighting.
   - Bad: appearance depends on baked-in lighting or reflections.
10. **File organisation and compatibility.**
    - Good: organised objects, named materials, correct scale and clean export.
    - Bad: missing textures, broken dependencies, messy object hierarchy.

## 2. Where to find professional 3D models

| Site | Best for |
|---|---|
| Sketchfab | Visual inspection: rotate and inspect models in 3D before downloading. Characters, animals, vehicles, objects |
| CGTrader | Professional assets: high-detail models, free and paid. Search for PBR, rigged and animated models |
| Poly Haven | The best free assets: curated models, textures and HDRIs, all CC0. Realistic environments and objects |
| BlenderKit | Searched from inside Blender: materials, scenes, models, brushes; free and paid |
| TurboSquid | Professional visualisation: detailed vehicles, machinery, characters and props; premium work |

Also from Dreemar's list of free-model sites: Free3D, Smithsonian Open Access (CC0 museum scans), CadNav, Pikbest.

## 3. How to judge a model before downloading

Don't judge a model by its thumbnail.
1. **Check the 3D preview.** Rotate it 360 degrees; inspect the front, back, sides and bottom.
2. **Zoom into details.** Look for rough edges, missing geometry, strange surfaces and unnatural proportions.
3. **Check the wireframe.** Look for clean geometry and enough polygons where they're needed.
4. **Check the textures.** Confirm the texture maps are included, not just a beautiful preview render.
5. **Check the materials.** Look for PBR materials: Base Color, Roughness, Metallic and Normal maps.
6. **Check the file format.** For Blender, prefer .blend, .fbx, .obj or .glb, depending on the workflow.
7. **Check the licence.** Commercial YouTube use must be allowed: a free download doesn't automatically mean
   commercial permission.

Useful search terms:

| What you need | Search keywords |
|---|---|
| Realistic object | photorealistic 3D model |
| Detailed model | high-poly 3D model |
| Animated character | fully rigged character |
| Realistic surfaces | PBR textured model |
| Blender model | Blender-ready asset |
| Game-quality asset | game-ready optimized model |
| Detailed environment | production-ready environment |

## 4. The 100-point quality score

| Attribute | Weight |
|---|---|
| Geometry and topology | 15 |
| Texture resolution and quality | 15 |
| Materials and shaders | 15 |
| Realistic proportions | 15 |
| Fine details | 10 |
| UV mapping | 10 |
| Lighting compatibility | 5 |
| Polygon optimisation | 5 |
| Rigging and animation readiness | 5 |
| File organisation | 5 |
| **Total** | **100** |

- **90–100, excellent:** production-ready, premium quality.
- **80–89, very good:** suitable for professional videos.
- **65–79, average:** may need material or geometry improvements.
- **Below 65, poor:** avoid unless it serves a specific purpose.

This is a suggested evaluation framework, not an industry standard.

## 5. Good against poor

- **Good:** detailed geometry, natural proportions, realistic materials, fine surface details.
- **Poor:** blocky geometry, unnatural proportions, flat materials, missing details.

## 6. The best model depends on the video

| Asset type | What to prioritise |
|---|---|
| Human characters | Anatomy, facial details, rigging |
| Animals | Realistic anatomy, fur, skin and proportions |
| Cars and vehicles | Accurate geometry, reflections, interiors |
| Buildings | Architectural accuracy, materials and details |
| Machinery | Mechanical accuracy, moving components |
| Environment | Textures, vegetation, terrain and lighting |
| Everyday objects | Silhouette, materials and surface details |

A static object doesn't need rigging. A highly detailed model that appears for two seconds may not need millions of
polygons. Prioritise models that look excellent in close-up shots: the camera moves, zooms and cinematic angles
expose imperfections thumbnails hide.

## 7. The checklist, before any asset goes into the Blender project

- [ ] The model looks good from every angle.
- [ ] The geometry is clean and has no visible defects.
- [ ] Textures are sharp and properly mapped.
- [ ] PBR materials are included or easy to create.
- [ ] Proportions and dimensions are realistic.
- [ ] Fine details are present where needed.
- [ ] The polygon count is appropriate for the scene.
- [ ] The model works with the Blender version (5.2 on this Mac).
- [ ] Rigging and animation work, if required.
- [ ] The licence allows the intended YouTube use.
