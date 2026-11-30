# Body surface and bake playbook

Use free verified native/hosted authoring, actual vertices and coherent patches; optional cloud DCC after capability and license checks. No mandatory local workstation, paid software or learned weights. Preserve source. Shape coherent body/head and full skull, eyes/eyelids, nose, lips, ears, neck, clavicles, fingers, feet and anatomy appropriate to Donghua or semi-realistic style. Use authorized credible base or real sculpt, not primitive assembly. Maintain stable seam/part IDs. Separate body, eyes, teeth, brows/lashes and optional outfit. Preserve hidden skin under future clothing/hair. Use reviewed cap extraction rather than invent hair or replace skull. See body-hair.md.

For explicit outfit only, construct fitted patterns and separate layers with seams, thickness, pin anchors, large gravity folds, medium compression folds and fine normal-map weave. Preserve modular garments and rigid ornament sockets. Hair production belongs to companion skill. Test clearance under pose battery.

Retopology: preserve high-poly, build facial eye/mouth loops, shoulders/elbows/hips/knees/wrists; keep quads where useful; freeze deterministic runtime triangulation for bake. Check normals, degenerates, intended/open edges, nonmanifold geometry, actual triangle counts and deformation. UV: unique bake islands for asymmetry, explicit intentional overlap; checker, island area/density, padding based on actual target/mip (8-16 px at 2K is provisional). Body UV and scalp attachment UV distinct. No automatic body UV certification from adapter.

Baking: actual high/low projection, match object names, exact low triangulation, compatible tangent space (typically MikkTSpace), measured cage/rays and padding, isolate bake layers. Check skew, seams and normal orientation. BaseColor sRGB, Normal/AO/Roughness/Metallic linear; glTF ORM R/G/B. Check target DirectX/OpenGL normal-Y. Skin dielectric, region-specific pigmentation, roughness, subtle micro-normal and SSS where supported; eyes and lips separate as needed. No fake baked shadows or single generic noise. Inspect albedo, normal-only, neutral and rim light. PBR factors are not texture/bake certification.

| Profile | Starting whole-character LOD0 budget (not a body target or certification) | Texture sets |
|---|---:|---|
| CINEMATIC | scope dependent | 4K-8K if justified |
| DESKTOP_HERO | 80k-150k | 2K-4K |
| WEB_HERO | 30k-80k | 1K-2K |
| WEB_NPC | 8k-20k | 512-1K |

Allocate a separate body/hair budget based on camera, intended device and actual results, not fixed claims. Measure triangles, draw calls, skinned vertices, texture memory and p50/p95 frame times. Optimize after shape approval. Compression requires decoder/appearance test. References: Blender Manual https://docs.blender.org/manual/en/latest/ ; Blender Studio human research https://studio.blender.org/training/realistic-human-research/ ; glTF specification https://github.com/KhronosGroup/glTF . Commercial products are research references only.
