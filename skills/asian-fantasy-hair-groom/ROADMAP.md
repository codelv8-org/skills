# Roadmap

| Release | Scope | State |
|---|---|---|
| 0.1.0 Alpha | Research, portable guide-to-ribbon compiler and baseline | Retained |
| 0.2.0 Alpha | Blender/GroomLab MCP and CLI capability router, safe fallback | Implemented; live DCC tests blocked |
| 0.3.0 Alpha | Single/multiview Vision Reference Analysis, Unified HairIR, loss-aware legacy card handoff | Implemented and tested on synthetic fixtures; native DCC interchange NOT TESTED |
| 0.4.0 Beta candidate | Image-to-guide reconstruction, native strand engine, region-aware interpolation, licensed/verified segmentation and depth adapters | Planned; reconstruct from real scalp and calibrated camera or clearly labeled priors |
| 0.5.0 Beta candidate | Physics, actual strand atlas bake, alpha coverage/mips, cards and LOD | Planned |
| 0.6.0 Beta candidate | Autonomous render/compare/repair, confidence-aware guide refinement and repeatable visual approval | Planned |
| 1.0.0 Stable candidate | Matched reference, Blender/GroomLab/native quality/resource benchmark, independent Chat vs Agent, engine QA and catalog validation | Planned; evidence required |

Next acceptance: calibrate a real reference and provide exact head/scalp mesh; implement image-to-guide authoring from reviewed masks/strands with signed root-to-tip constraints, measured reprojection and occlusion confidence. Investigate HairStep/Im2Haircut-style priors only with verified compatible model/data licenses and actual runtime tests; do not claim equivalence. Connect pinned Blender and GroomLab in disposable workspaces, test HairIR import/export loss and native attachments, preserve real render and geometry evidence. Keep optional add-ons, consent and hosted-only default. Long term: integrate a reusable head-local HairIR with character skills without mandatory paid SaaS. No performance parity or Stable claim until measured.
