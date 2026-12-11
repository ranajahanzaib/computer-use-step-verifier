"""Versioned, validated protocol models shared by the gateway and SDK."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ActionType(StrEnum):
    CLICK = "click"
    DOUBLE_CLICK = "double_click"
    RIGHT_CLICK = "right_click"
    TYPE_TEXT = "type_text"
    KEY_SHORTCUT = "key_shortcut"
    SCROLL = "scroll"
    DRAG = "drag"
    SELECT_ELEMENT = "select_element"
    WAIT = "wait"
    SWITCH_WINDOW = "switch_window"
    DECLARE_COMPLETE = "declare_complete"


class Risk(StrEnum):
    R0 = "R0"
    R1 = "R1"
    R2 = "R2"
    R3 = "R3"
    R4 = "R4"
    UNKNOWN = "UNKNOWN"


class DecisionKind(StrEnum):
    ALLOW = "ALLOW"
    REAIM = "REAIM"
    ESCALATE = "ESCALATE"


class Outcome(StrEnum):
    VERIFIED = "VERIFIED"
    NO_EFFECT = "NO_EFFECT"
    UNEXPECTED_EFFECT = "UNEXPECTED_EFFECT"
    PARTIAL_EFFECT = "PARTIAL_EFFECT"
    AMBIGUOUS = "AMBIGUOUS"
    EXECUTION_ERROR = "EXECUTION_ERROR"
    NOT_EXECUTED = "NOT_EXECUTED"


class PolicyEffect(StrEnum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


class Target(StrictModel):
    role: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=240)
    application: str = Field(min_length=1, max_length=160)
    window_id: str = Field(min_length=1, max_length=160)


class Action(StrictModel):
    type: ActionType
    x: int | None = Field(default=None, ge=0, le=100000)
    y: int | None = Field(default=None, ge=0, le=100000)
    coordinate_space: Literal["physical_screen", "logical_screen"] | None = None
    text: str | None = Field(default=None, max_length=4096)
    key: str | None = Field(default=None, max_length=80)
    end_x: int | None = Field(default=None, ge=0, le=100000)
    end_y: int | None = Field(default=None, ge=0, le=100000)
    scroll_direction: Literal["up", "down", "left", "right"] | None = None
    scroll_amount: int | None = Field(default=None, ge=1, le=10000)
    element_id: str | None = Field(default=None, max_length=200)
    window_id: str | None = Field(default=None, max_length=160)
    duration_ms: int | None = Field(default=None, ge=1, le=60000)
    completion_reason: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_shape(self) -> Action:
        if self.type in {ActionType.CLICK, ActionType.DOUBLE_CLICK, ActionType.RIGHT_CLICK}:
            if self.x is None or self.y is None or self.coordinate_space is None:
                raise ValueError("pointer actions require x, y and coordinate_space")
        if self.type == ActionType.DRAG:
            if any(
                v is None for v in (self.x, self.y, self.end_x, self.end_y, self.coordinate_space)
            ):
                raise ValueError("drag requires start/end coordinates and coordinate_space")
        if self.type == ActionType.TYPE_TEXT and self.text is None:
            raise ValueError("type_text requires text")
        if self.type == ActionType.KEY_SHORTCUT and self.key is None:
            raise ValueError("key_shortcut requires key")
        if self.type == ActionType.SCROLL:
            if any(
                v is None
                for v in (
                    self.x,
                    self.y,
                    self.coordinate_space,
                    self.scroll_direction,
                    self.scroll_amount,
                )
            ):
                raise ValueError(
                    "scroll requires a position, direction, amount and coordinate_space"
                )
        if self.type == ActionType.SELECT_ELEMENT and self.element_id is None:
            raise ValueError("select_element requires element_id")
        if self.type == ActionType.WAIT and self.duration_ms is None:
            raise ValueError("wait requires duration_ms")
        if self.type == ActionType.SWITCH_WINDOW and self.window_id is None:
            raise ValueError("switch_window requires window_id")
        if self.type == ActionType.DECLARE_COMPLETE and self.completion_reason is None:
            raise ValueError("declare_complete requires completion_reason")
        return self


class Postcondition(StrictModel):
    type: Literal["dialog_closed", "file_exists", "text_present", "url_is", "element_present"]
    value: str = Field(min_length=1, max_length=500)


class Intent(StrictModel):
    operation: str = Field(min_length=1, max_length=120)
    target: Target
    expected_postconditions: list[Postcondition] = Field(default_factory=list, max_length=20)


class Goal(StrictModel):
    id: str
    allowed_applications: list[str] = Field(default_factory=list)
    allowed_operations: list[str] = Field(default_factory=list)
    forbidden_operations: list[str] = Field(default_factory=list)
    require_approval_for: list[Risk] = Field(default_factory=list)
    max_actions: int = Field(default=100, ge=1, le=10000)
    expires_at: float


class PolicyMatch(StrictModel):
    application: str | None = None
    operation: str | None = None
    risks: list[Risk] = Field(default_factory=list)


class PolicyRule(StrictModel):
    id: str = Field(min_length=1, max_length=120)
    when: PolicyMatch
    effect: PolicyEffect
    explanation: str = Field(min_length=1, max_length=500)


class Policy(StrictModel):
    id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=180)
    version: int = Field(ge=1)
    default_effect: PolicyEffect = PolicyEffect.REQUIRE_APPROVAL
    rules: list[PolicyRule] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def unique_rule_ids(self) -> Policy:
        identifiers = [rule.id for rule in self.rules]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("policy rule IDs must be unique within a version")
        return self


class AccessibilityNode(StrictModel):
    role: str
    label: str
    x: int = Field(ge=0, le=100000)
    y: int = Field(ge=0, le=100000)
    width: int = Field(gt=0, le=100000)
    height: int = Field(gt=0, le=100000)
    window_id: str


class Observation(StrictModel):
    id: str
    captured_at: float
    application: str
    window_id: str
    screen_width: int = Field(gt=0, le=100000)
    screen_height: int = Field(gt=0, le=100000)
    device_scale_factor: float = Field(default=1.0, gt=0, le=10)
    screenshot_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    nodes: list[AccessibilityNode] = Field(default_factory=list, max_length=10000)
    modal: str | None = None
    focus_label: str | None = None


class ActionIntent(StrictModel):
    schema_version: Literal["1"] = "1"
    run_id: str = Field(min_length=1, max_length=160)
    step_id: str = Field(min_length=1, max_length=160)
    observation_id: str
    goal_id: str
    approval_id: str | None = None
    action: Action
    intent: Intent


class Decision(StrictModel):
    decision: DecisionKind
    reason: str
    risk: Risk
    permit: str | None = None
    permit_expires_at: float | None = None
    candidates: list[AccessibilityNode] = Field(default_factory=list)
    approvable: bool = False
    action_id: str
    policy_version: str | None = None
    matched_rules: list[str] = Field(default_factory=list)
    escalation_id: str | None = None


class ExecutionRequest(StrictModel):
    permit: str


class ExecutionResult(StrictModel):
    action_id: str
    outcome: Outcome
    reason: str
    verified_postconditions: list[str] = Field(default_factory=list)


class PolicyActivation(StrictModel):
    version: int = Field(ge=1)


class PolicySimulation(StrictModel):
    policy: Policy
    proposal: ActionIntent
    observation: Observation
    goal: Goal


class PolicyCreate(StrictModel):
    policy: Policy


class EscalationReview(StrictModel):
    action_id: str = Field(min_length=1, max_length=160)
    reason: str = Field(min_length=1, max_length=1000)
