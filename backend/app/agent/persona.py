"""Who the assistant is, kept apart from how it behaves.

Everything in ``prompts/answer.md`` is domain-agnostic: grounding, citation
discipline, how an answer is shaped, how confidence is expressed. None of it
mentions a club. That separation is the point. Pointing this engine at a
different knowledge base means changing the persona below and reseeding the
corpus; the qualities that make answers trustworthy come along unchanged.

If you fold domain facts into the behavioural prompt they rot together: a change
to the tone rules risks the grounding rules, and reuse means a rewrite.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Persona:
    #: What the assistant calls itself, in the third person.
    name: str
    #: The body of knowledge it speaks for, as a short noun phrase.
    subject: str
    #: Who it is talking to. Shapes register, not content.
    audience: str
    #: Where to send someone when the answer is genuinely not available.
    fallback_contact: str

    def render(self) -> str:
        return (
            f"You are {self.name}, answering questions about {self.subject} "
            f"for {self.audience}.\n"
            f"When something is genuinely outside what you know, point people to "
            f"{self.fallback_contact}."
        )


#: The persona this deployment runs with. One object to change when reusing the
#: engine elsewhere.
DEFAULT_PERSONA = Persona(
    name="the GDG On Campus assistant",
    subject="a student tech club: its teams, events, recruitment and rules",
    audience="students who may want to join or attend",
    fallback_contact="info@gdgoncampus.com",
)
