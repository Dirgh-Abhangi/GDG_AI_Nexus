"""Tests for agentic actions: validators, and the slot-filling state machine.

The machine tests run against real Postgres because the whole design claim is
that slot state lives in a table rather than in the model's context. Verifying it
against an in-memory fake would test the claim's opposite.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.agent import facts
from app.agent.actions import machine, registry, validators
from app.agent.actions.types import STATE_AWAITING_CONFIRMATION, Slot, SlotError
from app.db.models import ActionLog, Feedback, Registration
from app.db.session import session_scope

# --- validators (pure) -----------------------------------------------------


@pytest.mark.parametrize(
    "raw,expected",
    [("A@B.COM", "a@b.com"), (" bob@club.org ", "bob@club.org")],
)
def test_email_accepts_and_lowercases(raw, expected):
    assert validators.email(raw, {}).value == expected


@pytest.mark.parametrize("raw", ["bob", "a@b", "", "no spaces@here .com", "@nope.com"])
def test_email_rejects_malformed(raw):
    with pytest.raises(SlotError):
        validators.email(raw, {})


@pytest.mark.parametrize(
    "raw,expected",
    [("2", 2), ("2nd", 2), ("second", 2), ("II", 2), ("3rd year", 3), ("1", 1), ("4th", 4)],
)
def test_year_normalises(raw, expected):
    assert validators.year(raw, {}).value == expected


@pytest.mark.parametrize("raw", ["banana", "9", "", "zeroth"])
def test_year_rejects_nonsense(raw):
    with pytest.raises(SlotError):
        validators.year(raw, {})


@pytest.mark.parametrize("raw", ["a", "  ", "1234"])
def test_full_name_rejects_junk(raw):
    with pytest.raises(SlotError):
        validators.full_name(raw, {})


def test_full_name_accepts_a_real_name():
    assert validators.full_name("Dirgh Patel", {}).value == "Dirgh Patel"


@pytest.mark.parametrize("raw,expected", [("4", 4), ("I'd say 5", 5), ("1/5", 1)])
def test_rating_extracts_a_score(raw, expected):
    assert validators.rating(raw, {}).value == expected


@pytest.mark.parametrize("raw", ["ten", "", "no number"])
def test_rating_rejects_out_of_range(raw):
    with pytest.raises(SlotError):
        validators.rating(raw, {})


def test_one_of_matches_case_insensitively():
    check = validators.one_of("AIML", "Cloud")
    assert check("aiml", {}).value == "AIML"


def test_one_of_offers_candidates_on_a_near_miss():
    """An ambiguous value should prompt a choice, not a bare rejection."""
    check = validators.one_of("Cybersecurity", "Cloud")
    with pytest.raises(SlotError) as excinfo:
        check("cybersecurty", {})
    assert "Cybersecurity" in excinfo.value.candidates


# --- action definitions (pure) --------------------------------------------


def test_missing_ignores_optional_slots():
    action = registry.REGISTER
    filled = {"event": "genai_workshop", "full_name": "A B", "email": "a@b.com", "year": 2}
    assert action.missing(filled) == []


def test_missing_reports_unfilled_required_slots():
    names = [slot.name for slot in registry.REGISTER.missing({})]
    assert names[0] == "event"
    assert "team_interest" not in names


def test_every_action_confirms_by_default():
    """Confirmation is policy, not per-action taste: each of these writes a row."""
    for action in registry.ACTIONS.values():
        assert action.confirm is True, f"{action.name} skips confirmation"


def test_intent_routing_covers_every_action_intent():
    from app.agent.schemas import Intent

    for intent in (Intent.ACTION_REGISTER, Intent.ACTION_FEEDBACK, Intent.ACTION_STATUS):
        assert registry.for_intent(intent) is not None


# --- the state machine (Postgres) -----------------------------------------

pytestmark_pg = pytest.mark.pg

SCRIPT = {
    "register me for the GenAI workshop": {"event": "GenAI workshop"},
    "Ishaan Kulkarni": {"full_name": "Ishaan Kulkarni"},
    "ishaan@example.com": {"email": "ishaan@example.com"},
    "2nd year": {"year": "2nd"},
}


def scripted(message: str) -> dict:
    return SCRIPT.get(message, {})


async def drive(session_id, action, messages, client):
    turn = None
    for message in messages:
        turn = await machine.step(session_id, action, message, client=client)
    return turn


@pytest.mark.pg
async def test_registration_happy_path(pg_session_id, stub_llm):
    client = stub_llm(extract=scripted)
    turn = await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "register me for the GenAI workshop",
            "Ishaan Kulkarni",
            "ishaan@example.com",
            "2nd year",
            "skip",
            "yes",
        ],
        client,
    )

    assert turn.completed is True
    with session_scope() as db:
        row = db.scalar(select(Registration).where(Registration.email == "ishaan@example.com"))
        assert row is not None
        assert row.year == 2
        logged = db.scalar(select(ActionLog).where(ActionLog.session_id == pg_session_id))
        assert logged.action_name == "register_for_event"
        assert logged.status == "completed"


@pytest.mark.pg
async def test_ambiguous_confirmation_never_executes(pg_session_id, stub_llm):
    """The most important guarantee here: an unclear answer writes nothing.

    Interpreting "hmm maybe" as consent would create a registration the user
    never agreed to, which is worse than any number of extra questions.
    """
    client = stub_llm(extract=scripted)
    turn = await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "register me for the GenAI workshop",
            "Ishaan Kulkarni",
            "ishaan@example.com",
            "2nd year",
            "hmm maybe",
        ],
        client,
    )

    assert turn.state == STATE_AWAITING_CONFIRMATION
    assert turn.completed is False
    assert "yes or no" in turn.reply.lower()
    with session_scope() as db:
        assert (
            db.scalar(select(Registration).where(Registration.session_id == pg_session_id)) is None
        )


@pytest.mark.pg
async def test_declining_confirmation_cancels_and_writes_nothing(pg_session_id, stub_llm):
    client = stub_llm(extract=scripted)
    turn = await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "register me for the GenAI workshop",
            "Ishaan Kulkarni",
            "ishaan@example.com",
            "2nd year",
            "no",
        ],
        client,
    )

    assert turn.cancelled is True
    assert machine.has_pending(pg_session_id) is None
    with session_scope() as db:
        assert (
            db.scalar(select(Registration).where(Registration.session_id == pg_session_id)) is None
        )


@pytest.mark.pg
@pytest.mark.parametrize("phrase", ["cancel", "never mind", "actually forget it"])
async def test_cancel_clears_the_pending_row(pg_session_id, stub_llm, phrase):
    client = stub_llm(extract=scripted)
    await machine.step(
        pg_session_id, registry.REGISTER, "register me for the GenAI workshop", client=client
    )
    assert machine.has_pending(pg_session_id) == "register_for_event"

    turn = await machine.step(pg_session_id, registry.REGISTER, phrase, client=client)
    assert turn.cancelled is True
    assert machine.has_pending(pg_session_id) is None


@pytest.mark.pg
async def test_invalid_email_is_reasked_and_not_stored(pg_session_id, stub_llm):
    client = stub_llm(extract=lambda m: {"email": m} if "@" in m or m == "nope" else scripted(m))
    turn = await drive(
        pg_session_id,
        registry.REGISTER,
        ["register me for the GenAI workshop", "Ishaan Kulkarni", "nope"],
        client,
    )

    assert "email" in turn.reply.lower()
    assert "email" not in turn.filled


@pytest.mark.pg
async def test_completed_event_is_refused_with_alternatives(pg_session_id, stub_llm):
    """Flutter Forward already happened, so registration must be closed."""
    client = stub_llm(extract=lambda m: {"event": m})
    turn = await machine.step(pg_session_id, registry.REGISTER, "Flutter Forward", client=client)
    assert "already took place" in turn.reply
    assert any("HackFest" in option for option in turn.options)


@pytest.mark.pg
async def test_unknown_event_offers_the_upcoming_ones(pg_session_id, stub_llm):
    """A name that matches nothing should list what is actually available,
    rather than rejecting the user and leaving them to guess."""
    client = stub_llm(extract=lambda m: {"event": m})
    turn = await machine.step(
        pg_session_id, registry.REGISTER, "Quantum Computing Summit", client=client
    )
    assert "couldn't find" in turn.reply.lower()
    assert any("HackFest" in option for option in turn.options)
    # The completed event must never be offered as something to register for.
    assert not any("Flutter Forward" in option for option in turn.options)


@pytest.mark.pg
async def test_partial_event_name_resolves_without_asking(pg_session_id, stub_llm):
    """Exactly one event contains "workshop", so asking which one would be
    pedantic. Only genuine ambiguity earns a question."""
    client = stub_llm(extract=lambda m: {"event": m})
    turn = await machine.step(pg_session_id, registry.REGISTER, "workshop", client=client)
    assert turn.filled["event"] == "genai_workshop"


@pytest.mark.pg
async def test_duplicate_registration_is_friendly_not_a_crash(pg_session_id, stub_llm):
    client = stub_llm(extract=scripted)
    await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "register me for the GenAI workshop",
            "Ishaan Kulkarni",
            "ishaan@example.com",
            "2nd year",
            "skip",
            "yes",
        ],
        client,
    )

    turn = await drive(
        pg_session_id,
        registry.REGISTER,
        ["register me for the GenAI workshop", "Ishaan Kulkarni", "ishaan@example.com"],
        client,
    )
    assert "already registered" in turn.reply.lower()


@pytest.mark.pg
async def test_flow_completes_even_when_extraction_always_fails(pg_session_id, stub_llm):
    """With extraction returning nothing, the machine falls back to the slot it
    last asked about. Without that, the conversation deadlocks on one question."""
    client = stub_llm(extract=lambda _m: {})
    turn = await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "sign me up",
            "Cloud Study Jam",
            "Meera Nair",
            "meera@example.com",
            "3rd year",
            "none",
            "yes",
        ],
        client,
    )

    assert turn.completed is True
    with session_scope() as db:
        assert db.scalar(select(Registration).where(Registration.email == "meera@example.com"))


@pytest.mark.pg
async def test_stall_guard_offers_an_exit(pg_session_id, stub_llm):
    client = stub_llm(extract=lambda m: {"event": m})
    turn = await drive(
        pg_session_id,
        registry.REGISTER,
        ["register me", "nope", "still nope", "again nope"],
        client,
    )
    assert "cancel" in turn.reply.lower()


@pytest.mark.pg
async def test_completed_action_remembers_facts_and_prefills_the_next(pg_session_id, stub_llm):
    """Facts collected once should not be asked for again in the same session."""
    client = stub_llm(extract=scripted)
    await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "register me for the GenAI workshop",
            "Ishaan Kulkarni",
            "ishaan@example.com",
            "2nd year",
            "skip",
            "yes",
        ],
        client,
    )

    remembered = facts.get_facts(pg_session_id)
    assert remembered["email"] == "ishaan@example.com"
    assert remembered["year"] == "2"

    # The status action needs only an email, and already knows it.
    blind = stub_llm(extract=lambda _m: {})
    turn = await machine.step(
        pg_session_id, registry.STATUS, "what am i registered for", client=blind
    )
    assert turn.state == STATE_AWAITING_CONFIRMATION
    assert "ishaan@example.com" in turn.reply


@pytest.mark.pg
async def test_feedback_completes_without_its_optional_slots(pg_session_id, stub_llm):
    client = stub_llm(
        extract=lambda m: (
            {"subject": "the GenAI workshop", "comment": "Really useful session."}
            if "feedback" in m
            else {}
        )
    )
    turn = await drive(
        pg_session_id,
        registry.FEEDBACK,
        ["i want to leave feedback about the workshop", "yes"],
        client,
    )

    assert turn.completed is True
    with session_scope() as db:
        row = db.scalar(select(Feedback).where(Feedback.session_id == pg_session_id))
        assert row is not None
        assert row.rating is None


@pytest.mark.pg
async def test_status_lookup_reports_nothing_found_for_an_unknown_email(pg_session_id, stub_llm):
    client = stub_llm(extract=lambda m: {"email": m} if "@" in m else {})
    turn = await drive(
        pg_session_id, registry.STATUS, ["check my status", "nobody@example.com", "yes"], client
    )
    assert "don't have any registrations" in turn.reply


@pytest.mark.pg
async def test_pending_state_is_visible_and_cleared_on_completion(pg_session_id, stub_llm):
    client = stub_llm(extract=scripted)
    await machine.step(
        pg_session_id, registry.REGISTER, "register me for the GenAI workshop", client=client
    )

    name, payload, state = machine.load_pending(pg_session_id)
    assert name == "register_for_event"
    assert payload["values"]["event"] == "genai_workshop"
    assert state == "collecting"

    await drive(
        pg_session_id,
        registry.REGISTER,
        ["Ishaan Kulkarni", "ishaan@example.com", "2nd year", "skip", "yes"],
        client,
    )
    assert machine.load_pending(pg_session_id) is None


@pytest.mark.pg
async def test_profile_facts_prefill_the_whole_registration(pg_session_id, stub_llm):
    """A profile-seeded session should skip straight to confirmation.

    This is the payoff for routing profile data through ``session_facts``
    instead of giving it its own path: the slot machine cannot tell a fact that
    came from a signed-in profile apart from one the user mentioned in passing,
    so a registration that would otherwise cost four questions costs none.
    """
    facts.set_facts(
        pg_session_id,
        {
            "full_name": "Alex Sharma",
            "email": "alex.prefill@campus.edu",
            "year": "3rd year",
            "team_interest": "AIML",
        },
    )

    # The model extracts only the event; everything else is already known.
    client = stub_llm(extract=lambda _m: {})
    turn = await machine.step(
        pg_session_id,
        registry.REGISTER,
        "register me for the GenAI workshop",
        client=client,
    )

    assert turn.state == STATE_AWAITING_CONFIRMATION
    assert turn.asked is None, "nothing should be asked when the profile covers it"

    assert turn.missing == []
    assert turn.filled["full_name"] == "Alex Sharma"
    assert turn.filled["email"] == "alex.prefill@campus.edu"
    assert turn.filled["team_interest"] == "AIML"
    # "3rd year" was stored as "3" and comes back out in the readable form.
    assert turn.display["year"] == "3rd year"
    assert "Alex Sharma" in turn.reply


# --- a question is not an answer -------------------------------------------


@pytest.mark.parametrize(
    "message",
    [
        "wait, when is that workshop?",
        "What time does it start",
        "how much does it cost?",
        "um, actually, when is it?",
        "Tell me more about the AIML team",
    ],
)
def test_questions_are_not_mistaken_for_answers(message):
    assert machine.looks_like_an_answer(message) is False


@pytest.mark.parametrize(
    "message",
    [
        "Alex Sharma",
        "alex@campus.edu",
        "2nd year",
        "Whitney Houston",  # starts with "wh" but is not interrogative
        "Willow Chen",
        "Doughnut Society",
        "Canberra",
    ],
)
def test_real_answers_are_still_accepted(message):
    assert machine.looks_like_an_answer(message) is True


@pytest.mark.pg
async def test_a_question_mid_form_does_not_land_in_a_slot(pg_session_id, stub_llm):
    """The bug this pins wrote a whole sentence into a registration.

    Asked for a name, a user who replies "wait, when is that workshop?" used to
    have that stored as their full name and submitted on a real row, because the
    asked-slot fallback applies the raw message whenever extraction is empty.
    """
    client = stub_llm(extract=lambda _m: {})
    await machine.step(
        pg_session_id, registry.REGISTER, "register me for the GenAI workshop", client=client
    )
    turn = await machine.step(
        pg_session_id, registry.REGISTER, "wait, when is that workshop?", client=client
    )

    assert "full_name" not in turn.filled
    assert turn.deferred is True
    assert turn.resume_query == "wait, when is that workshop?"
    # The form is untouched and still asking the same thing.
    assert turn.asked == "full_name"
    assert machine.has_pending(pg_session_id) == registry.REGISTER.name


@pytest.mark.pg
async def test_one_bad_remembered_fact_keeps_the_others(pg_session_id, stub_llm):
    """A remembered email that clashes must not discard the remembered year.

    The pre-fill batch is a set of independent facts, so stopping at the first
    failure used to make a duplicate email cost the user their year and team as
    well -- they were asked to retype what their profile already knew.
    """
    email = "clash@example.com"
    client = stub_llm(extract=scripted)
    await drive(
        pg_session_id,
        registry.REGISTER,
        ["register me for the GenAI workshop", "Ada Lovelace", email, "2nd year", "skip", "yes"],
        client,
    )

    # Same session, same event, same remembered email: the duplicate check fires.
    facts.set_facts(pg_session_id, {"team_interest": "AIML"})
    blind = stub_llm(extract=lambda _m: {})
    turn = await machine.step(
        pg_session_id, registry.REGISTER, "register me for the GenAI workshop", client=blind
    )

    assert "email" not in turn.filled, "the clashing fact is the one that must drop"
    assert turn.filled["full_name"] == "Ada Lovelace"
    assert turn.filled["year"] == 2
    assert turn.filled["team_interest"] == "AIML"
    assert "already registered" in turn.reply


# --- confirmation is a conversation, not a turnstile ------------------------


@pytest.mark.pg
async def test_a_correction_at_confirmation_re_confirms(pg_session_id, stub_llm):
    """ "actually make it DevFest" used to get "Sorry, I need a yes or no".

    The only way to change one value was to cancel and start over. A correction
    now re-opens the form and asks again -- it never executes, so a misread
    correction costs a second confirmation rather than a wrong row.
    """
    client = stub_llm(extract=scripted)
    await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "register me for the GenAI workshop",
            "Ada Lovelace",
            "ada@example.com",
            "2nd year",
            "skip",
        ],
        client,
    )

    revising = stub_llm(extract=lambda _m: {"full_name": "Ada Byron"})
    turn = await machine.step(
        pg_session_id, registry.REGISTER, "actually put Ada Byron on it", client=revising
    )

    assert turn.state == STATE_AWAITING_CONFIRMATION, "a revision must re-confirm, not execute"
    assert turn.completed is False
    assert turn.filled["full_name"] == "Ada Byron"
    assert "Ada Byron" in turn.reply


@pytest.mark.pg
async def test_a_question_at_confirmation_is_deferred(pg_session_id, stub_llm):
    client = stub_llm(extract=scripted)
    await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "register me for the GenAI workshop",
            "Ada Lovelace",
            "ada2@example.com",
            "2nd year",
            "skip",
        ],
        client,
    )

    blind = stub_llm(extract=lambda _m: {})
    turn = await machine.step(
        pg_session_id, registry.REGISTER, "what time does it start?", client=blind
    )

    assert turn.deferred is True
    assert turn.state == STATE_AWAITING_CONFIRMATION
    assert turn.completed is False
    # The summary comes back with it, so the user knows the form is still open.
    assert "Shall I go ahead" in turn.reply or "confirm" in turn.reply.lower()


@pytest.mark.pg
async def test_an_unreadable_reply_at_confirmation_still_re_asks(pg_session_id, stub_llm):
    """The safety property is unchanged: nothing executes on an unclear answer."""
    client = stub_llm(extract=scripted)
    await drive(
        pg_session_id,
        registry.REGISTER,
        [
            "register me for the GenAI workshop",
            "Ada Lovelace",
            "ada3@example.com",
            "2nd year",
            "skip",
        ],
        client,
    )

    blind = stub_llm(extract=lambda _m: {})
    turn = await machine.step(pg_session_id, registry.REGISTER, "hmm let me think", client=blind)

    assert turn.completed is False
    assert turn.state == STATE_AWAITING_CONFIRMATION
    assert "yes or no" in turn.reply.lower()


@pytest.mark.pg
def test_the_event_slot_offers_the_upcoming_events():
    """Asked "which event?" with no list, a user has to guess the exact name.

    The choices are read at ask time rather than declared as a tuple, because
    the catalogue lives in the database: a static list would query at import and
    go stale the moment an event passed.
    """
    options = registry.REGISTER.slot("event").option_list()
    assert "Intro to GenAI Workshop" in options
    assert len(options) >= 2


def test_year_offers_its_fixed_choices_and_they_all_validate():
    """Buttons the validator would reject are worse than no buttons."""
    slot = registry.REGISTER.slot("year")
    assert slot.option_list() == ["1st year", "2nd year", "3rd year", "4th year"]
    for option in slot.option_list():
        assert slot.validator(option, {}).value in (1, 2, 3, 4)


def test_a_failing_choices_lookup_does_not_take_the_question_down():
    def explode() -> list[str]:
        raise RuntimeError("catalogue unreachable")

    slot = Slot(name="event", prompt="Which event?", choices=explode)
    assert slot.option_list() == []
