"""What a screen shows of stored tool results (ADR 0011): a :class:`View` of the company's own
UI components, checked against the UI service's catalog (:class:`ComponentSpec`), with props
bound to result tables (:class:`Binding`). The harness resolves each binding's first page and
sends the view as the ``CUSTOM`` event ``render`` (:meth:`RunEvent.render`); a client pages
the rest by the binding. Component names are the UI service's, opaque here."""

from __future__ import annotations

from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from trellis.contracts.artifacts import ArtifactRef
from trellis.contracts.results import TablePage, _Slice

#: The ``CUSTOM`` event name a view is sent as.
RENDER_EVENT = "render"


class ComponentSpec(BaseModel):
    """One component of the UI service's catalog (``GET {ui}/catalog``), read as data from
    that service: a field this version does not know is ignored."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    name: str = Field(min_length=1, description="Component name a view names; opaque here.")
    description: str = Field(default="", description="What the component shows, for the model.")
    props_schema: dict[str, Any] = Field(
        default_factory=dict, description="JSON Schema a view's props are checked against."
    )
    accepts: Any = Field(
        default=None,
        description="What data the component takes, as the UI service says it; not yet typed.",
    )


class Binding(_Slice):
    """A prop bound to a table of a stored result: which rows and columns it shows."""

    ref: str = Field(description="Content name of the stored result (ResultOutline.ref).")
    table: str = Field(description="Name of the table in that result (OutlineTable.name).")


class View(BaseModel):
    """A tree of the UI service's components, what the ``render`` event carries and a chat
    keeps as a message part. Text in a string prop may hold values the harness fills from
    SQL (``{{ sql: ... }}``, ``{{row.x}}``). The format around the bindings is the UI
    service's: keys it adds, on any node, are kept and sent back unchanged."""

    model_config = ConfigDict(frozen=True, extra="allow")

    view_id: str = Field(min_length=1, description="Id of the view, what an update names.")
    tool_call_id: str | None = Field(
        default=None, description="Tool call that showed it (the show call); None otherwise."
    )
    component: str = Field(
        min_length=1, description="Name of a component of the UI service's catalog; opaque here."
    )
    props: dict[str, Any] = Field(
        default_factory=dict, description="The component's props, checked against its schema."
    )
    children: list[View] = Field(default_factory=list, description="Nested views, in order.")
    bind: dict[str, Binding] = Field(
        default_factory=dict, description="Props bound to result tables, by prop name."
    )
    data: dict[str, TablePage] = Field(
        default_factory=dict,
        description="First page of each bound prop, by prop name, resolved by the harness.",
    )
    artifacts: list[ArtifactRef] = Field(
        default_factory=list, description="The stored results the view shows."
    )
    when: str | None = Field(
        default=None,
        description="SQL check the harness runs; the view is shown only when it holds.",
    )

    @model_validator(mode="after")
    def _data_is_of_bound_props(self) -> Self:
        if unbound := sorted(self.data.keys() - self.bind.keys()):
            raise ValueError(f"data of props that are not bound: {', '.join(unbound)}")
        return self


class ToolCallsSource(BaseModel):
    """A view's source: the stored results of a tool's calls in the run and its conversation,
    the calls with these arguments, or every call (``all``: one table, the arguments as
    columns)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tool: str = Field(min_length=1, description="Name of the tool whose results are read.")
    args: dict[str, Any] | None = Field(
        default=None, description="Arguments the calls were made with; None: not narrowed."
    )
    all: bool = Field(default=False, description="True: every call of the tool, as one table.")

    @model_validator(mode="after")
    def _narrowed_or_all(self) -> Self:
        if self.all and self.args is not None:
            raise ValueError("a source is narrowed by args or takes all calls, not both")
        return self


class RefSource(BaseModel):
    """A view's source: one stored result, by its content name."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ref: str = Field(min_length=1, description="Content name of the stored result.")


class ViewAction(BaseModel):
    """What an event on a component does: a governed tool call, its arguments filled in from
    the template (approval as for any call), its result updating ``target``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tool: str = Field(min_length=1, description="Name of the tool the event calls.")
    args: dict[str, Any] = Field(
        default_factory=dict,
        description="Argument template; values like {{row.x}} are filled from the event.",
    )
    target: str | None = Field(
        default=None, description="What the result updates; None: the view the event is on."
    )
