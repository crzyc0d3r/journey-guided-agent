"""The generic instruction-following agent runtime.

Each turn is handled in a fixed, auditable order:

    1. slot extraction  - pull structured facts out of the user message
    2. guidelines       - policy layer; may refuse / explain / escalate
    3. journey engine   - advance the state machine, calling tools when a
                          tool state is reached, until a chat or end state
                          asks something of the user

Every step appends to a per-turn decision log, so you can always inspect
exactly *why* the agent said what it said.
"""
from __future__ import annotations

from .guidelines import GuidelineEngine
from .journey import Journey


class Agent:
    def __init__(self, name: str, journey: Journey, guidelines: list,
                 extractor, glossary: dict):
        journey.validate()
        self.name = name
        self.journey = journey
        self.guideline_engine = GuidelineEngine(guidelines)
        self.extractor = extractor  # (message, ctx) -> dict of slot updates
        self.glossary = glossary
        self.ctx: dict = {"slots": {}, "done": False}
        self.current = journey.initial
        self.decision_log: list = []

    # ------------------------------------------------------------------
    def handle(self, message: str) -> str:
        """Process one user message and return the agent's reply."""
        log = []
        if self.ctx["done"]:
            return ("This application is closed. Please start a new "
                    "conversation for another request.")

        # 1. slot extraction
        updates = self.extractor(message, self.ctx)
        if updates:
            self.ctx["slots"].update(updates)
            log.append(f"captured slots: {updates}")

        # 2. guidelines (policy layer)
        fragments, fired = self.guideline_engine.evaluate(message, self.ctx)
        for description in fired:
            log.append(f"guideline fired: {description}")

        # 3. journey engine
        while True:
            state = self.journey.states[self.current]

            if state.kind == "chat":
                if state.ready and state.ready(self.ctx):
                    nxt = self.journey.next_state(self.current, self.ctx)
                    log.append(f"state {self.current} satisfied -> {nxt}")
                    self.current = nxt
                    continue
                fragments.append(state.render(self.ctx))
                break

            if state.kind == "tool":
                result = state.run(self.ctx)
                self.ctx.update(result)
                log.append(f"tool state {self.current} returned: {result}")
                nxt = self.journey.next_state(self.current, self.ctx)
                log.append(f"transition {self.current} -> {nxt}")
                self.current = nxt
                continue

            # end state
            fragments.append(state.render(self.ctx))
            self.ctx["done"] = True
            log.append(f"journey ended in state {self.current}")
            break

        self.decision_log.append({"message": message, "events": log})
        return " ".join(fragments)

    # ------------------------------------------------------------------
    def last_reasoning(self) -> list:
        """Decision events for the most recent turn (explainability)."""
        return self.decision_log[-1]["events"] if self.decision_log else []
