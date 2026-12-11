# Security and privacy boundary

## Implemented in the local slice

- FastAPI rejects requests unless the connecting peer is a loopback address and the Host is `localhost`, `127.0.0.1`, or `::1`.
- Pydantic models reject unknown fields, unsupported operations and oversized text, arrays, coordinates, or wait durations.
- The active policy applies hard deny precedence and defaults to requiring approval.
- Goal-level explicit prohibitions cannot be overridden by approval.
- Human approval is bound to a canonical proposal hash, observation ID, active policy version and five-minute expiry; it is one use and consumed only during successful re-verification.
- Execution permits are 20-second, single-use random tokens; a conditional SQLite update prevents sequential or concurrent replay in the single gateway process.
- Permit values are returned only in the verification response and are redacted from persisted action-decision events.
- Event payloads form a deterministic SHA-256 chain that can be verified locally.
- Demonstration observations are explicitly labeled synthetic. Their screenshot hashes do not represent actual desktop screenshots.
- Raw screenshot bytes are not captured or uploaded.

## Limits

The local service has no user authentication, roles, multi-tenant isolation, credential rotation, rate limiting, signed export, retention controls, remote upload, screenshot redaction or emergency stop. Any local process that can call the loopback API can currently create goals, policies and review decisions; use the loopback-only default on a trusted workstation. Do not expose the service through a reverse proxy or bind it to a non-loopback interface.

There is no desktop actuator. The execute route consumes a permit and returns `NOT_EXECUTED`. It does not capture a new observation or dispatch desktop input. The current service therefore cannot establish whether an action changed the desktop or whether a requested postcondition was met.

The event chain is tamper-evident against accidental mutation, not immutable storage or a digital signature. An attacker who can rewrite the database can recompute the chain. The operation classifier is a conservative string heuristic, not semantic understanding; policy and structured goals are necessary, and application-specific interpretation remains incomplete.

The project reduces some GUI grounding risks but cannot guarantee that an arbitrary task is semantically correct. Never use this early implementation for live financial accounts or production workflows.
