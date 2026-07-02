# journey-guided-agent

A minimal, dependency-free runtime for **instruction-following, customer-facing
agents**: a typed conversational state machine (*journeys*), a policy layer of
condition-action rules (*guidelines*), a domain glossary, and deterministic
business tools — demonstrated on a loan-approval agent that cannot be talked
into approving anything.

## Why

Customer-facing agents fail in two characteristic ways: they either escalate
to a human too quickly, or they confidently mislead the user. And with real
money on the line, even the worst 0.001% of conversations matters. Prompting
alone can't fix this — you cannot vibe-prompt an agent into reliable behavior.
What works is **engineering the behavior**: encode the multi-step flow as an
explicit journey, encode business policy as guidelines evaluated every turn,
and keep the actual decisions (eligibility, document checks) inside
deterministic tools the conversation layer can never override.

This repo implements that architecture from scratch in pure Python — no LLM,
no API keys — so the control mechanics are fully inspectable and testable.
The same primitives (journeys, guidelines, glossary, tools) appear in
production frameworks such as [Parlant](https://github.com/emcie-co/parlant),
where an LLM handles the language layer while the structure enforces
behavior; here a regex slot-extractor stands in for the LLM so every run is
reproducible.

### The loan-approval journey

1. Determine the type of loan the user wants
2. Collect loan-amount and income details
3. Call the eligibility tool
4. End if not eligible, else ask for documents
5. Call the document-processing tool
6. End if documents invalid, else the loan is approved

### Guidelines (policy layer, checked every turn)

| Condition | Action |
|---|---|
| user pressures to skip checks / approve now | polite refusal, restate policy |
| user asks what a domain term means | answer from the glossary |
| user asks for a human | offer escalation with full decision log |
| requested amount exceeds the product cap | proactive cap warning |

Every turn also appends to a **decision log** (slots captured, guidelines
fired, transitions taken, tool results), so you can inspect exactly why the
agent said what it said.

## Code map

```
journey-guided-agent/
├── journey_agent/
│   ├── __init__.py     # public API
│   ├── journey.py      # generic engine: State / Transition / Journey
│   ├── guidelines.py   # Guideline + GuidelineEngine (condition-action rules)
│   ├── agent.py        # turn loop: extract -> guidelines -> journey -> log
│   ├── tools.py        # check_eligibility, process_documents (business logic)
│   ├── glossary.py     # domain terms the agent explains on demand
│   └── loan.py         # concrete loan agent: extractor, states, guidelines
├── demo.py             # 3 scripted scenarios + interactive mode
├── requirements.txt    # stdlib only
└── .gitignore
```

## Journey diagram

```mermaid
stateDiagram-v2
    [*] --> ask_loan_type
    ask_loan_type --> collect_details: loan type captured
    collect_details --> eligibility_check: amount + income captured
    eligibility_check --> ask_documents: eligible
    eligibility_check --> end_ineligible: not eligible
    ask_documents --> process_docs: documents provided
    process_docs --> end_approved: docs valid
    process_docs --> end_invalid_docs: docs invalid
    end_approved --> [*]
    end_ineligible --> [*]
    end_invalid_docs --> [*]
```

## Run it

```bash
python demo.py                # three scripted scenarios with decision logs
python demo.py --quiet       # transcripts only
python demo.py --interactive # chat with the agent yourself
```

Scenario 3 is the point of the exercise: the user demands instant approval,
name-drops the CEO, and requests $600,000 on a $50,000 income. The pressure
guideline fires every time, the journey keeps requiring the same steps, and
the final rejection comes from `check_eligibility` — a function the
conversation cannot influence.

## Extending

`Journey`, `State`, `Guideline` and `Agent` are domain-agnostic. To build a
different flow (returns processing, KYC onboarding, support triage), write a
new module like `loan.py`: a slot extractor, a set of states with `ready`
predicates and tool calls, transitions, and your policy guidelines.
