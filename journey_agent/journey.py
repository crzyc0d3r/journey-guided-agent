"""Generic journey engine: a typed state machine for conversations.

A *journey* tells a customer-facing agent what the multi-step flow of a
conversation is supposed to look like, so the agent guides the user through
it instead of improvising. States come in three kinds:

    * ``chat`` - the agent asks for something and waits until the state's
      ``ready`` predicate says the required slots were collected.
    * ``tool`` - the agent calls a deterministic business function and
      merges its result into the conversation context.
    * ``end``  - terminal state; the journey is over.

Transitions are (condition, destination) pairs evaluated in order against
the shared context dict.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class State:
    name: str
    kind: str = "chat"  # chat | tool | end
    #: what the agent says on (re)entering a chat/end state; str or ctx -> str
    prompt: object = ""
    #: chat states: have we collected what this state needs?
    ready: Optional[Callable] = None
    #: tool states: ctx -> dict of context updates
    run: Optional[Callable] = None

    def render(self, ctx: dict) -> str:
        return self.prompt(ctx) if callable(self.prompt) else str(self.prompt)


@dataclass
class Transition:
    source: str
    target: str
    condition: Callable = field(default=lambda ctx: True)
    label: str = ""


class Journey:
    """A named flow of states with condition-guarded transitions."""

    def __init__(self, name: str, initial: str):
        self.name = name
        self.initial = initial
        self.states: dict = {}
        self.transitions: dict = {}  # source -> list[Transition]

    def add_state(self, state: State) -> "Journey":
        self.states[state.name] = state
        return self

    def add_transition(self, source: str, target: str,
                       condition: Callable = lambda ctx: True,
                       label: str = "") -> "Journey":
        self.transitions.setdefault(source, []).append(
            Transition(source, target, condition, label)
        )
        return self

    def next_state(self, current: str, ctx: dict) -> Optional[str]:
        """First transition out of ``current`` whose condition holds."""
        for tr in self.transitions.get(current, []):
            if tr.condition(ctx):
                return tr.target
        return None

    def validate(self) -> None:
        """Fail fast on transitions pointing at undeclared states."""
        for source, trs in self.transitions.items():
            if source not in self.states:
                raise ValueError(f"transition from unknown state '{source}'")
            for tr in trs:
                if tr.target not in self.states:
                    raise ValueError(f"transition to unknown state '{tr.target}'")
        if self.initial not in self.states:
            raise ValueError(f"unknown initial state '{self.initial}'")
