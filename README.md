# A journey-guided conversation agent

Follow a scripted loan application through a Python state machine. Each
turn combines the current stage of the conversation, policy rules, a
glossary and deterministic tools. The rules and sample decisions are
illustrative.

## How decisions are made

The journey decides which information to collect next. Guidelines respond
to requests such as skipping a check, while the eligibility and document
tools determine whether the application can advance. The conversation
uses regular expressions to extract inputs, so the examples run locally
without a language model or API key.

The project illustrates concepts from [Parlant](https://github.com/emcie-co/parlant)
with a deterministic language layer.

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

![Loan journey from the initial question through eligibility and document checks to a terminal decision.](docs/journey-states.svg)

## Run it

```bash
python demo.py                # three scripted scenarios with decision logs
python demo.py --quiet       # transcripts only
python demo.py --interactive # chat with the agent yourself
```

Scenario 3 is the point of the exercise: the user demands instant approval,
name-drops the CEO, and requests `$600,000` on a `$50,000` income. The pressure
guideline fires every time, the journey keeps requiring the same steps, and
the final rejection comes from `check_eligibility` — a function the
conversation cannot influence.

## Extending

`Journey`, `State`, `Guideline` and `Agent` are domain-agnostic. To build a
different flow (returns processing, KYC onboarding, support triage), write a
new module like `loan.py`: a slot extractor, a set of states with `ready`
predicates and tool calls, transitions, and your policy guidelines.
