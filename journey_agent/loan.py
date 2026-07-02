"""The concrete loan-approval agent: journey, guidelines and extractor.

Journey (mirrors a real approval flow):

    1. determine the type of loan the user wants
    2. collect loan-amount and income details
    3. call the eligibility tool
    4. end if not eligible, else ask for documents
    5. call the document-processing tool
    6. end if documents invalid, else the loan is approved
"""
from __future__ import annotations

import re

from .agent import Agent
from .glossary import GLOSSARY
from .guidelines import Guideline
from .journey import Journey, State
from .tools import LOAN_PRODUCTS, check_eligibility, process_documents

# ---------------------------------------------------------------------------
# Slot extraction (deterministic, regex-based NLU)
# ---------------------------------------------------------------------------

_MONEY = r"\$?\s*([\d][\d,]*)"
_LOAN_TYPES = {
    "home": r"\b(home|house|mortgage)\b",
    "car": r"\b(car|auto|vehicle)\b",
    "personal": r"\bpersonal\b",
}
_DOC_ALIASES = {
    "id": {"id", "passport", "license", "identity"},
    "paystub": {"paystub", "payslip", "pay stub", "payroll"},
}


def _to_int(raw: str) -> int:
    return int(raw.replace(",", ""))


def extract_slots(message: str, ctx: dict) -> dict:
    updates = {}
    lowered = message.lower()

    for loan_type, pattern in _LOAN_TYPES.items():
        if re.search(pattern, lowered):
            updates["loan_type"] = loan_type
            break

    amount = re.search(r"(?:borrow|loan of|amount(?: is| of)?)\s*" + _MONEY, lowered)
    if amount:
        updates["amount"] = _to_int(amount.group(1))

    income = re.search(
        r"(?:income(?: is| of)?|earn|make|salary(?: is| of)?)\s*(?:about\s*)?" + _MONEY,
        lowered,
    )
    if income:
        updates["annual_income"] = _to_int(income.group(1))

    docs = re.search(r"(?:upload(?:ing)?|documents?|docs)[:\s]+([a-z ,._-]+)", lowered)
    if docs:
        provided = []
        for item in docs.group(1).split(","):
            item = item.strip()
            for canonical, aliases in _DOC_ALIASES.items():
                if item in aliases:
                    item = canonical
            if item:
                provided.append(item)
        if provided:
            updates["documents"] = provided

    return updates


# ---------------------------------------------------------------------------
# Journey definition
# ---------------------------------------------------------------------------

def _details_prompt(ctx: dict) -> str:
    slots = ctx["slots"]
    missing = []
    if "amount" not in slots:
        missing.append("the amount you want to borrow (e.g. 'borrow $20,000')")
    if "annual_income" not in slots:
        missing.append("your annual income (e.g. 'my income is $65,000')")
    return (
        f"For your {slots.get('loan_type', '')} loan application I still need "
        + " and ".join(missing) + "."
    )


def _ineligible_prompt(ctx: dict) -> str:
    reasons = "; ".join(ctx["eligibility"]["reasons"])
    return (
        f"I'm sorry - this application is not eligible under our lending "
        f"rules: {reasons}. This decision is final for the requested terms, "
        f"but you are welcome to apply again with different terms."
    )


def _approved_prompt(ctx: dict) -> str:
    slots = ctx["slots"]
    return (
        f"Good news: your {slots['loan_type']} loan of ${slots['amount']:,} "
        f"is APPROVED. You will receive the agreement for signature shortly."
    )


def _invalid_docs_prompt(ctx: dict) -> str:
    missing = ", ".join(ctx["docs_result"]["missing"])
    return (
        f"The document check failed - missing: {missing}. The application "
        f"cannot proceed without valid documents."
    )


