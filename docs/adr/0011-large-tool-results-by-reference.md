# ADR 0011: A large tool result travels by reference, and its outline and pages are typed records

**Status:** proposed · **Date:** 2026-12-15

## Context
A tool may return up to 10 MB of deeply nested JSON. The harness cut every
`TOOL_CALL_RESULT` output to 2,000 characters of Python `repr()` text, which is not JSON, and
nothing referenced the whole result. The harness now stores such a result once as a run
artifact, flattens it into tables, gives the model a fixed-size outline and serves table pages
to the run's own user. The harness first wrote these shapes as `TypedDict`s
(`trellis.harness.views`). Every surface reads them, so they are defined here, field for
field, so the harness can swap its dicts for these models without a wire change.

What a screen shows of those tables (views of the UI service's components, their bindings,
the catalog and the `render` event) is the harness's own and is not typed here: a first
version of those records was written for this record and taken out before any release,
because no sibling imported them.

## Decision
- **No new field on an existing record, no new `RunEventType`.** `ToolOutcome.artifacts`
  carries the stored result as it is (an `ArtifactRef`). `ArtifactRef.type` stays a free
  `str` (ADR 0003); a stored result is `json` (or `table_set`) and its outline is
  `metadata["outline"]`, read and validated by `ArtifactRef.outline`. A malformed outline
  fails when it is read, never when the reference is built, so every reference valid before
  stays valid.
- **`TOOL_CALL_RESULT.data`** keeps every key it has; `ToolResultData.of(event)` reads its
  `output` (the whole result when small, else a preview), `truncated` and `artifacts`, and
  keeps the other keys as extras.
- **New records** (`results.py`): `ResultOutline` with `OutlineTable` and `OutlineColumn`
  (whose `type` is the closed `ColumnType`; `title` and `unit` optional); `TablePage`;
  `TablePageQuery` (the table route's parameters; `where` is `[column, op, value]` with the
  closed `WhereOp`; `sort` names a column, `-` for descending; no SQL).
- **Written closed, read open.** What the harness produces or reads refuses unknown fields
  (`ResultOutline`, `TablePage`, `TablePageQuery`). `ToolResultData` keeps the event's other
  keys.
- **Not decided here** (open, so not typed yet): the outline's hints (`hierarchy`,
  `measures`, `series`, `base`).

## Consequences
- Additive: a patch by [the version rules](../versioning.md#the-version-rules), released with
  the next version. A producer that sends the new records pins the version that has them.
- A new member of `ColumnType` or `WhereOp` is refused by older readers of a stored outline.
