# API reference

Every public name of `trellis.contracts`, what it is, and the ports. There is no HTTP API and
no OpenAPI document in this repo: the package is types only. The HTTP API built from these
types is agent-runs' ([its OpenAPI document](https://github.com/amitmohapatra/agent-runs/blob/main/docs/openapi.json),
[its wire reference](https://github.com/amitmohapatra/agent-runs/blob/main/docs/api.md)).

Each field's description, unit and allowed values are in the code (`Field(description=...)`)
and in the JSON Schema of each model (`RunStart.model_json_schema()`). Which type to use for
which job: [Which type do I use?](../README.md#which-type-do-i-use). How the types fit
together: [ARCHITECTURE.md](ARCHITECTURE.md).

## Everything it exports

Every name below is in `trellis.contracts.__all__` and importable from `trellis.contracts`.

### `context`

| Name | What it is |
| --- | --- |
| `AgentExecutionContext` | The frozen identity and lineage of one execution: tenant, user, thread, agent, run lineage, correlation ids and an absolute deadline. Build it with `create`, derive a child with `for_agent`, and use `scope_fields()`, `idempotency_key()` and `log_fields()` |

### `messages`

| Name | What it is |
| --- | --- |
| `AgentRequest` | What an agent was asked to do: objective, input, context, requested skills, constraints and references. `query` is the text a memory retrieval should use |
| `AgentResponse` | What an agent produced: status, data, claims, evidence, artifacts, memory observations, recommended actions, warnings, metrics and error |
| `AgentStatus` | How an execution ended (`SUCCESS`, `PARTIAL`, `ERROR`, `TIMEOUT`, `CANCELLED`, `REJECTED`), or `PAUSED`. `ok` is true for `SUCCESS` and `PARTIAL` |

### `artifacts`

| Name | What it is |
| --- | --- |
| `ArtifactRef` | A pointer to content stored outside the result |
| `EvidenceRef` | Where a claim came from, in the Memory Service's evidence shape |
| `Claim` | One assertion an agent made, with the ids of its evidence |
| `RecommendedAction` | A next step the agent proposes, with a short rationale |
| `MemoryObservation` | Something the agent wants remembered. Its `kind` is checked against `OBSERVATION_KINDS` |
| `ObservationKind` | The `kind` literal: `MESSAGE`, `FILE`, `AGENT_RESULT`, `TOOL_RESULT`, `DECISION`, `FEEDBACK`, `EVENT`, `IMPORT` |
| `AgentWarning` | A non-fatal problem the caller should see |
| `OBSERVATION_KINDS` | The observation kinds the Memory Service accepts |

### `tool`

| Name | What it is |
| --- | --- |
| `ToolSpec` | What a tool is: name, schemas, source or server, idempotency, side effects and authorization metadata |
| `ToolCall` | One call: the tool, its arguments, and an optional idempotency key |
| `ToolOutcome` | The normalised result of a call. Assignments are validated |
| `ToolStatus` | `ok`, `error`, `timeout`, `rejected`, `cancelled`. It is a `StrEnum`, so `outcome.status == "ok"` holds |
| `ToolSource` | Where a tool comes from, `ToolSpec.source`: `local`, `mcp`, `memory`, `openapi`, `a2a` |

### `model`

| Name | What it is |
| --- | --- |
| `ModelRequest` | One model invocation: model, provider, prompt or messages, params and tools |
| `ModelResponse` | The normalised result. `raw` keeps the provider object, and `coerce` wraps any provider response |
| `ModelUsage` | Token and cost accounting. `extract` reads the common provider spellings and never invents counts |
| `Endpoint` | Where a model is and how to reach it: `base_url`, `gateway` and `auth` (names each consumer looks up in its registry), `model`, `api_key` (a `SecretStr`: a sender writes `get_secret_value()` onto the wire) and `profile` |
| `ModelProfile` | What a model accepts, as data: `reasoning_output`, `temperature`, `max_output_tokens`, `tool_calling`. LangChain's model-profile keys, so `ModelProfile.model_validate(chat_model.profile)` works |

### `errors`

| Name | What it is |
| --- | --- |
| `AgentError` | A normalised, serialisable failure with `category`, `retryable` and `source`. `AgentError.of(exc)` builds one from any exception, keeping the exception's own `retryable` when it has one; `category=` and `retryable=` win when passed, and a `source=` outside `ErrorSource` leaves the source `None` with the name in `details.source_detail` |
| `ErrorCategory` | The closed set of failure categories |
| `ErrorSource` | The components that report failures, `AgentError.source`: `agent-runs`, `tools`, `mcp`, `a2a`, `memory` and the harness's adapters (`function`, `langgraph`, `openai_agents`, `claude_agent_sdk`, `acp`, `react`). A qualified `mcp.<tool>` is stored as `mcp` with the tool in `details.source_detail` |
| `ERROR_SOURCES` | `ErrorSource` as a set |
| `classify` | Best-effort category for any exception, including Memory Service SDK, bifrost-sdk and `httpx` errors matched by class name (nearest class first). Every timeout is `TIMEOUT` |
| `AgentPaused` | Raised by an agent to suspend the run and ask a person something. It is not an error |
| `HarnessError` | Base of the failures a harness raises. Each subclass carries its own `code`, `category` and `retryable` |
| `ConfigurationError` | A misconfiguration (`VALIDATION`) |
| `AgentTimeoutError` | The execution ran out of time (`TIMEOUT`, retryable) |
| `AgentCancelledError` | The execution was cancelled (`CANCELLED`) |
| `PolicyDeniedError` | A policy refused the execution, a tool or a model (`POLICY`) |
| `MemoryUnavailableError` | The Memory Service could not be reached (`MEMORY`, retryable) |
| `ModelError` | A model call failed (`MODEL`) |
| `ToolError` | A tool call failed (`TOOL`) |
| `ToolNotFoundError` | A `ToolError` for a tool that does not exist (`VALIDATION`) |
| `ResultValidationError` | An agent's result failed validation (`VALIDATION`) |
| `is_pause_signal` | Whether an exception suspends the run (an `AgentPaused`, or one of LangGraph's suspend signals, matched by class name) and is no failure |

`trellis.contracts.errors` also has `RETRYABLE_CATEGORIES`.

### `results`

| Name | What it is |
| --- | --- |
| `ResultOutline` | What the model reads of a stored tool result, whatever its size: its `ref`, `bytes`, `tables` and whether some were left out (`truncated`). Carried in the result's `ArtifactRef.metadata["outline"]` |
| `OutlineTable` | One table the result was flattened into: `name` (unique), `path`, `rows`, `columns`, at most 3 `sample` rows, `parent` and `key` |
| `OutlineColumn` | A column: `name`, `type` (a `ColumnType`), optional `title` and `unit` |
| `ColumnType` | `integer`, `decimal`, `number`, `text`, `boolean`, `json` |
| `TablePage` | A page of a table: `columns`, `rows`, `total` and the `next` cursor |
| `TablePageQuery` | How to ask for a page: `columns`, `where` (`[column, op, value]`), `search`, `sort` (`-` for descending), `group`, `sum`, `limit`, `cursor`. No SQL |
| `WhereOp` | `eq`, `ne`, `gt`, `ge`, `lt`, `le`, `contains` |

### `views`

| Name | What it is |
| --- | --- |
| `View` | A tree of the UI service's components (`component`, an opaque name), its `props`, `children`, props bound to tables (`bind`) with their first pages (`data`), its `view_id`, `tool_call_id`, `artifacts` and an SQL condition `when`. Sent as the `CUSTOM` event `render`. Its format around the bindings is the UI service's: keys it adds, on any node, are kept unchanged; `bind` stays strict |
| `Binding` | A prop bound to a table of a stored result: `ref`, `table`, and `columns`, `where`, `sort`, `limit` |
| `ComponentSpec` | One entry of the UI service's catalog: `name`, `description`, `props_schema`, `accepts`. Fields it does not know are ignored |
| `ToolCallsSource` | A source: a tool's stored results, narrowed by `args` or every call (`all`) |
| `RefSource` | A source: one stored result by `ref` |
| `ViewAction` | What a component event does: a governed call of `tool` with an `args` template, its result updating `target` |

### `runs`

| Name | What it is |
| --- | --- |
| `RunStatus` | Where a run is: `QUEUED`, `RUNNING`, `PAUSED` or a final status spelled like `AgentStatus`. `can_become` is the state machine and `final` says whether it has ended |
| `RunStart` | What starting a run records. It is agent-runs' create body, and `from_request` builds it from an `AgentRequest`. Optional: `deadline`, `timeout_seconds` (working time), `agent_version`, and how a queued run waits its turn: `priority` (higher first) and `concurrency_key` (runs sharing it run a few at a time) |
| `RunRecord` | A run as a store keeps it: the start plus status, output, error, the interrupt it waits on, the last resolution, an opaque `checkpoint` and the attempt. `read(data)` reads one back from a store or a service, dropping fields this version does not know at every depth. `moved(to, **changes)` is the record after a status change: it refuses a move `can_become` refuses, and clears `awaiting` (unless the run pauses) and `checkpoint` (when it ends, unless `keep_checkpoint`) |
| `RunEvent` | One event of a run's stream, in the AG-UI vocabulary, ordered by `sequence` within an `attempt`. `render(ctx, view, sequence)` sends a `View` as the `CUSTOM` event `render` |
| `ToolResultData` | A `TOOL_CALL_RESULT`'s `data` read with `of(event)`: the `output` (or its preview), `truncated` and the stored result's `artifacts`; other keys kept |
| `RunEventType` | The event vocabulary: AG-UI's names plus `CONTEXT_LOADED` and `INTERRUPT` |
| `RunOutcome` | How a run finished, as `RUN_FINISHED` reports it. `from_status` maps a settled status to it |
| `Interrupt` | The record of a paused run: the question, the expected answer shape (`expects`) and its widget hints (`ui_schema`), the UI hint (`ui`), options (plain strings or `Option`s) and whether several may be picked (`multiple`), the asker's own screen (`component`, `props`), payload, the tool call under approval, the assignee, the deadline and the escalation |
| `Option` | One choice an interrupt offers: the `value` an answer carries, and the `label` and `description` a person sees, and `recommended` on the one the asker recommends (its `description` saying why) |
| `InterruptReason` | `QUESTION`, `APPROVAL`, `REVIEW`, `CHOICE`, `AUTH` |
| `InterruptUI` | The control a surface renders, `Interrupt.ui`: `approve`, `form`, `table`, `diff`, `choice` |
| `InterruptResolution` | How an interrupt was answered, with the reviewer's `comment` and how far an approval reaches (`remember`: `once`, the conversation (`run`), or `always` for the user until revoked). `resolves` checks it answers that interrupt, `problem_with` says why it cannot (another interrupt or run, or an approval remembered beyond its call with no tool call under approval), and `to_feedback` gives the feedback for a tool-call decision |
| `InterruptRemember` | `InterruptResolution.remember`: `once`, `run` or `always` |
| `InterruptDecision` | `ANSWER`, `APPROVE`, `REJECT`, `EDIT`, `CANCEL` |
| `ScheduleSpec` | A standing intent: which agent, what input, which cadence and timezone, on whose behalf; `timeout_seconds`, `agent_version`, `priority` and `concurrency_key` are copied into every fired run, and `metadata` into its metadata under the fire's own keys; `end_at` (optional, in UTC) is the instant from which it fires no more |
| `Schedule` | A schedule as agent-runs keeps it: the spec plus its id, author and the history of its fires. `read(data)` reads one back, as `RunRecord.read` does. `run_start(fire_time=...)` is the `RunStart` of the run a fire queues: the fields a spec shares with a start, the schedule's `metadata` under the fire's keys, and the idempotency key `<schedule_id>@<fire time in UTC>` |

### `feedback` and `evaluation`

| Name | What it is |
| --- | --- |
| `Feedback` | One judgement about one target. `for_context` binds it to the identity of the request it was given in |
| `FeedbackTargetKind` | `run`, `answer`, `memory`, `tool_call`, `brief`, `procedure`. The Memory Service keeps `run`, `memory`, `tool_call` and `procedure`, and refuses `answer` and `brief` |
| `FeedbackVerdict` | `confirm`, `reject`, `correct`, `approve`, `edit`. `correct` and `edit` need a `correction` |
| `FeedbackSource` | `human`, `judge`, `interrupt`, `system` (derived from a run's final status) |
| `JudgeVerdict` | A judge's score in [0, 1] with its method, model and cost. `as_feedback` turns it into a `Feedback` on the run |
| `JudgeMethod` | `grounded` (deterministic citation and claim checks) or `llm` |
| `AgentEvalEvent` (from `events`) | What a judge scores a finished run from. It carries references, not payloads |

### `descriptors` and `a2a`

| Name | What it is |
| --- | --- |
| `AgentDescriptor` | An agent's identity and skills. `build` accepts plain skill ids |
| `SkillDescriptor` | One skill: id, version, description, schemas and tags |
| `AgentCard` | The A2A 1.0 Agent Card. `from_descriptor` maps a descriptor, `to_a2a` writes camelCase JSON without the platform's `metadata`, and `from_a2a` reads a foreign card as data |
| `AgentSkill` | A skill on the card |
| `AgentCapabilities` | Streaming, push notifications, state history and extensions |
| `AgentProvider` | The organisation behind the agent, with an http(s) URL |
| `AgentInterface` | Another URL and transport the same agent answers on |
| `A2A_PROTOCOL_VERSION` | `"1.0"`, the protocol `a2a-sdk` 1.x speaks |

### `ids`

| Name | What it is |
| --- | --- |
| `new_id(prefix)` | A fresh opaque id, such as `run_<hex>` |
| `stable_id(*parts, prefix, size)` | A deterministic id derived from its parts, so a retry produces the same id |
| `safe_id(value, max_len)` | Any value coerced into the id alphabet shared with the Memory Service |
| `now()` | The platform clock: timezone-aware UTC |

## The ports

Each port is a `runtime_checkable` `Protocol` in `trellis.contracts.ports`, so an
implementation conforms by shape and imports no base class from here.

| Port | Methods | Use it when you need to |
| --- | --- | --- |
| `ModelClient` | `invoke`, `structured`, `stream` | call a model provider without naming the provider |
| `ToolClient` | `list_tools`, `call` | run tools from local callables, an MCP server or a gateway |
| `ArtifactClient` | `put`, `get` | keep large payloads out of results and graph state |
| `MemoryPort` | `enabled`, `retrieve`, `observe`, `record_input`, `record_output`, `describe` | read from and write to the Memory Service (or switch memory off) |
| `TelemetryProvider` | `start_span`, `record_event`, `record_metric`, `flush` | emit spans, events and metrics |
| `TelemetryRedactor` | `redact_attributes`, `redact_input`, `redact_output` | strip what may not leave the process before it reaches a backend, a UI or a webhook |
| `EvaluationProvider` | `score`, `submit_dataset_item` | write scores and dataset items to the tracing backend (feedback goes to the Memory Service instead) |
| `AgentPolicyProvider` | `authorize_execution`, `authorize_tool`, `authorize_model` | allow or refuse a run, a tool call or a model call |
| `EventSink` | `publish` | deliver a run's `RunEvent` stream: SSE, a webhook outbox, a test collector |
| `Judge` | `judge` | score a finished run off the critical path (`None` means it abstained) |
| `AgentDirectory` | `get`, `find`, `publish` | find agents another agent may call, as `AgentCard`s |
| `AgentInterceptor` | `name`, `order`, `before`, `after`, `on_error` | add an ordered stage to the execution pipeline |

`ports.Runtime` (the object an interceptor is handed) is deliberately `Any`, because the
concrete runtime belongs to whatever executes the agent.

Runs have no port. Their client is `trellis.runs.RunsClient` (pip `trellis-runs`, shipped
from agent-runs), whose verbs are agent-runs' operation ids: `start`, `claim`, `heartbeat`,
`pause`, `resume`, `finish`, `get`, `list`. Its requests and replies are the types here
(`RunStart`, `Interrupt`, `InterruptResolution`, `RunRecord`). Which sibling repo implements which
port today is in [docs/ARCHITECTURE.md](ARCHITECTURE.md#the-ports).
