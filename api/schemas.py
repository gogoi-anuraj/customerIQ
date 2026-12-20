"""The data the API accepts. FastAPI rejects anything that breaks these rules."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

RiskLevel = Literal["low", "medium", "high"]
Segment = Literal[
    "Loyal, high value", "Good but cooling", "Recent, small", "Fading, low value"
]


class CustomerFeatures(BaseModel):
    """A customer's recent behaviour, used to make a new prediction."""

    recency_days: int = Field(ge=0, lt=180, description="Days since the last order")
    tenure_days: int = Field(ge=0, le=365, description="Days since the first order, up to 365")
    purchase_days_180d: int = Field(ge=1, le=180)
    purchase_days_90d: int = Field(ge=0, le=90)
    avg_gap_days: float | None = Field(
        default=None, gt=0, description="Usual days between orders. Leave out for one-time buyers"
    )
    net_spend_180d: float
    avg_order_value_180d: float = Field(ge=0)
    avg_products_180d: float = Field(ge=0)
    cancellations_180d: int = Field(default=0, ge=0)
    is_uk: bool = True

    @model_validator(mode="after")
    def check_values_agree(self):
        if self.purchase_days_90d > self.purchase_days_180d:
            raise ValueError("purchase_days_90d cannot be more than purchase_days_180d")
        if self.recency_days > self.tenure_days:
            raise ValueError("recency_days cannot be more than tenure_days")
        return self

    model_config = {
        "json_schema_extra": {
            "examples": [{
                "recency_days": 40, "tenure_days": 300, "purchase_days_180d": 3,
                "purchase_days_90d": 1, "avg_gap_days": 45, "net_spend_180d": 900,
                "avg_order_value_180d": 300, "avg_products_180d": 15,
                "cancellations_180d": 0, "is_uk": True,
            }]
        }
    }


class EarlierTurn(BaseModel):
    """An earlier question in the same conversation, with its answer."""

    question: str = Field(min_length=1, max_length=600)
    answer: str = Field(max_length=4000)


class AssistantQuestion(BaseModel):
    """A question in plain English. Send the last few turns to allow follow-ups."""

    question: str = Field(min_length=3, max_length=300)
    history: list[EarlierTurn] = Field(default=[], max_length=3)


class PlanRequest(BaseModel):
    """Settings for the retention planner."""

    max_contacts: int = Field(default=200, ge=1, le=3000)
    contact_cost: float = Field(default=5, ge=0, le=1000)
    success_rate: float = Field(default=0.10, ge=0, le=1)
    gross_margin: float = Field(default=0.40, ge=0, le=1)
    segment: Segment | None = None
