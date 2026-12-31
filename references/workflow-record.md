# Workflow record

Use this template beside a figure when the work must be reproducible or handed off.

## Request

- request id
- date and timezone
- catalogue search and checksum, or frozen benchmark allowlist and digest
- coverage, gaps, shared additions and task-only exclusions
- source paths, material IDs and hashes
- intended reader and delivery size
- requested output formats

## User decisions

- Direction review · scope, direction ID, user decision and time
- Actual input review · preview path, review ID, user's response, approved uploads and output scope
- Any explicit delegation, unresolved issue or later change to a reviewed file
- API model, operation, selected profile name, result and receipt location without secrets

## Claim and evidence map

| Claim or relation | Source location | Figure object | Status |
|---|---|---|---|
|  |  |  | implemented / proposed / illustrative / measured / unresolved |

## Figure brief

- message
- reading direction
- diagram family
- required nodes and labels
- repeated objects, matching cues, stable roles and legend, permitted changes and their conditions
- relations with endpoints, direction, indices and scope where applicable
- required paths through each decision and prohibited shortcuts
- exact formulas and units
- assumptions

## Domain corpus and shortlist

- corpus manifest
- screened shortlist
- crop verification status

| id | paper | figure or page | class | borrow | exclude | crop |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

## References and assets

| id | source | figure or page | role | borrow | exclude | provenance |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

Record the ordered attachment list for every generation request. Keep the original files and their hashes.

## Ordered inputs

Store `ordered_inputs.json` with order, role, borrow, exclude, and SHA-256 for every supplied reference and asset.

## Render history

| version | route or model | prompt or source | inputs | output | change reason |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

## Visual audit

Use [the audit checklist](audit-checklist.md) and the original ledger IDs. For repeated objects record observed matches and changes. For paths record the stops actually reached and any extra route.

| ledger ID and location | actual reading | required reading | minimal repair | layer | status |
|---|---|---|---|---|---|
|  |  |  |  | prompt / asset / source / layout |  |

## Delivery

- optional editable companion
- reviewed generated main figure
- caption and title
- prompt or run command
- unresolved items
- visual inspection status
