---
name: low-poly-creature-3d
description: Build a faceted Blender creature from supplied reference images, a sheets folder or handoff.md in this project. Use for modeling, baking, rigging and checking the result in Claude Code.
---

# Build from creature sheets

For builds and revisions follow the [mandatory quality loop](../../../references/quality.md), including Fast Mode. Fix failures and rerun until each measured view reaches 90% silhouette overlap, the face, counts, geometry and delivery checks pass and three independent blind reviews yield a weighted score of at least 8.5/10. Label blocked or unreviewed work DRAFT.

Read the feature decisions in the handoff before fitting. Use the full neutral views for geometry, the intact design for assembly and the production board for details. Follow the [panel guide](../../../references/matching.md#read-a-production-sheet) for conflicts, including when only a single board is supplied.

Read the [main skill](../../../SKILL.md) in the repository root and follow its build and verification steps. Resolve the main skill's references, assets and scripts from that root. Resolve user-supplied paths from the user's working directory.

Open the supplied images directly. A folder from `low-poly-creature-3d-sheets`, a standalone turnaround or an existing production sheet can all be used. For an existing image, match the original pose and lens with a clay render before baking. Skip generation unless the user asks for new sheets. If required sheets cannot be generated here, provide the sheets prompt as below. If a referenced file is missing, ask for the file. For a fresh design without any sheets, give the user a ready-to-paste `$low-poly-creature-3d-sheets` prompt containing their brief and request the resulting files. Respect any explicit request to work from text alone.
