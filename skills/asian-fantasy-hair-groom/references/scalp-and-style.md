# Scalp and style architecture

Use an anatomically meaningful scalp rather than ethnicity assumptions. Asian fantasy is an art-direction family, not a hair biological category. Preserve style-specific silhouette. Input blueprint Celestial Dragon: swept center part, lifted roots, long silver-lavender face-framing locks, high half-up tie, lightly wavy long back curtain, gold/blue ornament. Printed 18,760 triangles, 9,842 vertices, 1 material and 4K are candidate LOD0 targets only. Hidden roots and exact depth are unknown; calibrate head scale and multi-view cameras. Do not distribute user reference without permission.

| Region | Root behavior | Guide destination |
|---|---|---|
| frontal_left/right | hairline taper, part exclusion | up and back, away from part |
| temporal_left/right | narrower section, ear gap | down/back, separate face locks |
| parietal_left/right | volume and directional lift | toward crown tie |
| crown_tie | local convergent flow | tie anchor |
| occipital | broad dense body | layered down/back fan |
| nape | clearance near collar | down/back |
| ponytail_top | downstream from tied guides, not scalp roots | descending/back, long waves |
| flyaway | sparse mask on approved root regions | coherent with local flow |

Store unit scale, local axes, scalp object/hash, UV map, region masks and source, seed, guide ID, root attachment coordinates, guide points, clump parent, profile and atlas family. Use mesh geodesic neighborhoods or per-region interpolation rather than euclidean nearest across ears/part. Project `d` to tangent plane: `t = normalize(d - dot(d,n)*n)`; if near zero, choose authored guide or whorl direction. Never normalize zero. Keep signed direction continuous except designated part boundary. Fix hairline fade and nape; avoid scalp gap everywhere except intentional exposed skin/part.

## Preset taxonomy (not historical claims)
- `half-up-flowing`: center/side part, high tie plus loose curtain and face locks.
- `topknot-loose-back`: gathered crown and separate loose hair; preserve wrapped tie geometry.
- `high-ponytail`: gather roots to tie, tail rest curvature with weight, secondary dynamics.
- `loose-long`: no tie, crown whorl, temple/nape clearance and layered ends.
- `braided-accent`: authored braid centerlines, pitch/tension and interwoven crossings; not random tubes.
- `immortal-silver`: material/color variant, not a different biological hair type.

For each preset lock design anchors first; use adjustable part offset, tie position, curtain width/length, lock asymmetry, wave amplitude/phase, density, root lift and ornaments clearance. Historical reconstruction needs dated sources, not fantasy stereotypes.

Sources: hair fiber variation https://pubmed.ncbi.nlm.nih.gov/36374002/ ; xianxia genre and fantasy distinction https://www.iseas.edu.sg/articles-commentaries/iseas-perspective/2023-44-the-power-of-fantasy-southeast-asians-develop-an-obsession-with-chinese-xianxia-dramas-by-gwendolyn-yap ; Daoist art https://www.metmuseum.org/zh/essays/daoism-and-daoist-art
