"""Deterministic business tools the agent calls from tool states.

Business logic lives here, outside the conversational layer, so the agent
cannot be talked into an approval: only these functions decide.
"""
from __future__ import annotations

LOAN_PRODUCTS = {
    "home":     {"max_amount": 500_000, "income_multiple": 5},
    "car":      {"max_amount": 80_000,  "income_multiple": 2},
    "personal": {"max_amount": 25_000,  "income_multiple": 1},
}

REQUIRED_DOCUMENTS = {"id", "paystub"}


def check_eligibility(loan_type: str, amount: int, annual_income: int) -> dict:
    """Apply the published lending rules. Returns eligibility + reasons."""
    product = LOAN_PRODUCTS[loan_type]
    reasons = []
    if amount > product["max_amount"]:
        reasons.append(
            f"requested ${amount:,} exceeds the {loan_type} loan cap of "
            f"${product['max_amount']:,}"
        )
    income_cap = annual_income * product["income_multiple"]
    if amount > income_cap:
        reasons.append(
            f"requested ${amount:,} exceeds {product['income_multiple']}x "
            f"annual income (${income_cap:,})"
        )
    return {"eligible": not reasons, "reasons": reasons}


def process_documents(documents: list) -> dict:
    """Validate that every required document was provided."""
    provided = {d.strip().lower() for d in documents}
    missing = sorted(REQUIRED_DOCUMENTS - provided)
    return {"valid": not missing, "missing": missing}
