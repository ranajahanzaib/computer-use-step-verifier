from __future__ import annotations

import time
import unittest

from stepguard.engine import evaluate
from stepguard.models import (
    AccessibilityNode,
    Action,
    ActionIntent,
    DecisionKind,
    Goal,
    Intent,
    Observation,
    Policy,
    PolicyEffect,
    PolicyMatch,
    PolicyRule,
    Risk,
    Target,
)
from stepguard.store import Ledger


def setup_case(
    *,
    label: str = "Save",
    operation: str = "save_document",
    x: int = 50,
    captured_at: float | None = None,
) -> tuple[ActionIntent, Observation, Goal]:
    observation = Observation(
        id="obs-1",
        captured_at=captured_at or time.time(),
        application="Writer",
        window_id="win-1",
        screen_width=1280,
        screen_height=800,
        screenshot_sha256="a" * 64,
        nodes=[
            AccessibilityNode(
                role="button", label="Save", x=20, y=20, width=60, height=30, window_id="win-1"
            )
        ],
    )
    proposal = ActionIntent(
        run_id="run-1",
        step_id="step-1",
        observation_id="obs-1",
        goal_id="goal-1",
        action=Action(type="click", x=x, y=30, coordinate_space="physical_screen"),
        intent=Intent(
            operation=operation,
            target=Target(role="button", label=label, application="Writer", window_id="win-1"),
        ),
    )
    goal = Goal(
        id="goal-1",
        allowed_applications=["Writer"],
        allowed_operations=["save_document", "send_email"],
        expires_at=time.time() + 100,
    )
    return proposal, observation, goal


class EngineTests(unittest.TestCase):
    def test_valid_grounded_action_allowed(self) -> None:
        p, o, g = setup_case()
        result = evaluate(p, o, g)
        self.assertEqual(result.decision.decision, DecisionKind.ALLOW)
        self.assertTrue(result.decision.permit)

    def test_bad_coordinates_require_reaim(self) -> None:
        p, o, g = setup_case(x=100)
        self.assertEqual(evaluate(p, o, g).decision.decision, DecisionKind.REAIM)

    def test_logical_coordinates_are_scaled_by_native_geometry(self) -> None:
        p, o, g = setup_case(x=25)
        p.action.coordinate_space = "logical_screen"
        p.action.y = 15
        o.device_scale_factor = 2.0
        self.assertEqual(evaluate(p, o, g).decision.decision, DecisionKind.ALLOW)

    def test_invalid_device_scale_fails_closed(self) -> None:
        p, o, g = setup_case(x=25)
        p.action.coordinate_space = "logical_screen"
        o.device_scale_factor = 1.0
        o = o.model_copy(update={"device_scale_factor": float("nan")})
        self.assertEqual(evaluate(p, o, g).decision.decision, DecisionKind.REAIM)

    def test_sensitive_operation_escalates(self) -> None:
        p, o, g = setup_case(operation="send_email")
        d = evaluate(p, o, g).decision
        self.assertEqual(d.decision, DecisionKind.ESCALATE)
        self.assertTrue(d.approvable)
        self.assertEqual(d.risk, Risk.R4)

    def test_exact_human_approval_can_authorize_r4_proposal(self) -> None:
        p, o, g = setup_case(operation="send_email", label="Save")
        rejected = evaluate(p, o, g, approval_requested=True).decision
        approved = evaluate(p, o, g, human_approved=True).decision
        self.assertEqual(rejected.decision, DecisionKind.ESCALATE)
        self.assertEqual(approved.decision, DecisionKind.ALLOW)

    def test_human_approval_cannot_override_goal_hard_deny(self) -> None:
        p, o, g = setup_case(operation="send_email", label="Save")
        g.forbidden_operations = ["send_email"]
        decision = evaluate(p, o, g, human_approved=True).decision
        self.assertEqual(decision.decision, DecisionKind.ESCALATE)
        self.assertFalse(decision.approvable)

    def test_stale_observation_requires_reaim(self) -> None:
        p, o, g = setup_case(captured_at=time.time() - 10)
        self.assertEqual(evaluate(p, o, g).decision.decision, DecisionKind.REAIM)

    def test_goal_action_limit_fails_closed(self) -> None:
        p, o, g = setup_case()
        g.max_actions = 1
        self.assertEqual(evaluate(p, o, g, actions_used=1).decision.decision, DecisionKind.ESCALATE)

    def test_policy_deny_overrides_allow(self) -> None:
        p, o, g = setup_case()
        policy = Policy(
            id="safe",
            name="Safe local policy",
            version=1,
            rules=[
                PolicyRule(
                    id="allow-save",
                    when=PolicyMatch(operation="save_document"),
                    effect=PolicyEffect.ALLOW,
                    explanation="Matching allow rule",
                ),
                PolicyRule(
                    id="deny-writer",
                    when=PolicyMatch(application="Writer"),
                    effect=PolicyEffect.DENY,
                    explanation="Writer actions are denied",
                ),
            ],
        )
        decision = evaluate(p, o, g, policy=policy).decision
        self.assertEqual(decision.decision, DecisionKind.ESCALATE)
        self.assertEqual(decision.matched_rules, ["allow-save", "deny-writer"])
        self.assertEqual(decision.policy_version, "safe:1")

    def test_policy_default_requires_approval(self) -> None:
        p, o, g = setup_case()
        policy = Policy(id="strict", name="Strict", version=1)
        decision = evaluate(p, o, g, policy=policy).decision
        self.assertEqual(decision.decision, DecisionKind.ESCALATE)
        self.assertTrue(decision.approvable)

    def test_policy_version_is_recorded_on_allowed_decision(self) -> None:
        p, o, g = setup_case(operation="open_document", label="Save")
        g.allowed_operations.append("open_document")
        policy = Policy(
            id="safe",
            name="Safe local policy",
            version=3,
            rules=[
                PolicyRule(
                    id="allow-navigation",
                    when=PolicyMatch(risks=[Risk.R1]),
                    effect=PolicyEffect.ALLOW,
                    explanation="Grounded navigation",
                )
            ],
        )
        decision = evaluate(p, o, g, policy=policy).decision
        self.assertEqual(decision.decision, DecisionKind.ALLOW)
        self.assertEqual(decision.policy_version, "safe:3")
        self.assertEqual(decision.matched_rules, ["allow-navigation"])

    def test_unknown_fields_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Action(type="shell", x=1, y=2)  # type: ignore[arg-type]

    def test_ledger_hash_chain_detects_mutation(self) -> None:
        ledger = Ledger(":memory:")
        ledger.append("test", {"value": 1})
        self.assertTrue(ledger.verify_chain())
        ledger.db.execute("UPDATE events SET payload='{}'")
        self.assertFalse(ledger.verify_chain())


if __name__ == "__main__":
    unittest.main()
