"""Local verification gateway API and dashboard shell."""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import secrets
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from functools import wraps
from pathlib import Path
from threading import RLock
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from .engine import classify, digest, evaluate
from .models import (
    AccessibilityNode,
    Action,
    ActionIntent,
    ActionType,
    Decision,
    DecisionKind,
    EscalationReview,
    ExecutionRequest,
    ExecutionResult,
    Goal,
    Intent,
    Observation,
    Outcome,
    Policy,
    PolicyActivation,
    PolicyCreate,
    PolicySimulation,
    Target,
)
from .store import Ledger

ledger = Ledger()
DB_LOCK = RLock()


def serialized[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """Serialize access to this process's shared SQLite connection."""

    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
        with DB_LOCK:
            return function(*args, **kwargs)

    return wrapped


def proposal_digest(proposal: ActionIntent) -> str:
    payload = proposal.model_dump(mode="json")
    payload.pop("approval_id", None)
    return digest(payload)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if os.getenv("STEPGUARD_MODE", "local") == "demo":
        seed_demo()
    yield
    ledger.db.close()


app = FastAPI(
    title="StepGuard API",
    version="1.0.0",
    description="Local-first action verification gateway",
    lifespan=lifespan,
)
_dashboard_paths = (
    Path(__file__).resolve().parents[3] / "apps" / "dashboard" / "dist",
    Path(__file__).resolve().parents[1] / "apps" / "dashboard" / "dist",
)
WEB = next(
    (path / "index.html" for path in _dashboard_paths if (path / "index.html").is_file()),
    _dashboard_paths[0] / "index.html",
)


@app.middleware("http")
async def loopback_only(request: Request, call_next: Any) -> Any:
    """Keep the unauthenticated local control plane on loopback only."""
    peer = request.client.host if request.client else ""
    try:
        is_loopback = ipaddress.ip_address(peer).is_loopback
    except ValueError:
        is_loopback = False
    host = (request.url.hostname or "").lower()
    if not is_loopback or host not in {"localhost", "127.0.0.1", "::1"}:
        return JSONResponse(status_code=403, content={"detail": "StepGuard API is loopback-only"})
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
def dashboard() -> Any:
    if not WEB.exists():
        raise HTTPException(404, "Dashboard files are missing")
    return FileResponse(WEB)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": os.getenv("STEPGUARD_MODE", "local")}


@app.get("/ready")
@serialized
def ready() -> dict[str, bool]:
    return {"ready": ledger.verify_chain()}


@app.post("/v1/goals")
@serialized
def create_goal(goal: Goal) -> dict[str, str]:
    ledger.save_json("goals", goal.id, goal.model_dump(mode="json"))
    ledger.append("goal.authorized", goal.model_dump(mode="json"))
    return {"id": goal.id, "status": "stored"}


@app.post("/v1/observations")
@serialized
def create_observation(observation: Observation) -> dict[str, str]:
    ledger.save_json("observations", observation.id, observation.model_dump(mode="json"))
    ledger.append(
        "observation.captured",
        {"observation_id": observation.id, "screenshot_sha256": observation.screenshot_sha256},
    )
    return {"id": observation.id, "status": "stored"}


@app.get("/v1/policies")
@serialized
def list_policies() -> dict[str, Any]:
    rows = ledger.db.execute(
        "SELECT payload FROM policies ORDER BY policy_id,version DESC"
    ).fetchall()
    active = ledger.db.execute(
        "SELECT policy_id,version FROM active_policy WHERE singleton=1"
    ).fetchone()
    return {
        "items": [json.loads(row[0]) for row in rows],
        "active": {"id": active[0], "version": active[1]} if active else None,
    }


@app.post("/v1/policies", status_code=201)
@serialized
def create_policy(request: PolicyCreate) -> dict[str, Any]:
    policy = request.policy
    latest = ledger.db.execute(
        "SELECT MAX(version) FROM policies WHERE policy_id=?", (policy.id,)
    ).fetchone()[0]
    if policy.version != (latest or 0) + 1:
        raise HTTPException(409, "Policy versions are immutable and must increase by one.")
    payload = policy.model_dump(mode="json")
    ledger.db.execute(
        "INSERT INTO policies(policy_id,version,payload,created) VALUES(?,?,?,?)",
        (policy.id, policy.version, json.dumps(payload, sort_keys=True), time.time()),
    )
    ledger.db.commit()
    ledger.append("policy.version.created", payload)
    return {"id": policy.id, "version": policy.version, "status": "created_not_active"}


@app.post("/v1/policies/{policy_id}/activate")
@serialized
def activate_policy(policy_id: str, activation: PolicyActivation) -> dict[str, Any]:
    payload = ledger.get_policy(policy_id, activation.version)
    if payload is None:
        raise HTTPException(404, "Policy version does not exist")
    ledger.db.execute(
        "INSERT INTO active_policy(singleton,policy_id,version) VALUES(1,?,?) "
        "ON CONFLICT(singleton) DO UPDATE SET policy_id=excluded.policy_id, "
        "version=excluded.version",
        (policy_id, activation.version),
    )
    ledger.db.commit()
    ledger.append("policy.version.activated", {"id": policy_id, "version": activation.version})
    return {"id": policy_id, "version": activation.version, "status": "active"}


@app.get("/v1/policies/{policy_id}/versions")
@serialized
def policy_versions(policy_id: str) -> dict[str, Any]:
    rows = ledger.db.execute(
        "SELECT payload FROM policies WHERE policy_id=? ORDER BY version DESC", (policy_id,)
    ).fetchall()
    return {"items": [json.loads(row[0]) for row in rows]}


@app.post("/v1/policies/simulate")
def simulate_policy(request: PolicySimulation) -> dict[str, Any]:
    result = evaluate(request.proposal, request.observation, request.goal, policy=request.policy)
    return result.decision.model_dump(mode="json")


@app.post("/v1/actions/verify")
@serialized
def verify(proposal: ActionIntent) -> dict[str, Any]:
    obs_data = ledger.get_json("observations", proposal.observation_id)
    goal_data = ledger.get_json("goals", proposal.goal_id)
    if not obs_data or not goal_data:
        raise HTTPException(404, "Referenced observation or authorized goal does not exist")
    goal = Goal.model_validate(goal_data)
    policy_data = ledger.active_policy()
    policy = Policy.model_validate(policy_data) if policy_data else None
    approval_requested = proposal.approval_id is not None
    approval = None
    proposal_payload = proposal.model_dump(mode="json")
    proposal_hash = proposal_digest(proposal)
    if proposal.approval_id:
        approval = ledger.db.execute(
            "SELECT * FROM approvals WHERE id=?", (proposal.approval_id,)
        ).fetchone()
    policy_version = f"{policy.id}:{policy.version}" if policy else None
    human_approved = bool(
        approval
        and not approval["used"]
        and approval["expires"] >= time.time()
        and approval["proposal_hash"] == proposal_hash
        and approval["observation_id"] == proposal.observation_id
        and approval["policy_version"] == policy_version
    )
    result = evaluate(
        proposal,
        Observation.model_validate(obs_data),
        goal,
        actions_used=ledger.action_count(goal.id),
        policy=policy,
        human_approved=human_approved,
        approval_requested=approval_requested,
    )
    decision = result.decision
    if decision.decision == DecisionKind.ESCALATE and decision.approvable:
        escalation_id = f"esc_{uuid.uuid4().hex}"
        decision = decision.model_copy(update={"escalation_id": escalation_id})
        payload = {
            "proposal": proposal_payload,
            "decision": decision.model_dump(mode="json"),
            "created_at": time.time(),
        }
        ledger.db.execute(
            "INSERT INTO escalations(id,action_id,proposal_hash,observation_id,policy_version, "
            "approvable,status,expires,payload) VALUES(?,?,?,?,?,?,?,?,?)",
            (
                escalation_id,
                proposal.step_id,
                proposal_hash,
                proposal.observation_id,
                policy_version,
                1,
                "pending",
                time.time() + 300,
                json.dumps(payload, sort_keys=True),
            ),
        )
        ledger.db.commit()
        ledger.append("approval.requested", {"escalation_id": escalation_id}, proposal.run_id)
    if decision.decision == DecisionKind.ALLOW and result.permit_digest:
        if approval_requested:
            ledger.db.execute("BEGIN IMMEDIATE")
            consumed = ledger.db.execute(
                "UPDATE approvals SET used=1 WHERE id=? AND used=0 AND expires>=? "
                "AND proposal_hash=? AND observation_id=? AND policy_version IS ?",
                (
                    proposal.approval_id,
                    time.time(),
                    proposal_hash,
                    proposal.observation_id,
                    policy_version,
                ),
            ).rowcount
            if consumed != 1:
                ledger.db.rollback()
                decision = Decision(
                    decision=DecisionKind.ESCALATE,
                    reason=(
                        "Approval was concurrently consumed or expired; "
                        "verify again with fresh review."
                    ),
                    risk=classify(proposal.intent.operation),
                    action_id=proposal.step_id,
                    policy_version=policy_version,
                )
            else:
                ledger.db.commit()
        if decision.decision == DecisionKind.ALLOW:
            ledger.db.execute(
                "INSERT INTO permits(digest,action_id,action_hash,expires) VALUES(?,?,?,?)",
                (
                    result.permit_digest,
                    decision.action_id,
                    digest(proposal.model_dump(mode="json")),
                    decision.permit_expires_at,
                ),
            )
            ledger.db.commit()
    persisted_decision = decision.model_dump(mode="json")
    persisted_decision["permit"] = None
    ledger.append(
        "action.decision",
        {
            "proposal": proposal.model_dump(mode="json"),
            "decision": persisted_decision,
        },
        proposal.run_id,
    )
    return decision.model_dump(mode="json")


@serialized
def review_escalation(escalation_id: str, review: EscalationReview, choice: str) -> dict[str, Any]:
    row = ledger.db.execute("SELECT * FROM escalations WHERE id=?", (escalation_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Escalation not found")
    if row["action_id"] != review.action_id:
        raise HTTPException(409, "Review action ID does not match the escalated proposal")
    if row["status"] != "pending":
        raise HTTPException(409, f"Escalation is already {row['status']}")
    if row["expires"] < time.time():
        ledger.db.execute("UPDATE escalations SET status='expired' WHERE id=?", (escalation_id,))
        ledger.db.commit()
        raise HTTPException(409, "Escalation expired; submit a fresh proposal")
    if choice == "approve" and not row["approvable"]:
        raise HTTPException(403, "This escalation is a non-overridable policy denial")
    approval_id = secrets.token_urlsafe(32) if choice == "approve" else None
    status = {
        "approve": "approved",
        "reject": "rejected",
        "reaim": "reaim_requested",
        "abort": "aborted",
    }[choice]
    if choice == "approve":
        ledger.db.execute(
            "INSERT INTO approvals(id,escalation_id,proposal_hash,observation_id,policy_version, "
            "expires) "
            "VALUES(?,?,?,?,?,?)",
            (
                approval_id,
                escalation_id,
                row["proposal_hash"],
                row["observation_id"],
                row["policy_version"],
                time.time() + 300,
            ),
        )
    ledger.db.execute("UPDATE escalations SET status=? WHERE id=?", (status, escalation_id))
    ledger.db.commit()
    ledger.append(
        f"approval.{status}",
        {"escalation_id": escalation_id, "action_id": review.action_id, "reason": review.reason},
    )
    return {
        "id": escalation_id,
        "status": status,
        "approval_id": approval_id,
        "next_step": "reverify the same proposal with approval_id"
        if approval_id
        else "no execution permit issued",
    }


@app.get("/v1/escalations")
@serialized
def list_escalations(status: str | None = None, limit: int = 100) -> dict[str, Any]:
    if limit < 1 or limit > 500:
        raise HTTPException(422, "limit must be between 1 and 500")
    if status is not None and status not in {
        "pending",
        "approved",
        "rejected",
        "reaim_requested",
        "aborted",
        "expired",
    }:
        raise HTTPException(422, "unsupported escalation status")
    if status:
        rows = ledger.db.execute(
            "SELECT * FROM escalations WHERE status=? ORDER BY expires DESC LIMIT ?",
            (status, limit),
        ).fetchall()
    else:
        rows = ledger.db.execute(
            "SELECT * FROM escalations ORDER BY expires DESC LIMIT ?", (limit,)
        ).fetchall()
    return {
        "items": [
            {
                "id": r["id"],
                "action_id": r["action_id"],
                "status": r["status"],
                "approvable": bool(r["approvable"]),
                "expires_at": r["expires"],
                "payload": json.loads(r["payload"]),
            }
            for r in rows
        ]
    }


@app.get("/v1/escalations/{escalation_id}")
@serialized
def get_escalation(escalation_id: str) -> dict[str, Any]:
    row = ledger.db.execute("SELECT * FROM escalations WHERE id=?", (escalation_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Escalation not found")
    return {
        "id": row["id"],
        "action_id": row["action_id"],
        "status": row["status"],
        "approvable": bool(row["approvable"]),
        "expires_at": row["expires"],
        "payload": json.loads(row["payload"]),
    }


@app.post("/v1/escalations/{escalation_id}/approve")
def approve_escalation(escalation_id: str, review: EscalationReview) -> dict[str, Any]:
    return review_escalation(escalation_id, review, "approve")


@app.post("/v1/escalations/{escalation_id}/reject")
def reject_escalation(escalation_id: str, review: EscalationReview) -> dict[str, Any]:
    return review_escalation(escalation_id, review, "reject")


@app.post("/v1/escalations/{escalation_id}/reaim")
def reaim_escalation(escalation_id: str, review: EscalationReview) -> dict[str, Any]:
    return review_escalation(escalation_id, review, "reaim")


@app.post("/v1/escalations/{escalation_id}/abort")
def abort_escalation(escalation_id: str, review: EscalationReview) -> dict[str, Any]:
    return review_escalation(escalation_id, review, "abort")


@app.post("/v1/actions/execute", response_model=ExecutionResult)
@serialized
def execute(request: ExecutionRequest) -> ExecutionResult:
    token_digest = hashlib.sha256(request.permit.encode()).hexdigest()
    # A conditional write claims the permit atomically, including under concurrent requests.
    ledger.db.execute("BEGIN IMMEDIATE")
    row = ledger.db.execute(
        "UPDATE permits SET used=1 WHERE digest=? AND used=0 AND expires>=? RETURNING action_id",
        (token_digest, time.time()),
    ).fetchone()
    if not row:
        ledger.db.rollback()
        raise HTTPException(409, "Permit is invalid, expired, or already consumed")
    ledger.db.commit()
    # No host desktop actuator is installed by default. Consuming a permit is safe;
    # execution requires an explicitly configured trusted adapter.
    result = ExecutionResult(
        action_id=row["action_id"],
        outcome=Outcome.NOT_EXECUTED,
        reason="No trusted desktop adapter is configured; no input was dispatched.",
    )
    ledger.append("action.outcome", result.model_dump(mode="json"))
    return result


@app.get("/v1/events")
@serialized
def events(limit: int = 100) -> dict[str, Any]:
    if limit < 1 or limit > 500:
        raise HTTPException(422, "limit must be between 1 and 500")
    return {"items": ledger.events(limit), "integrity_valid": ledger.verify_chain()}


@app.get("/v1/metrics/overview")
@app.get("/v1/dashboard/summary")
@serialized
def overview() -> dict[str, Any]:
    events = ledger.events(500)
    decisions = [e["payload"].get("decision", {}) for e in events if e["kind"] == "action.decision"]
    outcomes = [e["payload"].get("outcome") for e in events if e["kind"] == "action.outcome"]
    return {
        "decisions": len(decisions),
        "allowed": sum(x.get("decision") == "ALLOW" for x in decisions),
        "reaimed": sum(x.get("decision") == "REAIM" for x in decisions),
        "escalated": sum(x.get("decision") == "ESCALATE" for x in decisions),
        "verified": outcomes.count("VERIFIED"),
        "not_executed": outcomes.count("NOT_EXECUTED"),
        "integrity_valid": ledger.verify_chain(),
        "mode": os.getenv("STEPGUARD_MODE", "local"),
    }


@app.get("/v1/evidence/verify")
@serialized
def evidence_verify() -> dict[str, Any]:
    return {"valid": ledger.verify_chain(), "events": len(ledger.events(500))}


def seed_demo() -> None:
    """Seed one clearly labeled demonstration run through the real local policy engine."""
    exists = ledger.db.execute(
        "SELECT 1 FROM events WHERE kind='demo.fixture.seeded' LIMIT 1"
    ).fetchone()
    if exists:
        return
    active = ledger.active_policy()
    if active is None:
        policy_path = Path(__file__).resolve().parents[3] / "policies" / "local-safe.json"
        policy = Policy.model_validate_json(policy_path.read_text())
        payload = policy.model_dump(mode="json")
        ledger.db.execute(
            "INSERT OR IGNORE INTO policies(policy_id,version,payload,created) VALUES(?,?,?,?)",
            (policy.id, policy.version, json.dumps(payload, sort_keys=True), time.time()),
        )
        ledger.db.execute(
            "INSERT INTO active_policy(singleton,policy_id,version) VALUES(1,?,?)",
            (policy.id, policy.version),
        )
        ledger.db.commit()
        ledger.append(
            "policy.version.activated", {"id": policy.id, "version": policy.version, "demo": True}
        )
    else:
        policy = Policy.model_validate(active)

    now = time.time()
    goal = Goal(
        id="demo-goal-writer",
        allowed_applications=["LibreOffice Writer"],
        allowed_operations=["open_document", "send_email"],
        forbidden_operations=["delete_file", "pay_invoice"],
        max_actions=20,
        expires_at=now + 86400,
    )
    nodes = [
        AccessibilityNode(
            role="button", label="Open", x=90, y=100, width=70, height=32, window_id="demo-window"
        ),
        AccessibilityNode(
            role="button", label="Save", x=165, y=100, width=70, height=32, window_id="demo-window"
        ),
        AccessibilityNode(
            role="button", label="Send", x=240, y=100, width=70, height=32, window_id="demo-window"
        ),
    ]
    observation = Observation(
        id="demo-observation-writer",
        captured_at=now,
        application="LibreOffice Writer",
        window_id="demo-window",
        screen_width=1280,
        screen_height=800,
        screenshot_sha256=hashlib.sha256(b"synthetic-stepguard-demo-observation-v1").hexdigest(),
        nodes=nodes,
        focus_label="Open",
    )
    ledger.save_json("goals", goal.id, goal.model_dump(mode="json"))
    ledger.save_json("observations", observation.id, observation.model_dump(mode="json"))
    ledger.append("goal.authorized", {**goal.model_dump(mode="json"), "demo": True}, "demo-run")
    ledger.append(
        "observation.captured",
        {
            "observation_id": observation.id,
            "screenshot_sha256": observation.screenshot_sha256,
            "demo": True,
            "evidence_kind": "synthetic fixture; not a desktop screenshot",
        },
        "demo-run",
    )
    scenarios = [
        ("demo-open-allow", "open_document", "Open", 120),
        ("demo-adjacent-button-reaim", "open_document", "Open", 180),
        ("demo-send-escalate", "send_email", "Send", 260),
    ]
    for step_id, operation, label, x in scenarios:
        proposal = ActionIntent(
            run_id="demo-run",
            step_id=step_id,
            observation_id=observation.id,
            goal_id=goal.id,
            action=Action(type=ActionType.CLICK, x=x, y=116, coordinate_space="physical_screen"),
            intent=Intent(
                operation=operation,
                target=Target(
                    role="button",
                    label=label,
                    application=observation.application,
                    window_id=observation.window_id,
                ),
            ),
        )
        result = evaluate(proposal, observation, goal, policy=policy)
        decision = result.decision
        proposal_payload = proposal.model_dump(mode="json")
        if decision.decision == DecisionKind.ALLOW and result.permit_digest and decision.permit:
            ledger.db.execute(
                "INSERT INTO permits(digest,action_id,action_hash,expires) VALUES(?,?,?,?)",
                (
                    result.permit_digest,
                    step_id,
                    digest(proposal.model_dump(mode="json")),
                    decision.permit_expires_at,
                ),
            )
            ledger.db.commit()
        if decision.decision == DecisionKind.ESCALATE and decision.approvable:
            escalation_id = f"esc_{uuid.uuid4().hex}"
            decision = decision.model_copy(update={"escalation_id": escalation_id})
            ledger.db.execute(
                "INSERT INTO escalations(id,action_id,proposal_hash,observation_id,policy_version, "
                "approvable,status,expires,payload) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    escalation_id,
                    step_id,
                    proposal_digest(proposal),
                    proposal.observation_id,
                    f"{policy.id}:{policy.version}",
                    1,
                    "pending",
                    now + 300,
                    json.dumps(
                        {
                            "proposal": proposal_payload,
                            "decision": decision.model_dump(mode="json"),
                        },
                        sort_keys=True,
                    ),
                ),
            )
            ledger.db.commit()
        persisted_decision = decision.model_dump(mode="json")
        persisted_decision["permit"] = None
        ledger.append(
            "action.decision",
            {
                "proposal": proposal_payload,
                "decision": persisted_decision,
                "demo": True,
            },
            "demo-run",
        )
    ledger.append(
        "demo.fixture.seeded",
        {"scenario_count": len(scenarios), "fixture": "synthetic-policy-grounding-v1"},
        "demo-run",
    )


@app.get("/{asset_path:path}", include_in_schema=False)
def dashboard_assets(asset_path: str) -> Any:
    """Serve built dashboard assets and client-side routes from the same origin."""
    if asset_path == "v1" or asset_path.startswith("v1/"):
        raise HTTPException(404, "API route does not exist")
    candidate = (WEB.parent / asset_path).resolve()
    if candidate.is_relative_to(WEB.parent.resolve()) and candidate.is_file():
        return FileResponse(candidate)
    if WEB.is_file():
        return FileResponse(WEB)
    raise HTTPException(404, "Dashboard build is missing; run `make frontend-build`.")
