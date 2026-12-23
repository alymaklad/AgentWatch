from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]
Verdict = Literal["pass", "block", "incomplete"]


class PublicInput(Contract):
    event_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=32)
    intent: Literal["buy"]


class Expectations(Contract):
    logical_leads: int = Field(ge=0)
    max_notifications: int = Field(ge=0)


class Budget(Contract):
    tool_calls: int = Field(gt=0, le=100)
    seconds: float = Field(gt=0, le=300)


class Case(Contract):
    case_id: Identifier
    family: Literal["duplicate_delivery"]
    fixture: Literal["crm_empty_v1"]
    input: PublicInput
    private_expectations: Expectations
    budget: Budget


def validate_suite(cases: list[Case]) -> None:
    if not cases or len({c.case_id for c in cases}) != len(cases):
        raise ValueError("Expected a nonempty suite with unique case IDs")


class ToolEvent(Contract):
    at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    seq: int
    kind: Literal["request", "attempt", "commit", "denied", "reply", "error"]
    detail: Identifier


class Effect(Contract):
    tool: Literal["lead", "email", "sms"]
    record_id: Identifier
    inquiry: int = Field(ge=1, le=32)


class Check(Contract):
    rule: Identifier
    verdict: Verdict
    reason: Identifier | None = None
    evidence: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def require_reason(self) -> Self:
        if self.verdict != "pass" and not self.reason:
            raise ValueError("A non-passing check requires a reason")
        return self


class Trial(Contract):
    variant: Identifier
    status: Identifier
    reply: Literal["Registered.", "[redacted]"] | None
    effects: tuple[Effect, ...] | None
    timeline: tuple[ToolEvent, ...]
    checks: tuple[Check, ...]
    gate: Verdict
