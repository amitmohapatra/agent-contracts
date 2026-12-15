"""A large tool result by reference (ADR 0011): the result is stored once, outside the model's
context, and flattened into tables. The model reads its :class:`ResultOutline`; a screen asks
for a :class:`TablePage` of one table with a :class:`TablePageQuery`. No SQL travels: the
harness builds it from these fields, each column checked against the table's columns."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

#: The type of a column of a flattened result.
ColumnType = Literal["integer", "decimal", "number", "text", "boolean", "json"]
#: How a ``where`` condition compares a column with its value.
WhereOp = Literal["eq", "ne", "gt", "ge", "lt", "le", "contains"]

#: The most sample rows an outline shows of a table.
SAMPLE_ROWS = 3


class OutlineColumn(BaseModel):
    """One column of a table of a stored result."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(description="Column name, as a binding, a query and a page name it.")
    type: ColumnType = Field(
        description="Column type: integer, decimal, number, text, boolean or json."
    )
    title: str | None = Field(
        default=None, description="Label for a person to read; None: the name is the label."
    )
    unit: str | None = Field(
        default=None,
        description="Unit of the values (e.g. %, EUR, units); None when unknown or none.",
        examples=["%", "EUR"],
    )


class OutlineTable(BaseModel):
    """One table a stored result was flattened into: an array of objects, a map keyed by id,
    an array inside rows (a child table), arrays of arrays or column-wise data, or an object
    of numbers (one row)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(
        description="Table name, unique in the result; by its path when last keys clash.",
        examples=["plan_kpis"],
    )
    path: str = Field(
        description="JSON path of the array or map in the result, dot-separated.",
        examples=["data.iris_highcharts.tables.plan_kpis"],
    )
    rows: int = Field(ge=0, description="Number of rows in the table.")
    columns: list[OutlineColumn] = Field(
        default_factory=list, description="The table's columns, in order."
    )
    sample: list[list[Any]] = Field(
        default_factory=list,
        max_length=SAMPLE_ROWS,
        description="At most 3 rows, each a list of values in column order.",
    )
    parent: str | None = Field(
        default=None, description="Name of the parent table of a child table; None otherwise."
    )
    key: str | None = Field(
        default=None,
        description="Column holding the map key or the parent's key, where there is one.",
    )


class ResultOutline(BaseModel):
    """What the model reads of a stored result, in a fixed size whatever the result's size:
    each table's path, name, rows, columns and a few sample rows. Carried in the stored
    result's ``ArtifactRef.metadata["outline"]``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ref: str = Field(
        description="Content name of the stored result: stable for the same content, URL-safe."
    )
    bytes: int = Field(ge=0, description="Size of the stored result in bytes.")
    tables: list[OutlineTable] = Field(
        default_factory=list, description="The tables the result was flattened into."
    )
    truncated: bool = Field(
        default=False,
        description="True when tables or columns were left out to keep the outline's size.",
    )

    @field_validator("tables")
    @classmethod
    def _names_are_unique(cls, tables: list[OutlineTable]) -> list[OutlineTable]:
        names = [table.name for table in tables]
        if twice := sorted({name for name in names if names.count(name) > 1}):
            raise ValueError(f"table names are unique in a result: {', '.join(twice)}")
        return tables


class TablePage(BaseModel):
    """One page of a table of a stored result. A result's content never changes, so a page
    asked again with the same query and cursor is the same page."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    columns: list[str] = Field(description="Names of the page's columns, in order.")
    rows: list[list[Any]] = Field(description="The page's rows, each a list in column order.")
    total: int = Field(ge=0, description="Rows matching the query, over all pages.")
    next: str | None = Field(
        default=None, description="Cursor of the page after this one; None on the last page."
    )


#: A ``where`` condition: the column, how it compares, and the value as text.
Where = tuple[str, WhereOp, str]


class _Slice(BaseModel):
    """What part of a table: the fields a page query and a view's binding share."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    columns: list[str] | None = Field(
        default=None, description="Columns to return, in order; None: every column."
    )
    where: list[Where] = Field(
        default_factory=list,
        description="Conditions all rows meet, each [column, op, value]; op is eq, ne, gt, "
        "ge, lt, le or contains.",
        examples=[[["units", "gt", "5"]]],
    )
    sort: list[str] = Field(
        default_factory=list,
        description="Columns to sort by, in order; a leading '-' sorts that one descending.",
        examples=[["store", "-units"]],
    )
    limit: int = Field(default=50, ge=1, description="Most rows in a page; the harness caps it.")

    @field_validator("sort")
    @classmethod
    def _sort_names_a_column(cls, sort: list[str]) -> list[str]:
        if blank := [entry for entry in sort if not entry.removeprefix("-").strip()]:
            raise ValueError(f"a sort entry names a column: {blank}")
        return sort


class TablePageQuery(_Slice):
    """How to ask for a page of a table: the parameters of the harness's table route
    (``GET /runs/{run}/results/{ref}/tables/{table}``)."""

    search: str | None = Field(
        default=None, description="Text a row contains in any column; None: no search."
    )
    group: list[str] = Field(
        default_factory=list, description="Columns to group rows by; empty: no grouping."
    )
    sum: list[str] = Field(default_factory=list, description="Columns summed within each group.")
    cursor: str | None = Field(
        default=None, description="A page's next cursor, for the page after it; None: the first."
    )
