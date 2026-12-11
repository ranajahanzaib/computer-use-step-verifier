"""Deterministic policy and grounding engine; uncertain actions fail closed."""

from __future__ import annotations

import hashlib
import json
import secrets
import time
from dataclasses import dataclass

from ._native import point_in_rect, scale_coordinate
from .models import (
    AccessibilityNode,
    ActionIntent,
    Decision,
    DecisionKind,
    Goal,
    Observation,
    Policy,
    PolicyEffect,
    Risk,
)


@dataclass(frozen=True)
class Evaluation:
    decision: Decision
    permit_digest: str | None


def classify(operation: str) -> Risk:
    op = operation.lower()
    if any(
        word in op for word in ("send", "pay", "delete", "publish", "submit", "file", "transfer")
    ):
        return Risk.R4
    if any(word in op for word in ("save", "overwrite", "move", "rename")):
        return Risk.R3
    if any(word in op for word in ("type", "edit", "format", "draft")):
        return Risk.R2
    if any(word in op for word in ("open", "switch", "navigate")):
        return Risk.R1
    if any(word in op for word in ("read", "inspect", "scroll", "wait")):
        return Risk.R0
    return Risk.UNKNOWN


def digest(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(raw).hexdigest()


def evaluate(
    proposal: ActionIntent,
    observation: Observation,
    goal: Goal,
    actions_used: int = 0,
    policy: Policy | None = None,
    human_approved: bool = False,
    approval_requested: bool = False,
) -> Evaluation:
    now = time.time()
    risk = classify(proposal.intent.operation)
    policy_version = f"{policy.id}:{policy.version}" if policy else None
    matched_rules: list[str] = []

    def answer(
        kind: DecisionKind,
        reason: str,
        *,
        candidates: list[AccessibilityNode] | None = None,
        approvable: bool = False,
    ) -> Evaluation:
        return Evaluation(
            Decision(
                decision=kind,
                reason=reason,
                risk=risk,
                candidates=candidates or [],
                approvable=approvable,
                action_id=proposal.step_id,
                policy_version=policy_version,
                matched_rules=matched_rules,
            ),
            None,
        )

    if proposal.goal_id != goal.id or now >= goal.expires_at:
        return answer(DecisionKind.ESCALATE, "Goal is missing, mismatched, or expired.")
    if actions_used >= goal.max_actions:
        return answer(DecisionKind.ESCALATE, "Authorized goal action limit has been reached.")
    if proposal.observation_id != observation.id:
        return answer(DecisionKind.REAIM, "Proposal references a different observation.")
    if now - observation.captured_at > 3.0 or observation.captured_at > now + 0.25:
        return answer(DecisionKind.REAIM, "Observation is stale or has an invalid capture time.")
    if proposal.intent.operation in goal.forbidden_operations:
        return answer(
            DecisionKind.ESCALATE, "Operation is explicitly forbidden by the authorized goal."
        )
    if goal.allowed_applications and observation.application not in goal.allowed_applications:
        return answer(DecisionKind.ESCALATE, "Active application is outside the authorized goal.")
    if goal.allowed_operations and proposal.intent.operation not in goal.allowed_operations:
        return answer(DecisionKind.ESCALATE, "Operation is outside the authorized goal.")
    if (
        observation.application != proposal.intent.target.application
        or observation.window_id != proposal.intent.target.window_id
    ):
        return answer(
            DecisionKind.REAIM, "Active application or window differs from the intended target."
        )
    exact = [
        n
        for n in observation.nodes
        if n.role.casefold() == proposal.intent.target.role.casefold()
        and n.label.casefold() == proposal.intent.target.label.casefold()
        and n.window_id == proposal.intent.target.window_id
    ]
    if not exact:
        candidates = [
            n
            for n in observation.nodes
            if n.label.casefold() == proposal.intent.target.label.casefold()
        ]
        return answer(
            DecisionKind.REAIM, "Intended accessibility target is absent.", candidates=candidates
        )
    if observation.modal:
        return answer(
            DecisionKind.REAIM,
            f"Unexpected modal is present: {observation.modal}",
            candidates=exact,
        )
    action = proposal.action
    if action.x is not None and action.y is not None:
        node = exact[0]
        try:
            x = action.x
            y = action.y
            if action.coordinate_space == "logical_screen":
                x = scale_coordinate(x, observation.device_scale_factor)
                y = scale_coordinate(y, observation.device_scale_factor)
            in_bounds = (
                x < observation.screen_width
                and y < observation.screen_height
                and point_in_rect(x, y, node.x, node.y, node.width, node.height)
            )
        except ValueError:
            in_bounds = False
        if not in_bounds:
            return answer(
                DecisionKind.REAIM,
                "Coordinates do not land inside the intended target.",
                candidates=exact,
            )
    if approval_requested and not human_approved:
        return answer(
            DecisionKind.ESCALATE,
            "Approval is invalid, expired, already used, or bound to different evidence.",
        )
    if policy:
        for rule in policy.rules:
            condition = rule.when
            if (
                condition.application
                and condition.application.casefold() != observation.application.casefold()
            ):
                continue
            if (
                condition.operation
                and condition.operation.casefold() != proposal.intent.operation.casefold()
            ):
                continue
            if condition.risks and risk not in condition.risks:
                continue
            matched_rules.append(rule.id)
        effects = [rule.effect for rule in policy.rules if rule.id in matched_rules]
        if PolicyEffect.DENY in effects:
            return answer(
                DecisionKind.ESCALATE, "An active hard-deny policy rule prohibits this action."
            )
        if PolicyEffect.REQUIRE_APPROVAL in effects and not human_approved:
            return answer(
                DecisionKind.ESCALATE,
                "An active policy rule requires human approval.",
                approvable=True,
            )
        if not effects and policy.default_effect == PolicyEffect.DENY:
            return answer(
                DecisionKind.ESCALATE, "No active policy rule allows this action; default is deny."
            )
        if (
            not effects
            and policy.default_effect == PolicyEffect.REQUIRE_APPROVAL
            and not human_approved
        ):
            return answer(
                DecisionKind.ESCALATE,
                "No active policy rule matches; default requires approval.",
                approvable=True,
            )
    if risk in {Risk.R4, Risk.UNKNOWN} and not human_approved:
        return answer(
            DecisionKind.ESCALATE,
            "Consequential or unknown action requires human review.",
            approvable=True,
        )
    if risk in goal.require_approval_for and not human_approved:
        return answer(
            DecisionKind.ESCALATE,
            f"Goal policy requires approval for {risk.value} actions.",
            approvable=True,
        )
    permit = secrets.token_urlsafe(32)
    permit_digest = hashlib.sha256(permit.encode()).hexdigest()
    decision = Decision(
        decision=DecisionKind.ALLOW,
        reason="Grounding and local goal policy checks passed.",
        risk=risk,
        permit=permit,
        permit_expires_at=now + 20.0,
        action_id=proposal.step_id,
        policy_version=policy_version,
        matched_rules=matched_rules,
    )
    return Evaluation(decision, permit_digest)
