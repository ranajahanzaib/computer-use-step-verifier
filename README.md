# StepGuard

**Verify intent. Ground targets. Keep an evidence trail.**

![StepGuard dashboard overview in demonstration mode](docs/screenshots/overview.png)

_The dashboard running locally in demo mode, with three synthetic decisions (ALLOW, REAIM, ESCALATE) produced by the real policy engine._

StepGuard is a local-first verification gateway for computer-use agents. Agents submit versioned structured action intents; the gateway checks an operator-authorized goal, a fresh observation, the active window, accessibility target, click coordinates, and deterministic risk policy before it can issue a single-use permit.

StepGuard provides a local verification gateway, strict Pydantic protocol models, fail-closed policy and grounding, an asynchronous Python SDK, Typer CLI, Rust geometry extension, SQLite hash-chained event ledger, and API-backed dashboard. See the [project status and roadmap](PLAN.md) for the implemented scope and work that is not included yet.

The local slice also includes immutable JSON policy versions, deny-overrides evaluation, explicit policy activation and simulation, and an escalation queue. Human approvals are short-lived, one-use, and bound to the original proposal hash, observation, and active policy version. Approved actions must be verified again. The dashboard supports approve, reject, re-aim, and abort review actions.

## Quickstart

Requirements: Python 3.12 or newer, [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) 22 or newer, [pnpm](https://pnpm.io/) 12, and the Rust stable toolchain (Cargo builds the PyO3 geometry extension).

```bash
uv sync
pnpm install --frozen-lockfile
make demo
```

Open [http://localhost:3000](http://localhost:3000). The UI identifies demonstration mode and loads its metrics and event history from the local gateway API.

Use `make doctor` to inspect local readiness, `make test` for core invariant tests, and `make lint` / `make typecheck` for static checks. `STEPGUARD_DB` sets the SQLite path. See `.env.example`.

## Screenshots

| Review queue                                                                    | Policies                                                            |
| ------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| ![Review queue with a pending R4 escalation](docs/screenshots/review-queue.png) | ![Active immutable policy and rules](docs/screenshots/policies.png) |
| **Evidence ledger**                                                             | **API docs (`/docs`)**                                              |
| ![Hash-chained event stream](docs/screenshots/evidence.png)                     | ![Swagger UI](docs/screenshots/api-docs.png)                        |

## Minimal integration

Start the demonstration gateway, then register an authorized goal and a fresh observation with `POST /v1/goals` and `POST /v1/observations`. The API docs are available at `/docs`. Once those records exist, an agent can submit a typed proposal for verification:

```python
import asyncio

from stepguard import ActionIntent, StepGuard
from stepguard.models import Action, Intent, Target

proposal = ActionIntent(
    run_id="run-1",
    step_id="step-1",
    observation_id="obs-1",
    goal_id="goal-1",
    action=Action(type="click", x=120, y=80, coordinate_space="physical_screen"),
    intent=Intent(
        operation="open_document",
        target=Target(
            role="button", label="Open", application="Writer", window_id="window-1"
        ),
    ),
)

async def main() -> None:
    guard = StepGuard("http://127.0.0.1:3000")
    decision = await guard.verify(proposal)
    if decision["decision"] == "ALLOW":
        result = await guard.execute(decision["permit"])
        print(result["outcome"])  # NOT_EXECUTED until a desktop adapter is available

asyncio.run(main())
```

The gateway has no desktop actuator. `execute` consumes the permit once and returns `NOT_EXECUTED`, stating that no input was dispatched. This outcome is not task completion.

The unauthenticated API checks loopback peer and Host. Keep it on a trusted workstation; do not expose it through a proxy or bind it to a non-loopback address.

## Decisions and risk

- **ALLOW** — local grounding and goal checks passed; a 20-second, single-use permit is returned.
- **REAIM** — stale observation, absent/moved target, unexpected modal, or mismatched application/window. No corrected action is dispatched.
- **ESCALATE** — goal or application authorization failed, an operation is forbidden, or a consequential/unknown action needs a human. Explicit prohibitions are not overridable.

Unknown operations and R4 operations fail closed. The initial deterministic classifier is intentionally conservative and string-based; it is not a substitute for application-specific policy. The Rust/PyO3 core currently provides checked screen geometry and coordinate scaling. Screenshot values remain SHA-256 references only; the engine does not perform image matching, screenshot capture, redaction, or calibrated semantic verification.

## Local API

| Method | Route                          | Purpose                                                                  |
| ------ | ------------------------------ | ------------------------------------------------------------------------ |
| `POST` | `/v1/goals`                    | Store structured, trusted authorization constraints                      |
| `POST` | `/v1/observations`             | Store a timestamped screenshot digest and accessibility nodes            |
| `POST` | `/v1/actions/verify`           | Evaluate a structured intent and persist its decision                    |
| `POST` | `/v1/actions/execute`          | Consume a one-time permit; currently no adapter is configured            |
| `GET`  | `/v1/policies`                 | Read immutable versions and the active policy                            |
| `POST` | `/v1/policies`                 | Add the next immutable policy version                                    |
| `POST` | `/v1/policies/{id}/activate`   | Explicitly activate a stored version                                     |
| `POST` | `/v1/policies/simulate`        | Simulate a proposal against an unactivated version                       |
| `GET`  | `/v1/escalations`              | Inspect pending and historical reviews                                   |
| `POST` | `/v1/escalations/{id}/approve` | Approve one exact proposal for five minutes; re-verification is required |
| `POST` | `/v1/escalations/{id}/reject`  | Reject an approvable escalation                                          |
| `POST` | `/v1/escalations/{id}/reaim`   | Request a new proposal; no action is corrected automatically             |
| `POST` | `/v1/escalations/{id}/abort`   | Abort the review path                                                    |
| `GET`  | `/v1/events`                   | Read the local hash-linked event history                                 |
| `GET`  | `/v1/metrics/overview`         | API-derived dashboard metrics                                            |
| `GET`  | `/v1/evidence/verify`          | Verify the local event chain                                             |

## Security boundary and limitations

Keep the gateway on loopback. This initial version has no user authentication or multi-tenant API, no remote evidence upload, no OSWorld, AT-SPI, Playwright, or LibreOffice adapter, no screenshot capture, and no Cloudflare service. Rust/PyO3 geometry is active in coordinate grounding, but screenshot-difference and accessibility-tree analysis remain unimplemented. The gateway does not dispatch desktop input, so it cannot claim execution success. The local hash chain is tamper-evident against accidental edits, not a signature or protection against an attacker who can rewrite the database and recompute the chain. Screenshots and application contents remain local.

Never connect this early gateway to live financial or production workflows. The project reduces some grounding errors; it cannot guarantee semantic correctness for arbitrary GUI tasks.

## Layout

```text
apps/dashboard/                 API-backed local operations dashboard
packages/python-sdk/stepguard/  Models, policy, gateway, ledger, SDK and CLI
tests/                          Deterministic safety invariant checks
```

## Development

```bash
make setup
pnpm install --frozen-lockfile
make test
make lint
make typecheck
make dev
```

`make dev` runs the React dashboard at `http://localhost:3000` and the local API at `http://localhost:8000`; API calls are proxied by Vite. Tests that start a local gateway bypass any ambient `HTTP_PROXY`/`HTTPS_PROXY` for loopback. `make demo` builds the dashboard and serves it with the demonstration API on port 3000.

Demo mode activates the example policy at `policies/local-safe.json` and seeds three labeled synthetic decisions through the real policy engine. Those fixtures contain a screenshot hash reference, not a desktop screenshot.

`make benchmark-prepare` regenerates the pinned 20-task OSWorld Writer manifest from official task definitions; it downloads no task assets or VM images. `make benchmark` runs an offline synthetic fault-injection suite through the actual policy and Rust-backed coordinate grounding engine and records measured local latency. Those results are not OSWorld scores. `make benchmark-report` displays the latest generated report. Live OSWorld, screenshot capture, production authentication, desktop execution, and Cloudflare deployment remain unimplemented. See [architecture](docs/architecture.md) and [security](docs/security.md).

## License & Custom Work

[![Hire me](https://img.shields.io/badge/Open%20to%20work-work%40withrana.com-brightgreen)](mailto:work@withrana.com) [![LinkedIn](https://img.shields.io/badge/LinkedIn-workwithrana-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/workwithrana)
[![Upwork](https://img.shields.io/badge/Upwork-Hire%20Me-14A800?style=flat&logo=upwork&logoColor=white)](https://www.upwork.com/freelancers/~01bbcf6edb91a8df5f)
[![Contra](https://img.shields.io/badge/Contra-Hire%20Me-000000?style=flat)](https://contra.com/ranajahanzaib/)

**License:** MIT, see [LICENSE](LICENSE). Free for personal, academic, and commercial use.

**Author:** Rana Jahanzaib

**Need this built for your stack?** Email me what you're working on: work@withrana.com
