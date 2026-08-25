"""Tests for the clarification gate on the information path.

Asking "which one did you mean?" instead of picking the highest-ranked candidate
is the difference between an assistant that answers and one that guesses. These
tests pin where that line sits: one match answers, several ask.
"""

from __future__ import annotations

import pytest

from app.agent import clarify
from app.agent.actions import machine
from app.agent.actions.types import Action
from app.kb.retriever import ChunkStore, HybridRetriever, RetrievalResult

# --- pure -----------------------------------------------------------------


def test_refine_query_substitutes_the_chosen_name():
    refined = clarify.refine_query("when is the workshop?", "workshop", "Intro to GenAI Workshop")
    assert "Intro to GenAI Workshop" in refined
    assert refined.lower().count("workshop") == 1


def test_refine_query_keeps_the_generic_term_when_the_choice_lacks_it():
    """Dropping "team" would lose a word that matches every team chunk, so the
    refined query is worse at retrieval even though it reads shorter."""
    refined = clarify.refine_query("which team should i join?", "team", "Cybersecurity")
    assert "Cybersecurity team" in refined


def test_refine_query_appends_when_the_term_is_absent():
    refined = clarify.refine_query("tell me more", "event", "HackFest 2025")
    assert "HackFest 2025" in refined


def test_action_from_meta_rebuilds_a_usable_action():
    action = clarify.action_from_meta(
        {
            "family": "event",
            "term": "event",
            "question": "Which event?",
            "options": ["HackFest 2025", "Cloud Study Jam"],
            "original_query": "when is the event?",
        }
    )
    assert isinstance(action, Action)
    assert action.name == clarify.CLARIFY_ACTION
    assert action.is_clarification is True
    # Nothing is written and nothing is spent, so a confirmation step here would
    # only be a second question about the first question.
    assert action.confirm is False
    assert [slot.name for slot in action.slots] == ["choice"]


def test_clarification_executor_returns_a_resume_query():
    action = clarify.action_from_meta(
        {
            "term": "event",
            "question": "Which event?",
            "options": ["HackFest 2025"],
            "original_query": "when is the event?",
        }
    )
    outcome = action.execute("session", {"choice": "HackFest 2025"})
    assert outcome.resume_query is not None
    assert "HackFest 2025" in outcome.resume_query


def test_clarification_rejects_an_unlisted_choice():
    action = clarify.action_from_meta(
        {
            "term": "team",
            "question": "Which team?",
            "options": ["AIML", "Cloud"],
            "original_query": "q",
        }
    )
    slot = action.slots[0]
    with pytest.raises(Exception) as excinfo:
        slot.validator("Marketing", {})
    assert "AIML" in getattr(excinfo.value, "candidates", [])


def test_no_generic_term_means_no_ambiguity():
    empty = RetrievalResult(query="who founded the club?", chunks=[])
    assert clarify.detect_ambiguity("who founded the club?", empty) is None


# --- against the real corpus ----------------------------------------------


@pytest.fixture
def store() -> ChunkStore:
    # A fresh store rather than the module singleton, so nothing leaks between
    # tests and the index reflects the database as it is right now.
    built = ChunkStore()
    built.refresh()
    return built


async def detect(store: ChunkStore, query: str):
    result = await HybridRetriever(store=store).retrieve(query)
    return clarify.detect_ambiguity(query, result, store.gazetteer)


@pytest.mark.pg
async def test_bare_email_question_asks_which_contact(store):
    """ "email" is a registered alias on both contact chunks, so a naive
    "did any alias match?" check would call this specific and silently answer
    about whichever contact ranked higher. That is exactly the guess this gate
    exists to prevent, and it is easy to regress."""
    ambiguity = await detect(store, "what is the email?")
    assert ambiguity is not None
    assert ambiguity.family == "contact"
    assert len(ambiguity.options) >= 2


@pytest.mark.pg
async def test_bare_team_question_offers_every_team(store):
    ambiguity = await detect(store, "who leads the team?")
    assert ambiguity is not None
    assert ambiguity.family == "team"
    assert "AIML" in ambiguity.options
    assert len(ambiguity.options) == 6


@pytest.mark.pg
async def test_single_match_answers_instead_of_asking(store):
    """Exactly one event contains "workshop". Asking would be pedantic."""
    assert await detect(store, "when is the workshop?") is None


@pytest.mark.pg
async def test_named_event_is_not_ambiguous(store):
    assert await detect(store, "when is the GenAI workshop?") is None


@pytest.mark.pg
async def test_named_team_is_not_ambiguous(store):
    assert await detect(store, "who leads AIML?") is None


