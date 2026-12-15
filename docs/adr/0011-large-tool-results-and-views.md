# ADR 0011: A large tool result travels by reference, and a view of it is a typed record

**Status:** proposed · **Date:** 2026-12-15

## Context
A tool may return up to 10 MB of deeply nested JSON. The harness cut every
`TOOL_CALL_RESULT` output to 2,000 characters of Python `repr()` text, which is not JSON, and
nothing referenced the whole result. The harness now stores such a result once as a run
artifact, flattens it into tables, gives the model a fixed-size outline, serves table pages to
the run's own user, and shows the user the company's UI components bound to those tables
(`show`, sent as the `CUSTOM` event `render`). The harness first wrote these shapes as
`TypedDict`s (`trellis.harness.views`). Every surface and the UI service read them, so they
are defined here, field for field, so the harness can swap its dicts for these models
without a wire change.

## Decision
- **No new field on an existing record, no new `RunEventType`.** `ToolOutcome.artifacts`
  carries the stored result as it is (an `ArtifactRef`), and a view is a `CUSTOM` event named
  `render` (`RunEvent.render`). `ArtifactRef.type` stays a free `str` (ADR 0003); a stored
  result is `json` (or `table_set`) and its outline is `metadata["outline"]`, read and
  validated by `ArtifactRef.outline`. A malformed outline fails when it is read, never when
  the reference is built, so every reference valid before stays valid.
- **`TOOL_CALL_RESULT.data`** keeps every key it has; `ToolResultData.of(event)` reads its
  `output` (the whole result when small, else a preview), `truncated` and `artifacts`, and
  keeps the other keys as extras.
- **New records** (`results.py`, `views.py`): `ResultOutline` with `OutlineTable` and
  `OutlineColumn` (whose `type` is the closed `ColumnType`; `title` and `unit` optional);
  `TablePage`; `TablePageQuery` (the table route's parameters; `where` is
  `[column, op, value]` with the closed `WhereOp`; `sort` names a column, `-` for
  descending; no SQL); `Binding` (a ref, a table and the same slice); `View`;
  `ComponentSpec` (a UI catalog entry); `ToolCallsSource` and `RefSource`; `ViewAction`.
- **Written closed, read open; the view is the UI service's.** What the harness produces
  or reads refuses unknown fields (`ResultOutline`, `TablePage`, `TablePageQuery`,
  `Binding`, the sources, the action). A `View`'s format around its bindings belongs to the
  UI service and is opaque to the harness, so every node keeps unknown keys and sends them
  back unchanged; only its `bind` is checked strictly. A catalog entry comes from the UI service and ignores fields it does not know.
  `ToolResultData` keeps the event's other keys.
- **Component names are opaque strings.** No vocabulary of component kinds: the catalog is
  the company's, and the harness checks a view against it.
- **Not decided here** (open, so not typed yet): where a view holds its sources and actions
  (`View.sources`, `View.actions`) and what triggers an action; a script source's `inputs`;
  the shape of a `ViewPatch`; the outline's hints (`hierarchy`, `measures`, `series`,
  `base`); the type of `ComponentSpec.accepts`.

## Consequences
- Additive: a patch by [the version rules](../versioning.md#the-version-rules), released with
  the next version. A producer that sends the new records pins the version that has them.
- A new member of `ColumnType` or `WhereOp` is refused by older readers of a stored outline.
