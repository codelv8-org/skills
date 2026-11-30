# Actual synthetic groom replay recovery — unreleased

Source: failed Body CI run 46416222742, artifact 15376508061, PR #15 at 8434251e8a3cdf33c338898a42c9a17291c655cf. The same stale repair source failure recurred in run 46418684309. The exact original v3.4 source was regenerated locally from the failed artifact's identical body/scalp; its SHA-256 matched the historical recipe. The failed source differs in 3652 guide coordinate components (max 2.706168622523819e-16 m), 448 widths (max 6.938893903907228e-18 m) and 33 width-axis components (max 2.220446049250313e-16). All 224 roots, bindings, other values, and settings match. Cause of the specific runtime floating-point drift is not isolated.

- Historical source SHA-256: 9385f2ba8e62d0f65acc97ccc48d7b9e3409895259b9b2e5dbccaef110b8d3ca
- Failed source SHA-256: 4da76159973a53cb6c5d9ba7cbab18ac1f55703612a03d3d8026f8b5e60702d4
- Canonical numerical fingerprint (exact root/metadata): 42b6316a983b1e44c348081c09be89dbedc30588eb9c25888bbf5071b3ef5d0d
- Repaired source SHA-256 (distinct): 1b8e941c715422aca62373d4d62b5563993ba677507c73ce069ee4c1eab1c936
- Repaired LOD0 assembly SHA-256: 5d62f86f628c7e6ade4199961fc302b50948b83e1aab13d79c2abbd942827225 (exact historical selected v3.4 GLB). All three original card GLB hashes and three embedded textures match too.
- 13 deep samples to 0 / 2,556,736 samples; maximum 2.618702 to 0.622031 mm. Root residual 8.862108047796282e-8 m. 21 new unit tests; full body suite 218/218 PASS in Chat-hosted CPU execution.
- Maintenance replay: LOD0 55,552, LOD1 17,024, adaptive LOD2 4,928 hair triangles; all 39 selected poses, 3,610,880 samples, zero >1 mm. Uniform10 rejected (117), uniform12 rejected (39). Exact inputs preserved.

Historical [actual selected render](../visual-v34/repair-comparison.jpg) depicts the byte-identical recovered v3.4 GLB; the new local failed/repaired comparison is separate evidence. This is not the final v3.4.2 coverage output and not a new visual upgrade. Full downstream v3.4.2 coverage and engine CI must run on the new commit. Independent Agent, real-reference anatomy, natural groom, continuous collision and target-device QA remain open. No paid external API used; provider entitlement unverified. No release promotion.