@pytest.mark.pg
async def test_question_generates_options_with_useful_detail(store):
    ambiguity = await detect(store, "who leads the team?")
    # The rendered question lists the leads, so the user can choose on substance
    # rather than on a bare list of names.
    assert "Rahul Sharma" in ambiguity.question


@pytest.mark.pg
async def test_clarification_round_trip(pg_session_id, store, stub_llm):
    ambiguity = await detect(store, "what is the email?")
    action = clarify.action_for(ambiguity)
    client = stub_llm(extract=lambda _m: {})

    asked = await machine.step(
        pg_session_id,
        action,
        "what is the email?",
        client=client,
        meta=ambiguity.as_meta(),
    )
    assert asked.completed is False
    assert asked.options == ambiguity.options

    chosen = ambiguity.options[-1]
    resolved = await machine.step(pg_session_id, action, chosen, client=client)
    assert resolved.completed is True
    assert resolved.resume_query is not None
    assert chosen.split()[0] in resolved.resume_query


@pytest.mark.pg
async def test_unlisted_answer_reasks_with_candidates(pg_session_id, store, stub_llm):
    ambiguity = await detect(store, "who leads the team?")
    action = clarify.action_for(ambiguity)
    client = stub_llm(extract=lambda _m: {})

    await machine.step(
        pg_session_id, action, "who leads the team?", client=client, meta=ambiguity.as_meta()
    )
    turn = await machine.step(pg_session_id, action, "Marketing", client=client)

    assert turn.completed is False
    assert turn.options


@pytest.mark.pg
async def test_selection_requests_are_answered_not_bounced_back(store):
    """ "Who should I contact?" asks us to choose. Replying "which contact did you
    mean?" hands the question back to the person who asked it, which is worse
    than an answer with the wrong emphasis.

    Contrast with "what is the email?", which names a thing the user already has
    in mind and is genuinely worth one question."""
    for query in (
        "who should i contact about joining?",
        "which team should i join?",
        "how do i contact the club?",
        "i want to join, who do i email?",
    ):
        assert await detect(store, query) is None, query


def test_selection_cue_detection():
    for query in ("who should i contact", "which team should i join", "how do i join"):
        assert clarify.asks_us_to_choose(query), query
    for query in ("when is the workshop", "what is the email", "who leads the team"):
        assert not clarify.asks_us_to_choose(query), query


# --- attributes that are not families --------------------------------------
#
# "email" maps to the contact family, but contacts are not the only things that
# have one. Every team does too, so a query naming a team lead is specific even
# though it names nobody in the contact family. These pin the fix and, just as
# importantly, pin that it did not swallow the genuinely ambiguous cases.


@pytest.mark.pg
async def test_named_person_resolves_their_email(store):
    """The whole misfire: the query names one person, and got asked which
    contact it meant. ``rahul sharma`` and ``email`` meet on one chunk, so
    there is nothing to ask about."""
    assert await detect(store, "what is Rahul Sharma's email?") is None


@pytest.mark.pg
async def test_named_team_resolves_its_email(store):
    assert await detect(store, "what is the AIML team email?") is None


@pytest.mark.pg
async def test_named_team_resolves_its_contact(store):
    assert await detect(store, "what is the cybersecurity team contact?") is None


@pytest.mark.pg
async def test_longer_spelling_of_a_generic_term_still_asks(store):
    """ "email address" is a registered alias on both contact chunks, so it must
    be discounted the same way "email" is. Otherwise a bare question looks like
    it named a contact and gets answered from whichever ranked higher."""
    ambiguity = await detect(store, "what is the email address?")
    assert ambiguity is not None
    assert ambiguity.family == "contact"


@pytest.mark.pg
async def test_named_person_with_the_longer_spelling_resolves(store):
    assert await detect(store, "what is Rahul Sharma's email address?") is None


@pytest.mark.pg
async def test_naming_an_unrelated_entity_does_not_resolve_the_term(store):
    """A team and a workshop share no chunk, so naming a team settles nothing
    about which event was meant. This is the half of the rule that keeps the
    gate useful."""
    ambiguity = await detect(store, "when is the AIML session?")
    assert ambiguity is not None
    assert ambiguity.family == "event"


def test_generic_aliases_covers_every_generic_term():
    """The two sets do different jobs and drift apart easily: GENERIC_TERMS
    decides what to scan, GENERIC_ALIASES decides what to discount. Every term
    must appear in both, or a question that mentions it can be treated as
    though it had named something."""
    assert set(clarify.GENERIC_TERMS) <= clarify.GENERIC_ALIASES
