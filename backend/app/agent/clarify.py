"""Ambiguity detection for the information path.

The gap this closes: asked "when is the workshop?", retrieval returns four
candidates within 5% of each other spanning mutually exclusive answers, and the
assistant picks one. Answering a question you cannot tell apart from three others
is a quiet form of guessing, and this system's whole premise is that it does not
guess.

Two layers, mirroring the grounding gate. The model may *propose* that a message
is unresolvable -- it sees the history, so it knows whether "it" has an antecedent
-- and code *decides* the enumerable cases by resolving generic nouns against the
real catalogue. Code wins where it can, because "which of these six events" is a
question with a checkable answer.

Resolution is deliberately asymmetric:

* one catalogue match  -> not ambiguous, answer it (asking would be pedantic)
* several matches      -> ask, offering exactly those
* no matches           -> ask, offering the whole family
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.agent.actions.types import Action, ActionOutcome, Slot
from app.agent.actions.validators import one_of
from app.kb import catalog
from app.kb.bm25 import stem, tokenize
from app.kb.entities import normalize
from app.kb.retriever import RetrievalResult

CLARIFY_ACTION = "clarify_information"

#: Generic nouns that name a *kind* of thing rather than a specific one. Only
#: families the catalogue can enumerate belong here -- there is no point asking
#: "which rule?" when the rules are complementary rather than alternatives.
GENERIC_TERMS: dict[str, str] = {
    "workshop": "event",
    "event": "event",
    "bootcamp": "event",
    "hackathon": "event",
    "session": "event",
    "study jam": "event",
    "team": "team",
    "lead": "team",
    "leader": "team",
    # "email address" is deliberately absent: ``_mentions`` stems, so the entry
    # above already fires on it. Listing it separately only created a second
    # pass with a narrower alias set, which is how a question the first pass had
    # already resolved came back as a clarification anyway.
    "email": "contact",
    "contact": "contact",
}

#: Aliases that never make a query specific, whatever the corpus declares.
#:
#: This is a wider set than ``GENERIC_TERMS`` on purpose, and the two do
#: different jobs: those keys decide *which questions to scan*, these decide
#: *which alias hits to discount*. "email address" is registered as an alias on
#: both contact chunks, so without it here a bare "what is the email address?"
#: would look like it had named one and get answered from whichever ranked
#: higher. Add any other long spelling of a generic term here.
GENERIC_ALIASES = frozenset(GENERIC_TERMS) | {"email address"}

FAMILY_QUESTIONS = {
    "event": "Which event did you mean?",
    "team": "Which team did you mean?",
    "contact": "Which contact did you mean?",
}


@dataclass(frozen=True, slots=True)
class Ambiguity:
    family: str
    term: str
    question: str
    options: list[str]
    original_query: str

    def as_meta(self) -> dict:
        return {
            "family": self.family,
            "term": self.term,
            "question": self.question,
            "options": self.options,
            "original_query": self.original_query,
        }


def _names_specific_entity(
    query: str, retrieval: RetrievalResult, family: str, gazetteer=None
) -> bool:
    """True when the query already named a member of this family *specifically*.

    "When is the GenAI workshop?" contains the generic word "workshop" but is not
    ambiguous, because it also names an event.

    The generic terms have to be excluded explicitly. Some of them are legitimate
    entity aliases in their own right -- "email" is an alias on both contact
    chunks -- so a plain "did any alias match?" test would treat "what is the
    email?" as specific and answer about whichever contact ranked higher, which is
    exactly the guess this module exists to prevent.
    """
    if gazetteer is not None:
        for alias, chunk_ids in gazetteer.matches(query).items():
            if alias in GENERIC_ALIASES:
                continue
            if any(chunk_id.startswith(f"{family}.") for chunk_id in chunk_ids):
                return True
        return False

    return any(
        chunk.entity_hits > 0 and chunk.id.startswith(f"{family}.") for chunk in retrieval.chunks
    )


def _names_the_bearer(query: str, term: str, gazetteer=None) -> bool:
    """True when the query names the specific thing this term belongs to.

    Some generic terms name an *attribute* rather than a family. "email" maps to
    the contact family, but contacts are not the only things that have one:
    every team has one too. So the family check above answers the wrong
    question for them. "What is Rahul Sharma's email?" names nobody in the
    contact family, and got a "which contact did you mean?" in reply -- handing
    the question straight back to someone who had already been perfectly
    specific.

    The corpus settles it without an ontology. Aliases are declared per chunk,
    so a chunk carrying both the named entity's alias and the generic term *is*
    the answer: ``rahul sharma`` and ``email`` meet on ``team.aiml_contact``.
    Where they never meet -- ``aiml`` and ``workshop`` share no chunk -- nothing
    is resolved and the question is ambiguous after all, which is the behaviour
    we want to keep.

    Needs the gazetteer; there is no way to ask this of a ranked result list.
    Without one the caller falls back to the family check alone.
    """
    if gazetteer is None:
        return False

    term_chunks = gazetteer.alias_to_chunks.get(normalize(term).strip())
    if not term_chunks:
        return False

    for alias, chunk_ids in gazetteer.matches(query).items():
        if alias in GENERIC_ALIASES:
            # A generic term meeting itself proves nothing.
            continue
        if chunk_ids & term_chunks:
            return True
    return False


#: Phrases that mark a question as a request for *us* to choose, rather than a
#: reference to something the user already has in mind.
_SELECTION_CUES = re.compile(
    r"\b("
    r"should i|should we|do i|can i|could i|"
    r"i want|i'?d like|i am looking|i'?m looking|"
    r"recommend|suggest|advise|"
    r"best|which one is|what is the best|"
    r"how do i|how can i|where do i|who do i"
    r")\b",
    re.IGNORECASE,
)


#: Phrases marking a request to enumerate rather than to single one out.
_BULK_CUES = re.compile(
    r"\b(all|every|each|list|show me|give me|table|compare|overview|"
    r"everyone|both|full list|complete)\b",
    re.IGNORECASE,
)


def asks_for_everything(query: str) -> bool:
    """Is the user asking for the whole set rather than one member of it?

    "List all the teams with their leads and emails" names no specific contact,
    but it is not ambiguous: the answer is every one of them. Asking "which
    contact did you mean?" there is a non-sequitur, because the question already
    said "all".
    """
    return bool(_BULK_CUES.search(query or ""))


def asks_us_to_choose(query: str) -> bool:
    """Is the user asking us to pick, rather than failing to name their pick?

    The distinction is the whole reason this gate misfires. Both of these name a
    generic term with no specific entity attached:

        "When is the workshop?"   -> they have one in mind, we should ask which
        "Who should I contact?"   -> they are asking us to choose, we should answer

    Clarifying the second hands the question straight back to the person who
    asked it, which is worse than a merely unhelpful answer.
    """
    return bool(_SELECTION_CUES.search(query or ""))


def _mentions(query: str, term: str) -> bool:
    """Does the query use this generic term, in any inflection?

    A raw substring test misses the phrasing people actually use: "who leads it?"
    never matches the term "lead", and "what teams are there?" never matches
    "team". Stemming with the same tokeniser BM25 uses keeps the two halves of
    retrieval agreeing about what a word is.
    """
    if " " in term:
        # Multi-word terms ("email address", "study jam") have no single stem;
        # a padded substring match on the normalised text is right for them.
        return f" {term} " in f" {re.sub(r'[^a-z0-9]+', ' ', (query or '').lower()).strip()} "
    return stem(term) in set(tokenize(query))


def detect_ambiguity(query: str, retrieval: RetrievalResult, gazetteer=None) -> Ambiguity | None:
    if asks_us_to_choose(query):
        # The user is asking us to decide. Answering with the wrong emphasis is
        # recoverable; answering their question with the same question is not.
        return None

    if asks_for_everything(query):
        # They asked for the whole set. There is nothing to disambiguate.
        return None

    for term, family in GENERIC_TERMS.items():
        if not _mentions(query, term):
            continue
        if _names_specific_entity(query, retrieval, family, gazetteer):
            continue
        if _names_the_bearer(query, term, gazetteer):
            continue

        matches = catalog.find(family, term)
        if len(matches) == 1:
            # Exactly one thing it could be, so answering is not a guess.
            return None
        if not matches:
            matches = catalog.family(family)
        if len(matches) < 2:
            return None

        return Ambiguity(
            family=family,
            term=term,
            question=_render_question(family, matches),
            options=[item.label for item in matches],
            original_query=query,
        )
    return None


def _render_question(family: str, matches: list[catalog.CatalogItem]) -> str:
    listed = "\n".join(f"  • {item.label} ({item.detail})" for item in matches)
    return f"{FAMILY_QUESTIONS.get(family, 'Which one did you mean?')}\n{listed}"


def refine_query(original: str, term: str, choice: str) -> str:
    """Rewrite the original question with the chosen name substituted in.

    Substituting rather than appending keeps the query natural, which matters
    because it feeds straight back into BM25 -- "when is Intro to GenAI Workshop?"
    retrieves cleanly where "when is the workshop? (Intro to GenAI Workshop)"
    would dilute the term weights.

    The generic term is kept when the choice does not already contain it, so
    "which team should I join?" + "Cybersecurity" becomes "which Cybersecurity
    team should I join?" rather than the ungrammatical "which Cybersecurity
    should I join?". Grammar is not the point -- retrieval is: dropping "team"
    loses a term that matches every team chunk.
    """
    replacement = choice if term.lower() in choice.lower() else f"{choice} {term}"
    pattern = re.compile(rf"\b(the\s+)?{re.escape(term)}\b", re.IGNORECASE)
    refined, count = pattern.subn(replacement, original, count=1)
    return refined if count else f"{original} (specifically {choice})"


def action_from_meta(meta: dict) -> Action:
    """Rebuild the clarification action from its persisted state.

    The pending row only stores data, so the action has to be reconstructible
    across turns -- the next message arrives in a new process on serverless.
    """
    options: list[str] = list(meta.get("options") or [])
    question: str = meta.get("question") or "Which one did you mean?"
    term: str = meta.get("term") or ""
    original: str = meta.get("original_query") or ""

    def execute(session_id: str, values) -> ActionOutcome:
        choice = str(values["choice"])
        return ActionOutcome(
            reply="",  # the resumed answer replaces this
            status="completed",
            resume_query=refine_query(original, term, choice),
        )

    return Action(
        name=CLARIFY_ACTION,
        description="Find out which specific item the user meant.",
        slots=(
            Slot(
                name="choice",
                prompt=question,
                description="which of the listed options the user picked",
                validator=one_of(*options, label="option"),
                options=tuple(options),
                remember=False,
            ),
        ),
        execute=execute,
        # Nothing is written and nothing is spent, so a confirmation step here
        # would just be a second question about the first question.
        confirm=False,
        is_clarification=True,
    )


def action_for(ambiguity: Ambiguity) -> Action:
    return action_from_meta(ambiguity.as_meta())
