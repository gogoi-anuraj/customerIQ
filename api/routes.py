"""The API endpoints."""

import threading
import time
from collections import deque
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from api import database
from api.prediction import load_model, predict_one
from api.schemas import AssistantQuestion, CustomerFeatures, PlanRequest, RiskLevel, Segment
from assistant.assistant import ask
from assistant.followup import Turn
from assistant.llm import LLMQuotaReached, LLMUnavailable
from retention.planner import Assumptions, capped_spend, make_plan

router = APIRouter()

# Protects your Gemini limit if many questions arrive at once.
QUESTIONS_PER_MINUTE = 10
recent_questions: deque[float] = deque()
question_lock = threading.Lock()


@router.get("/health", tags=["Health"])
def health():
    """Check that the database and the model are ready."""
    scored = database.run_query("SELECT COUNT(*) AS n FROM v_scored_customers")["n"].iloc[0]
    return {"status": "ok", "model": load_model()["name"],
            "scored_customers": int(scored), "as_of": database.AS_OF}


@router.get("/customers", tags=["Customers"])
def list_customers(
    search: Annotated[str | None, Query(pattern=r"^\d{1,5}$", description="Start of a customer ID")] = None,
    risk_level: RiskLevel | None = None,
    segment: Segment | None = None,
    limit: Annotated[int, Query(ge=1, le=3000)] = 100,
):
    """Scored customers, highest risk first."""
    return database.to_records(database.get_customers(search, risk_level, segment, limit))


@router.get("/customers/{customer_id}", tags=["Customers"])
def customer_details(customer_id: int):
    """One customer's profile and orders."""
    customer = database.get_customer(customer_id)
    if customer is None:
        raise HTTPException(404, f"Customer {customer_id} was not found")
    customer["orders"] = database.to_records(database.get_orders(customer_id))
    return customer


@router.get("/customers/{customer_id}/prediction", tags=["Predictions"])
def customer_prediction(customer_id: int):
    """One customer's churn probability, risk level and SHAP values."""
    prediction = database.get_prediction(customer_id)
    if prediction is None:
        raise HTTPException(
            404, f"No prediction for customer {customer_id}. "
                 f"They did not order in the 180 days before {database.AS_OF}."
        )
    prediction["explanation"] = database.to_records(
        database.get_explanation(prediction.pop("prediction_id"))
    )
    return prediction


@router.post("/predict", tags=["Predictions"])
def predict(customer: CustomerFeatures):
    """Predict churn for any feature values, such as a what-if question."""
    return predict_one(customer)


@router.get("/analytics/overview", tags=["Analytics"])
def overview():
    """Active customers compared with a year earlier, and customers at high risk."""
    segments = database.get_segments()
    return {
        "as_of": database.AS_OF,
        "active_customers": database.get_active_customers(),
        "high_risk_customers": int(segments["high_risk_customers"].sum()),
    }


@router.get("/analytics/sales", tags=["Analytics"])
def sales():
    """Net sales for each month."""
    return database.to_records(database.get_monthly_sales())


@router.get("/analytics/churn", tags=["Analytics"])
def churn():
    """Churn rate for each cutoff date whose outcome was known."""
    return database.to_records(database.get_monthly_churn())


@router.get("/analytics/segments", tags=["Analytics"])
def segments():
    """Size, spend and risk of each customer segment."""
    return database.to_records(database.get_segments())


@router.post("/retention/plan", tags=["Retention"])
def retention_plan(request: PlanRequest):
    """Choose which customers to contact, and check the choice against what happened."""
    customers = database.get_planning_data()
    assumptions = Assumptions(request.contact_cost, request.success_rate, request.gross_margin)

    # Rank everyone first, so the spending cap does not depend on the segment chosen.
    plan = make_plan(customers, len(customers), assumptions)
    customers["at_risk_spend"] = capped_spend(customers["net_spend_180d"]) * customers["is_churn"]
    if request.segment:
        plan = plan[plan["segment_name"] == request.segment]
        customers = customers[customers["segment_name"] == request.segment]
    plan = plan.head(request.max_contacts)

    highest_spend = customers.nlargest(len(plan), "net_spend_180d")
    columns = ["customer_id", "country", "segment_name", "risk_level", "churn_probability",
               "net_spend_180d", "expected_value"]
    return {
        "contacts": len(plan),
        "total_cost": len(plan) * request.contact_cost,
        "expected_value": float(plan["expected_value"].sum()),
        "customers": database.to_records(plan[columns].round(4)),
        "backtest": {
            "churners_in_plan": int(plan["is_churn"].sum()),
            "at_risk_spend": {
                "plan": float(customers.loc[plan.index, "at_risk_spend"].sum()),
                "highest_spend": float(highest_spend["at_risk_spend"].sum()),
                "random": float(customers["at_risk_spend"].mean() * len(plan)),
            },
        },
    }


def check_question_limit() -> None:
    with question_lock:
        now = time.monotonic()
        while recent_questions and now - recent_questions[0] > 60:
            recent_questions.popleft()
        if len(recent_questions) >= QUESTIONS_PER_MINUTE:
            raise HTTPException(429, "Too many questions. Please wait a minute and try again.")
        recent_questions.append(now)


@router.post("/assistant/ask", tags=["Assistant"])
def ask_assistant(request: AssistantQuestion):
    """Answer a business question, with the query and documents it used.

    The API does not store conversations. The caller sends the earlier turns each time.
    """
    check_question_limit()
    question = request.question.strip()
    history = [Turn(turn.question, turn.answer) for turn in request.history]
    try:
        result = ask(question, history)
    except LLMQuotaReached as error:
        raise HTTPException(429, str(error))
    except LLMUnavailable as error:
        raise HTTPException(503, str(error))
    except SystemExit as error:  # a missing value in .env must not stop the whole API
        raise HTTPException(503, str(error))
    return {
        "answer": result.answer,
        "understood_as": result.question if result.question != question else None,
        "route": result.route,
        "status": result.status,
        "sql": result.sql,
        "rows": database.to_records(result.rows),
        "sources": [{"document": s.document, "heading": s.heading, "text": s.text}
                    for s in result.sources],
    }
