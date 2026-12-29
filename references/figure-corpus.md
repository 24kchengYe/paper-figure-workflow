# Domain figure corpus guide

The corpus is a working library of visual evidence for a research subfield. It is not a collection of images to copy blindly.

Use the [shared catalogue](shared-library.md) before extraction. Keep one approved copy per content hash across tasks. The following manifests describe source recovery and screening.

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
| class | family and subtype, including hierarchy, quantitative encodings and spatial views |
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

After the first confirmation, screen by [figure family](figure-family-prompts.md). Record the exact needs each candidate meets. Expand the search when a key encoding or relationship is missing. Stop when the requirements are covered and more examples only repeat a design. There is no fixed count. An original figure and its crop are one design.

Keep distinct, verified assets separate from the reference figures. For statistics, index mark type, axes, scale, population, denominator, interval definition, panel links and annotations where applicable. Link reusable components or code. For maps, index spatial unit, extent and alignment. Label unverified page tags as leads. Use the [review procedure](preparation.md) before submission.

## Local helper

`scripts/build_figure_corpus.py` indexes local PDFs by caption markers and renders candidate pages. It does not decide whether a page is a usable figure. Human screening and crop verification remain required.

For original-asset recovery, run `scripts/extract_figure_assets.py`. Its output order is deliberate

1. `pdf_embedded` extracts raster image objects from the PDF without a screenshot.
2. `arxiv_source` optionally downloads the arXiv e-print source bundle and preserves figure files such as PNG, JPG, PDF, SVG, and EPS.
3. `page_crop_fallback` is a human-verified crop recorded after the first two paths fail.

The source extractor writes `original_figure_assets_manifest.json` and keeps a SHA-256 hash, paper id, source type, PDF page or source path, dimensions, and format for every candidate. A source bundle can contain icons, plots, supplementary assets, or repeated variants, so the manifest is a candidate inventory. Use the paper's TeX caption/reference and the corresponding page render to confirm the exact figure before adding it to an ordered model input list.
