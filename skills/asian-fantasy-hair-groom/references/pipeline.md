# Blender production pipeline

Evidence types: SCIENCE (published), BLENDER_FACT (version docs), INDUSTRY_PRACTICE (workflow), PROVISIONAL (testable defaults). Never mix them. Baseline docs are 4.5 LTS and 5.2 LTS; 5.3 feature paths need a runtime probe. Confirm current downloads rather than hardcoding a future version. The research report preceding this skill identified the 5.3 Hair Dynamics node as experimental; test node presence and behavior in exact build before use.

## Advanced native craft
1. Copy the source head rest mesh; isolate scalp from anatomical landmarks, keep UV non-overlap. Apply transforms to a duplicate only. Use BVH nearest-surface inspection; evaluate scalp after deformation. Keep original head, scalp, proxy colliders, tie and accessory as named collections. Use UV and stable IDs rather than polygon indexes after topology edits.
2. Manually groom or script sparse guide root-to-tip curves. Use Comb for directional flow, Snake Hook for curved silhouette, Puff for lift, Smooth for high frequency kinks, Grow/Shrink or Cut when available for trimming, Pinch to gather, Density/Add for local coverage. Restrict selection to region and use mirrored editing only for initial structure. Use geometry nodes for repeatable density, guide interpolation and procedural detail, not to rescue a wrong silhouette.
3. Use Asset Browser Essentials hair assets: Attach Hair Curves to Surface (requires surface and UV), Generate Hair Curves or Interpolate Hair Curves (guide-derived), Duplicate Hair Curves for inexpensive local fills, Deform Curves on Surface after rest-space interpolation, Clump Hair Curves, Trim, Frizz, Noise, Set Hair Curve Profile. These are asset node groups, not necessarily registered node IDs. Locate/append through documented asset library APIs or UI; inspect sockets by identifier and validate evaluated output; never invent operators. Freeze a versioned asset copy with license and provenance if redistribution allowed.
4. Use region-separated node groups (avoid cross-part bleed). Build guide ID, curve domain region, point domain radius and longitudinal factor. Use normalized flow tangent with sign and mask. Use `surface_uv_coordinate` on curve domain where supported; inspect actual RNA. Deform first from rest space correctly; recompute or reattach when topology changes. Check curve counts and radii after modifiers. Use separate proxy guides for motion.
5. Use Cycles Principled Hair BSDF for strand master; direct color for fantasy white/silver, roughness and longitudinal highlight variation, neutral lighting + rim and close-up. Avoid pure white clipping and metallic hair. Use PBR card material in realtime; do not expect offline fiber shader in GLB. Compare both black/white backgrounds and rotating lights.
6. For card construction use editable curve profile or mesh ribbons, UV matching atlas family, deliberate card roll. Use Solidify only when justified; don't turn all fibers into thick tubes. LOD via card family removal and segmentation reduction, then silhouette compare. Bake actual strand swatches with camera/orthographic or controlled mesh bake passes; record map semantics separately.

## References (review exact installed version)
- Releases: https://www.blender.org/releases/
- Hair curves properties: https://docs.blender.org/manual/en/4.5/modeling/curves_new/properties.html
- Attach: https://docs.blender.org/manual/en/4.5/modeling/geometry_nodes/hair/utility/attach_hair_curves_to_surface.html
- Interpolate: https://docs.blender.org/manual/en/4.5/modeling/geometry_nodes/hair/generation/interpolate_hair_curves.html
- Curves API: https://docs.blender.org/api/current/bpy.types.Curves.html
- Curves sculpt: https://docs.blender.org/manual/en/5.3/sculpt_paint/curves_sculpting/introduction.html
- Hair dynamics experimental: https://docs.blender.org/manual/en/5.3/modeling/geometry_nodes/simulation/hair_dynamics.html
- 5.0 EEVEE curve draw changes: https://developer.blender.org/docs/release_notes/5.0/eevee/
- Legacy particle edit: https://docs.blender.org/manual/en/4.5/physics/particles/mode.html
