# Domain figure corpus guide

The corpus is a working library of visual evidence for a research subfield. It is not a collection of images to copy blindly.

## Corpus manifest

For each candidate record

| field | meaning |
|---|---|
| paper_id | stable local paper id |
| version | source version |
| pdf_page | PDF page number |
| figure_id | Figure or Fig. label when known |
| source_pdf | original file path |
| rendered_page | full-page render used only for screening and audit |
| original_figure_path | original figure file from the paper source bundle or repository, when available |
| embedded_figure_path | figure object extracted directly from the PDF, when available |
| crop_path | verified tight figure crop used only when original and embedded extraction are unavailable |
| extraction_level | `original_source` / `pdf_embedded` / `tight_crop` / `page_only` |
| class | pipeline / comparison / trajectory / rubric / matrix / evidence / scorecard / asset / style |
| borrow | structure or visual property to reuse |
| exclude | relationship or content that must not transfer |
| provenance | source and license note |

A page render helps locate and audit a figure. The preferred image input is the original figure file. If that is unavailable, use a figure object extracted directly from the PDF. A tight crop is the final fallback. Keep the page render, source metadata, and caption linkage together. Never detach an extracted image or crop from its source page and caption.

## Screening rules

- Keep papers that are close in method, audience, or diagram grammar.
- Prefer complete figures with visible edges, labels, arrows, and panel boundaries.
- Exclude pages that only contain surrounding prose, a table mistaken for a figure, or a partial crop that changes the relationship.
- Separate structural references from style references and task assets.
- Do not count a full-page render as a reusable figure asset. Mark it `page_only` and use it only to verify provenance or resolve an ambiguous boundary.
- Record the reason for exclusion when a candidate was considered and rejected.

## Shortlist rules

Use three to eight structural references. Combine them by role rather than by paper count

- one or two layout references
- one or two topology references
- one or two domain-specific object references
- one scorecard, matrix, or typography reference when needed

Add four to twelve task assets. Each asset needs a role and an explicit `borrow` and `exclude` note. Do not send the full corpus to the image model.

## Local helper

`scripts/build_figure_corpus.py` indexes local PDFs by caption markers and renders candidate pages. It does not decide whether a page is a usable figure. Human screening and crop verification remain required.

For original-asset recovery, run `scripts/extract_figure_assets.py`. Its output order is deliberate

1. `pdf_embedded` extracts raster image objects from the PDF without a screenshot.
2. `arxiv_source` optionally downloads the arXiv e-print source bundle and preserves figure files such as PNG, JPG, PDF, SVG, and EPS.
3. `page_crop_fallback` is a human-verified crop recorded after the first two paths fail.

The source extractor writes `original_figure_assets_manifest.json` and keeps a SHA-256 hash, paper id, source type, PDF page or source path, dimensions, and format for every candidate. A source bundle can contain icons, plots, supplementary assets, or repeated variants, so the manifest is a candidate inventory. Use the paper's TeX caption/reference and the corresponding page render to confirm the exact figure before adding it to an ordered model input list.
