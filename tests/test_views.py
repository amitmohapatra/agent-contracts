"""What a screen shows of stored results: a view of the user's UI components, its bindings to
result tables, the catalog it is checked against, and the ``render`` event (ADR 0011)."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from trellis import contracts
from trellis.contracts import (
    AgentExecutionContext,
    Binding,
    ComponentSpec,
    RefSource,
    RunEvent,
    RunEventType,
    ToolCallsSource,
    View,
    ViewAction,
)

#: A view of the shared interfaces (UI_FAST_PLAN), as the harness sends it in ``render``.
VIEW: dict[str, Any] = {
    "view_id": "view_1",
    "tool_call_id": "call_7",
    "component": "AllocationReview",
    "props": {"title": "Allocation"},
    "children": [
        {
            "view_id": "view_2",
            "tool_call_id": None,
            "component": "DataGrid",
            "props": {},
            "children": [],
            "bind": {
                "rows": {
                    "ref": "res_5d41",
                    "table": "plan_kpis",
                    "columns": ["strategy", "gm"],
                    "where": [["gm", "gt", "0.3"]],
                    "sort": ["-gm"],
                    "limit": 20,
                }
            },
            "data": {
                "rows": {
                    "columns": ["strategy", "gm"],
                    "rows": [["base", 0.41]],
                    "total": 1,
                    "next": None,
                }
            },
        }
    ],
    "bind": {"kpis": {"ref": "res_5d41", "table": "plan_kpis"}},
    "data": {},
}


def test_a_view_round_trips_the_shared_shape() -> None:
    view = View.model_validate(VIEW)
    child = view.children[0]
    assert child.bind["rows"].where == [("gm", "gt", "0.3")]
    assert child.data["rows"].total == 1
    assert view.model_dump(mode="json", exclude_unset=True) == VIEW
    assert View.model_validate_json(view.model_dump_json()) == view


def test_a_composed_view_comes_without_data_and_names_any_component() -> None:
    """The UI service's ``/compose`` answers a view without ``data``; component names are the
    company's own, opaque to the contracts."""
    view = View.model_validate({"view_id": "v", "component": "acme.Whatever/v2"})
    assert (view.props, view.children, view.bind, view.data, view.artifacts) == ({}, [], {}, {}, [])
    assert view.tool_call_id is None and view.when is None


def test_a_view_may_carry_its_results_and_a_condition() -> None:
    view = View.model_validate(
        {
            **VIEW,
            "artifacts": [{"artifact_id": "art_1", "type": "json"}],
            "when": "select count(*) > 0 from plan_kpis",
        }
    )
    assert view.artifacts[0].type == "json" and view.when


@pytest.mark.parametrize(
    "change",
    [
        {"component": ""},
        {"view_id": ""},
        {"bind": {"kpis": {"ref": "r"}}},
        {"bind": {"kpis": {"ref": "r", "table": "t", "where": [["a", "like", "b"]]}}},
        {"data": {"other": {"columns": [], "rows": [], "total": 0}}},
        {"children": [{"component": "x"}]},
    ],
    ids=[
        "blank-component",
        "blank-id",
        "no-table",
        "bad-op",
        "data-unbound",
        "child-no-id",
    ],
)
def test_a_malformed_view_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        View.model_validate({**VIEW, **change})


def test_a_binding_is_a_ref_a_table_and_a_slice() -> None:
    binding = Binding(ref="r", table="t")
    assert (binding.columns, binding.where, binding.sort, binding.limit) == (None, [], [], 50)
    with pytest.raises(ValidationError):
        Binding.model_validate({"ref": "r", "table": "t", "search": "x"})


def test_a_view_is_sent_as_the_custom_render_event() -> None:
    ctx = AgentExecutionContext.create(tenant_id="t1", agent_id="a1")
    view = View.model_validate(VIEW)
    event = RunEvent.render(ctx, view, 4)
    assert event.type is RunEventType.CUSTOM
    assert event.data["name"] == "render"
    assert View.model_validate(event.data["view"]) == view
    assert RunEvent.model_validate_json(event.model_dump_json()) == event


def test_a_catalog_entry_reads_the_ui_services_shape() -> None:
    entry = {
        "name": "DataGrid",
        "description": "A table with paging",
        "props_schema": {"type": "object", "properties": {"rows": {"type": "array"}}},
        "accepts": ["table"],
        "icon": "grid",  # a field this version does not know: ignored
    }
    spec = ComponentSpec.model_validate(entry)
    assert spec.accepts == ["table"] and not hasattr(spec, "icon")
    assert ComponentSpec(name="Card").props_schema == {}
    with pytest.raises(ValidationError):
        ComponentSpec.model_validate({"description": "no name"})


def test_a_source_is_a_tools_calls_or_a_stored_result() -> None:
    assert ToolCallsSource(tool="allocation").all is False
    assert ToolCallsSource(tool="allocation", args={"region": "north"}).args == {"region": "north"}
    assert ToolCallsSource(tool="allocation", all=True).all
    assert RefSource(ref="res_1").ref == "res_1"
    with pytest.raises(ValidationError, match="all"):
        ToolCallsSource(tool="allocation", args={"region": "north"}, all=True)
    with pytest.raises(ValidationError):
        RefSource.model_validate({"ref": "r", "tool": "t"})


def test_an_action_is_a_tool_its_argument_template_and_a_target() -> None:
    action = ViewAction(tool="approve_plan", args={"plan": "{{row.strategy}}"}, target="view_1")
    assert ViewAction.model_validate_json(action.model_dump_json()) == action
    assert ViewAction(tool="refresh").args == {} and ViewAction(tool="refresh").target is None
    with pytest.raises(ValidationError):
        ViewAction.model_validate({"args": {}})


def test_the_new_names_are_exported() -> None:
    for name in ("View", "Binding", "ComponentSpec", "ToolCallsSource", "RefSource", "ViewAction"):
        assert name in contracts.__all__ and hasattr(contracts, name), name


def test_a_view_keeps_the_ui_services_own_keys_at_every_node() -> None:
    """The view's format around its bindings is the UI service's: keys it adds round-trip."""
    payload = {
        **VIEW,
        "layout": {"grid": 2},
        "children": [{**VIEW["children"][0], "slot": "main", "x-acme": [1, 2]}],
    }
    view = View.model_validate(payload)
    assert view.model_dump(mode="json", exclude_unset=True) == payload
    assert View.model_validate_json(view.model_dump_json()) == view


def test_a_binding_with_an_unknown_key_is_still_refused() -> None:
    child = {**VIEW["children"][0], "bind": {"rows": {"ref": "r", "table": "t", "filter": 1}}}
    with pytest.raises(ValidationError):
        View.model_validate({**VIEW, "children": [child]})
