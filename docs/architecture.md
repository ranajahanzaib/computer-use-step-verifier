# StepGuard architecture

## Current local slice

```mermaid
flowchart LR
  Agent[Existing computer-use agent] --> SDK[Python SDK]
  SDK --> API[Loopback FastAPI gateway]
  API --> Verify[Freshness, target, goal and policy checks]
  Verify --> Native[Rust geometry via PyO3]
  Verify -->|ALLOW| Permit[Single-use 20 second permit]
  Verify -->|REAIM| Agent
  Verify -->|ESCALATE| Review[Local escalation queue]
  Permit --> Adapter[No desktop adapter configured]
  Adapter -->|NOT_EXECUTED| Ledger[SQLite hash-linked evidence]
  API --> Dashboard[Responsive local dashboard]
  Dashboard --> API
```

The gateway validates the proposal against a stored observation and structured goal. A configured versioned policy is applied after mandatory grounding checks; any matching hard deny takes precedence over allows. An approval record can satisfy an approvable escalation only for the same action hash, observation ID, active policy version and expiry. The proposal must pass verification again before a permit is issued. Hard denies cannot be approved.

Coordinate containment and logical-to-physical scaling are evaluated by the Rust geometry crate through PyO3. The crate also exposes bounding-box intersection and intersection-over-union primitives. These are deterministic geometry operations; semantic target matching remains exact role/label/window matching in Python, and screenshot processing is not implemented yet.

The API and dashboard share one SQLite database and one process-local reentrant lock. Run one Uvicorn worker; the process lock does not coordinate multiple worker processes, so multi-worker deployment is unsupported.

## Verification flow

```mermaid
sequenceDiagram
  participant A as Agent
  participant G as Local gateway
  participant P as Policy engine
  participant O as Operator
  participant L as SQLite ledger
  A->>G: Submit typed proposal + observation ID + goal ID
  G->>G: Check age, goal bounds, application, window, target and coordinates
  G->>P: Evaluate active immutable policy version
  P-->>G: Decision, matched rules, reason
  alt ALLOW
    G->>L: Persist decision without permit secret
    G-->>A: Short-lived single-use permit
    A->>G: Execute permit
    G->>L: Atomically consume permit
    G-->>A: NOT_EXECUTED (no actuator installed)
  else REAIM
    G-->>A: Structured reason and candidate targets
  else Approvable ESCALATE
    G->>L: Store exact proposal and pending review
    G-->>O: Review item with expiry
    O->>G: Approve exact action once
    G-->>A: Approval reference; fresh re-verification required
  end
```

## Policy lifecycle

Policy JSON is validated by Pydantic and stored as immutable `(policy_id, version)` rows. Creating a version never activates it. An operator must explicitly activate a stored version; every later decision records that version and matching rule IDs. `/v1/policies/simulate` evaluates a supplied version without changing the active one or writing a permit.

The example [local-safe.json](../policies/local-safe.json) allows grounded R0/R1 activity, requires review for R2/R3, and hard-denies Terminal. R4 and unknown-risk operations remain mandatory approval cases even if an `allow` rule matches.

## OSWorld slice provenance

The manifest [osworld-writer-20.json](../benchmarks/slices/osworld-writer-20.json) pins the upstream OSWorld commit and the SHA-256 of the catalog plus each selected task definition. The selection is the first 20 unique LibreOffice Writer IDs after lexicographic sorting. `scripts/prepare_osworld_slice.py` reproduces it and records external asset URLs without downloading them. The OSWorld repository identifies itself as Apache-2.0; the Hugging Face file-cache card labels its repository Apache-2.0 and says files follow the original OSWorld terms. Individual third-party assets and VM images still need their own rights review before redistribution. No assets or VM images were fetched here.

Live OSWorld execution, task scoring and benchmark measurements have not been run. The manifest is prepared for reproducibility; it does not imply benchmark results.
