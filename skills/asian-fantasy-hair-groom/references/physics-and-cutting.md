# Hair mechanics and hairdressing

SCIENCE: hair is a slender elastic rod with bending, twist and axial stiffness. For a circular cross section I = pi*r^4/4; bending rigidity E*I is sensitive to radius. Real hair has varying cross-section, friction/cuticle, viscoelasticity and rest curvature. Typical observed diameter range is roughly 40–150 micrometers (not a universal value); do not set card width from this. Use meters in physics, distinguish fiber radius from clump/card width. Hair type, curvature and color vary individually. Use relative art-directed solver parameters, calibrated per solver/timestep; do not pass physical Young modulus into an arbitrary stiffness slider.

INDUSTRY_PRACTICE: rest shape before simulation. Anchor roots and tie, define fixed vs free portions, test gravity settles, head turn then stop, wind gust, no excessive stretch, collision with ear/head/shoulder/clothing/ornament. Start few guides; interpolate dense hair after verifying motion. Inspect root distance and length ratios, clip locations and settling; log substeps, collision distance and damping. Too stiff looks wire-like; too floppy looks spaghetti; too much damping looks viscous; excessive collision thickness floats. If solver unavailable, static or bone chains with clearly labeled art-directed motion.

## Convert haircut techniques to geometry
| Technique | Groom interpretation |
|---|---|
| Sectioning | isolate scalp regions and separate layer IDs |
| Elevation | use guide lift relative to scalp, not one global vector |
| Overdirection | pull section toward tie/crown or side part to retain directional length |
| Graduation | stack overlapping lengths to create a visible weight line |
| Layering | vary endpoints to remove mass while preserving perimeter |
| Point cutting | controlled tip length breakup; avoid synchronized ends |
| Tension | smooth gathered direction near tie; allow loose tips |

Apply section/weight first, then taper and frizz; don't use random noise to fix wrong flow. Long hair: design broad arc near scalp, coherent gravity-driven descent, gentle region-varying waves; vary clump phase and size, constrain roots and avoid eye clipping. Use primary/secondary/tertiary clumps, sparse flyaways concentrated at hairline/edges, color variation within coherent fibers. Measure reference length and head scale; provisional sliders must be calibrated visually and technically.

Sources: Bergou et al. Discrete Elastic Rods https://www.cs.columbia.edu/cg/rods/index.html ; Selle et al. mass spring hair https://www.andyselle.com/papers/9/ ; GPU rod friction https://doi.org/10.1145/3588432.3591551 ; biomechanics https://pmc.ncbi.nlm.nih.gov/articles/PMC11285785/ ; hair properties https://www.frontiersin.org/journals/physiology/articles/10.3389/fphys.2019.00112/full ; vocational graduated haircut structures https://training.gov.au/TrainingComponentFiles/SIH11/SIHHHCS303A_R2.pdf ; Marschner fiber scattering https://graphics.ucsd.edu/~henrik/papers/hair/hair.pdf (2003).
