"""A large tool result by reference: its outline, a page of one of its tables, how to ask for
one, and where they travel (ADR 0011)."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from trellis import contracts
from trellis.contracts import (
    AgentExecutionContext,
    ArtifactRef,
    OutlineColumn,
    OutlineTable,
    ResultOutline,
    RunEvent,
    RunEventType,
    TablePage,
    TablePageQuery,
    ToolOutcome,
    ToolResultData,
)

#: The outline of the shared interfaces (UI_FAST_PLAN), as the harness sends it.
OUTLINE: dict[str, Any] = {
    "ref": "res_5d41402abc4b2a76",
    "bytes": 10_485_760,
    "tables": [
        {
            "name": "plan_kpis",
            "path": "data.iris_highcharts.tables.plan_kpis",
            "rows": 6,
            "columns": [{"name": "strategy", "type": "text"}, {"name": "gm", "type": "decimal"}],
            "sample": [["base", "0.41"], ["challenger_1", "0.39"]],
            "parent": None,
            "key": None,
        },
        {
            "name": "stores",
            "path": "data.stores",
            "rows": 878,
            "columns": [{"name": "key", "type": "text"}, {"name": "units", "type": "integer"}],
            "sample": [],
            "parent": "plan_kpis",
            "key": "key",
        },
    ],
    "truncated": False,
}

PAGE: dict[str, Any] = {
    "columns": ["strategy", "gm"],
    "rows": [["base", "0.41"], ["challenger_1", "0.39"]],
    "total": 6,
    "next": "c_2",
}


# --------------------------------------------------------------------------- C3 outline


def test_an_outline_round_trips_the_shared_shape() -> None:
    outline = ResultOutline.model_validate(OUTLINE)
    assert outline.tables[1].key == "key" and outline.tables[1].parent == "plan_kpis"
    assert outline.model_dump(mode="json", exclude_unset=True) == OUTLINE
    assert ResultOutline.model_validate_json(outline.model_dump_json()) == outline


def test_an_outline_column_may_carry_a_title_and_a_unit() -> None:
    column = OutlineColumn(name="gm", type="decimal", title="Gross margin", unit="%")
    assert (column.title, column.unit) == ("Gross margin", "%")
    assert OutlineColumn(name="gm", type="decimal").title is None


@pytest.mark.parametrize(
    "change",
    [
        {"bytes": -1},
        {"tables": [{**OUTLINE["tables"][0], "rows": -1}]},
        {"tables": [{**OUTLINE["tables"][0], "columns": [{"name": "a", "type": "date"}]}]},
        {"tables": [{**OUTLINE["tables"][0], "sample": [[1], [2], [3], [4]]}]},
        {"tables": [OUTLINE["tables"][0], OUTLINE["tables"][0]]},
        {"tables": [{**OUTLINE["tables"][0], "nmae": "typo"}]},
        {"truncated": "maybe"},
    ],
    ids=[
        "negative-bytes",
        "negative-rows",
        "unknown-type",
        "four-samples",
        "same-name",
        "typo",
        "not-bool",
    ],
)
def test_a_malformed_outline_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ResultOutline.model_validate({**OUTLINE, **change})


def test_a_table_needs_its_name_path_and_rows() -> None:
    with pytest.raises(ValidationError):
        OutlineTable.model_validate({"name": "t", "columns": []})


# --------------------------------------------------------------------------- C4 pages


def test_a_page_round_trips_the_shared_shape() -> None:
    page = TablePage.model_validate(PAGE)
    assert page.model_dump(mode="json") == PAGE
    assert TablePage.model_validate({**PAGE, "next": None}).next is None


@pytest.mark.parametrize(
    "change", [{"total": -1}, {"rows": "x"}, {"cursor": "c_2"}], ids=["total", "rows", "extra"]
)
def test_a_malformed_page_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TablePage.model_validate({**PAGE, **change})


def test_a_page_query_has_the_routes_parameters() -> None:
    query = TablePageQuery.model_validate(
        {
            "columns": ["store", "units"],
            "where": [["units", "gt", "5"], ["store", "contains", "Berlin"]],
            "search": "berlin",
            "sort": ["store", "-units"],
            "group": ["store"],
            "sum": ["units"],
            "limit": 100,
            "cursor": "c_2",
        }
    )
    assert query.where[0] == ("units", "gt", "5")
    assert query.sort == ["store", "-units"]
    assert TablePageQuery.model_validate_json(query.model_dump_json()) == query
    default = TablePageQuery()
    assert (default.columns, default.where, default.limit, default.cursor) == (None, [], 50, None)


@pytest.mark.parametrize(
    "change",
    [
        {"where": [["units", "like", "5"]]},
        {"where": [["units", "gt"]]},
        {"sort": ["-"]},
        {"sort": [""]},
        {"limit": 0},
        {"sql": "select 1"},
    ],
    ids=["unknown-op", "two-parts", "bare-minus", "blank", "zero-limit", "no-sql"],
)
def test_a_malformed_page_query_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TablePageQuery.model_validate(change)


# --------------------------------------------------------------------------- C1, C7 artifacts


def _stored(outline: Any = OUTLINE) -> ArtifactRef:
    return ArtifactRef(
        artifact_id="art_5d41402abc4b2a76b9719d91",
        type="json",
        mime_type="application/json",
        metadata={"outline": outline},
    )


def test_a_stored_result_is_an_artifact_of_type_json_with_its_outline() -> None:
    ref = _stored()
    assert ref.outline == ResultOutline.model_validate(OUTLINE)
    outcome = ToolOutcome(tool="allocation", output={"summary": "..."}, artifacts=[ref])
    again = ToolOutcome.model_validate_json(outcome.model_dump_json())
    assert again.artifacts[0].outline == ref.outline


def test_an_artifact_without_an_outline_has_none_and_a_bad_one_is_refused_when_read() -> None:
    assert ArtifactRef(artifact_id="art_1").outline is None
    bad = _stored({"ref": "r"})  # still a valid ArtifactRef, as it was before
    with pytest.raises(ValidationError):
        _ = bad.outline


@pytest.mark.parametrize("kind", ["blob", "json", "table_set", "anything"])
def test_artifact_type_stays_a_free_string(kind: str) -> None:
    assert ArtifactRef(artifact_id="art_1", type=kind).type == kind


# --------------------------------------------------------------------------- C2 tool result data


@pytest.fixture
def ctx() -> AgentExecutionContext:
    return AgentExecutionContext.create(tenant_id="t1", agent_id="a1")


def test_a_tool_results_data_reads_its_preview_and_references(ctx: AgentExecutionContext) -> None:
    event = RunEvent.tool(
        ctx,
        RunEventType.TOOL_CALL_RESULT,
        "call_1",
        3,
        tool="allocation",
        status="ok",
        output={"data": {"rows": [1, 2]}},
        truncated=True,
        artifacts=[_stored().model_dump(mode="json")],
    )
    data = ToolResultData.of(event)
    assert data.truncated is True and data.output == {"data": {"rows": [1, 2]}}
    assert data.artifacts[0].outline is not None
    assert data.model_extra == {"tool": "allocation", "status": "ok"}


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"tool": "t", "status": "ok", "output": "short text"},
        {"tool": "t", "status": "ok", "output": "{'a': 1, 'b': " + "x" * 10 + "…"},
        {"tool": "t", "status": "error", "error": "boom", "output": None},
        {"tool": "t", "output": [1, 2, 3], "message_id": "m1"},
    ],
)
def test_todays_tool_result_payloads_still_read(
    ctx: AgentExecutionContext, payload: dict[str, Any]
) -> None:
    event = RunEvent.tool(ctx, RunEventType.TOOL_CALL_RESULT, "call_1", 3, **payload)
    data = ToolResultData.of(event)
    assert (data.truncated, data.artifacts) == (False, [])
    assert data.output == payload.get("output")


def test_tool_result_data_is_only_read_from_a_tool_result(ctx: AgentExecutionContext) -> None:
    event = RunEvent.tool(ctx, RunEventType.TOOL_CALL_START, "call_1", 1, tool="t")
    with pytest.raises(ValueError, match="TOOL_CALL_RESULT"):
        ToolResultData.of(event)
    with pytest.raises(ValidationError):
        ToolResultData.model_validate({"truncated": "sometimes"})


def test_the_new_names_are_exported() -> None:
    for name in (
        "ResultOutline",
        "OutlineTable",
        "OutlineColumn",
        "ColumnType",
        "TablePage",
        "TablePageQuery",
        "WhereOp",
        "ToolResultData",
    ):
        assert name in contracts.__all__ and hasattr(contracts, name), name


def test_todays_artifact_refs_and_outcomes_still_validate() -> None:
    """An extra named like the new property is still kept, as ``extra="allow"`` keeps it."""
    ref = ArtifactRef.model_validate({"artifact_id": "art_1", "outline": {"x": 1}})
    assert ref.model_dump()["outline"] == {"x": 1}
    outcome = ToolOutcome.model_validate(
        {"tool": "t", "output": "x" * 100, "artifacts": [{"artifact_id": "art_1"}]}
    )
    assert outcome.artifacts[0].type == "blob" and outcome.artifacts[0].outline is None
