# Generic generated workflow visual audit

## Inputs

- Output: `skill_workflow_gpt_image_2_6_personal2_generic_airy_v6.png`
- Prompt: `skill_workflow_prompt_v6_generic_generated.txt`
- Style reference: previous airy workflow figure.
- Asset reference: cleaned generic transparent icon board.
- Review mode: manual visual inspection of the rendered PNG at native resolution.

## Semantic checks

- This is the general scientific figure-generation skill workflow.
- Stage 3 uses generic objects labeled `corpus`, `figure`, `assets`, and `prompt`.
- The image contains no policy, Judge, Rubric, trajectory, reward, student, teacher, or agent-training labels.
- Post-training references are excluded from the final semantic node vocabulary.

## Topology checks

- Three adjacent main arrows connect the four top cards.
- Stage 4 has two local forward arrows and one dashed audit-to-repair feedback arrow.
- A thin `independent deliverables` rail feeds three separate deliverable cards with downward arrows.
- No deliverable arrow returns to the workflow.

## Visual checks

- The airy layout, light palette, floating icons, compact dashed rows, and independent deliverables are preserved.
- The generated image has stronger visual polish than the deterministic SVG redraw.
- Exact formulas and labels remain subject to the image model's typography. The deterministic SVG/HTML source remains available for exact re-typesetting.

## Decision

Pass as the current visual overview. Use `paper_figure_workflow_generic_airy_v6.svg` or `.html` when exact text and formula fidelity is required.
