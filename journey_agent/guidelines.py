"""Guidelines: condition-action pairs that constrain agent behavior.

A guideline fires when its condition matches the incoming message (and the
conversation context). Its action produces a response fragment that is
prepended to whatever the journey says next - e.g. a polite refusal
followed by a restatement of the current required step. This is how
business policy stays enforced no matter what the user tries.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class Guideline:
    description: str
    condition: Callable  # (message: str, ctx: dict) -> bool
    action: Callable     # (message: str, ctx: dict) -> str


class GuidelineEngine:
    def __init__(self, guidelines: list):
        self.guidelines = list(guidelines)

    def evaluate(self, message: str, ctx: dict):
        """Return (response_fragments, fired_descriptions) for this turn."""
        fragments, fired = [], []
        for guideline in self.guidelines:
            if guideline.condition(message, ctx):
                fragments.append(guideline.action(message, ctx))
                fired.append(guideline.description)
        return fragments, fired