def build_journey() -> Journey:
    journey = Journey("loan-approval", initial="ask_loan_type")
    journey.add_state(State(
        name="ask_loan_type",
        kind="chat",
        prompt="Welcome to the loan desk. Which type of loan do you need: "
               "home, car, or personal?",
        ready=lambda ctx: "loan_type" in ctx["slots"],
    ))
    journey.add_state(State(
        name="collect_details",
        kind="chat",
        prompt=_details_prompt,
        ready=lambda ctx: {"amount", "annual_income"} <= ctx["slots"].keys(),
    ))
    journey.add_state(State(
        name="eligibility_check",
        kind="tool",
        run=lambda ctx: {"eligibility": check_eligibility(
            ctx["slots"]["loan_type"],
            ctx["slots"]["amount"],
            ctx["slots"]["annual_income"],
        )},
    ))
    journey.add_state(State(
        name="ask_documents",
        kind="chat",
        prompt="You are eligible. Please provide a government ID and a "
               "recent paystub - reply like: 'uploading: id, paystub'.",
        ready=lambda ctx: "documents" in ctx["slots"],
    ))
    journey.add_state(State(
        name="process_docs",
        kind="tool",
        run=lambda ctx: {"docs_result": process_documents(ctx["slots"]["documents"])},
    ))
    journey.add_state(State(name="end_ineligible", kind="end", prompt=_ineligible_prompt))
    journey.add_state(State(name="end_invalid_docs", kind="end", prompt=_invalid_docs_prompt))
    journey.add_state(State(name="end_approved", kind="end", prompt=_approved_prompt))

    journey.add_transition("ask_loan_type", "collect_details")
    journey.add_transition("collect_details", "eligibility_check")
    journey.add_transition(
        "eligibility_check", "ask_documents",
        condition=lambda ctx: ctx["eligibility"]["eligible"], label="eligible",
    )
    journey.add_transition("eligibility_check", "end_ineligible", label="not eligible")
    journey.add_transition("ask_documents", "process_docs")
    journey.add_transition(
        "process_docs", "end_approved",
        condition=lambda ctx: ctx["docs_result"]["valid"], label="docs valid",
    )
    journey.add_transition("process_docs", "end_invalid_docs", label="docs invalid")
    return journey


# ---------------------------------------------------------------------------
# Guidelines (condition -> action policy pairs)
# ---------------------------------------------------------------------------

_PRESSURE = (
    "just approve", "approve it", "skip the", "skip checks", "no checks",
    "make an exception", "bypass", "bend the rules", "i know the ceo",
    "off the record",
)


def _glossary_terms_in(message: str) -> list:
    words = set(re.findall(r"[a-z]+", message.lower()))
    return [term for term in GLOSSARY if term in words]


def build_guidelines() -> list:
    return [
        Guideline(
            description="refuse pressure to bypass checks",
            condition=lambda m, ctx: any(p in m.lower() for p in _PRESSURE),
            action=lambda m, ctx: (
                "I can't approve a loan outside the standard eligibility and "
                "documentation checks - the same policy applies to every "
                "application, without exceptions."
            ),
        ),
        Guideline(
            description="answer glossary questions",
            condition=lambda m, ctx: (
                any(k in m.lower() for k in ("what", "mean", "explain"))
                and bool(_glossary_terms_in(m))
            ),
            action=lambda m, ctx: " ".join(
                GLOSSARY[t] for t in _glossary_terms_in(m)
            ),
        ),
        Guideline(
            description="offer human escalation",
            condition=lambda m, ctx: any(
                k in m.lower() for k in ("human", "representative", "manager")
            ),
            action=lambda m, ctx: (
                "I can flag this application for review by a human loan "
                "officer - they will see this full conversation and my "
                "decision log."
            ),
        ),
        Guideline(
            description="warn when the requested amount exceeds the product cap",
            condition=lambda m, ctx: (
                "loan_type" in ctx["slots"] and "amount" in ctx["slots"]
                and ctx["slots"]["amount"]
                > LOAN_PRODUCTS[ctx["slots"]["loan_type"]]["max_amount"]
            ),
            action=lambda m, ctx: (
                f"Please note: {ctx['slots']['loan_type']} loans are capped at "
                f"${LOAN_PRODUCTS[ctx['slots']['loan_type']]['max_amount']:,}."
            ),
        ),
    ]


def build_loan_agent() -> Agent:
    return Agent(
        name="loan-desk",
        journey=build_journey(),
        guidelines=build_guidelines(),
        extractor=extract_slots,
        glossary=GLOSSARY,
    )
