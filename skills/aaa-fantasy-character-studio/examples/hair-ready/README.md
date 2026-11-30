# Actual diagnostic: Body–Hair handoff, 3.0.0 Alpha

**Input:** original analytic A-pose mannequin; no reference image, external asset, or scalp hair. Executed with ChatGPT hosted Python CPU; platform entitlement not independently attested. No additional paid API calls. Use the README reproduce command with the same fixture code.

**Measured:** 5,040 body triangles, 2,532 vertices, six separate mesh modules, two skeleton joints, 360 scalp triangles, 201 scalp vertices, 0 attachment UV overlaps, 0 nonmanifold scalp edges, one connected scalp. 12 centroid root probes passed the exact companion HairIR validator at 0.5 mm tolerance; a 1 mm perturbation failed. Actual GLB scalp surface residual 0.057271 micrometers, topology and rigid weights pass. 46/46 regression tests passed. The `qa.json` and `export-surface-check.json` are measured reports; `three_quarter.png` and `scalp-clay.png` are actual CPU geometry renders. The bind probes are not hair guides intended for production. The fixture's anatomy is simplistic with module intersections; it is not a human base mesh or evidence of AAA fidelity.

| Execution mode | Status |
|---|---|
| AI Chat hosted development CPU | PASS for diagnostic only |
| Independent AI Agent | NOT_TESTED |
| Free plan entitlement | UNVERIFIED |
| Matched v2 vs v3 actual character | NOT_TESTED; historical compiler fixture is not comparable |
| Native DCC, deformation, hair assembly, collision, engine | NOT_TESTED |
