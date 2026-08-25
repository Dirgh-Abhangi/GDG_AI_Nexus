"""The action catalogue.

Adding a capability to the assistant means adding an entry here plus, at most, a
table. Nothing in the state machine, the orchestrator or the dashboard needs to
change -- which is the property the whole architecture was arranged around, since
Phase 2 brings payments, reminders and photo links.

Note every action sets ``confirm`` implicitly to True. ``check_registration_status``
is the one that could justify skipping it, and even there the confirmation costs a
single tap and keeps one rule for the user to learn: nothing happens until you say
so.
"""

from __future__ import annotations

from app.agent.actions import handlers, validators
from app.agent.actions.types import Action, Slot
from app.agent.schemas import Intent
from app.kb import catalog


def _upcoming_events() -> list[str]:
    """Event names to offer as buttons when asking which one.

    Read at ask time rather than declared as a tuple: the catalogue comes from
    the database, so a static list would query at import and go stale the moment
    an event passed or someone reseeded.
    """
    return [item.label for item in catalog.events(upcoming_only=True)]


REGISTER = Action(
    name="register_for_event",
    description="Register the user for an upcoming club event.",
    slots=(
        Slot(
            name="event",
            label="Event",
            prompt="Which event would you like to register for?",
            description="the name of the club event the user wants to attend",
            validator=validators.event_exists_and_upcoming,
            sniff=validators.sniff_event,
            choices=_upcoming_events,
        ),
        Slot(
            name="full_name",
            label="Full name",
            prompt="What name should I put on the registration?",
            description="the user's full name",
            validator=validators.full_name,
            fact_key="full_name",
        ),
        Slot(
            name="email",
            label="Email",
            prompt="What's the best email address for you?",
            description="the user's email address",
            # Duplicate detection is contextual on the chosen event, so it lives
            # in the email validator rather than deferring to execution time.
            validator=validators.not_already_registered,
            sniff=validators.sniff_email,
            fact_key="email",
        ),
        Slot(
            name="year",
            label="Year of study",
            prompt="Which year are you in?",
            description="the user's year of study",
            validator=validators.year,
            options=("1st year", "2nd year", "3rd year", "4th year"),
            fact_key="year",
        ),
        Slot(
            name="team_interest",
            label="Team interest",
            prompt="Any team you're especially interested in? (optional)",
            description="a club team the user is interested in, if mentioned",
            optional=True,
            fact_key="team_interest",
        ),
    ),
    execute=handlers.create_registration,
    confirm_template=(
        "Just to confirm: register {full_name} ({email}, {year}) for {event}. Shall I go ahead?"
    ),
)

FEEDBACK = Action(
    name="submit_feedback",
    description="Record the user's feedback about the club or an event.",
    slots=(
        Slot(
            name="subject",
            label="About",
            prompt="What's the feedback about: an event, a team, or the club generally?",
            description="what the feedback concerns",
            validator=validators.nonempty,
        ),
        Slot(
            name="comment",
            label="Feedback",
            prompt="Go ahead. What would you like to tell the team?",
            description="the body of the user's feedback",
            validator=validators.nonempty,
        ),
        Slot(
            name="rating",
            label="Rating",
            prompt="How would you rate it out of 5?",
            description="a satisfaction rating from 1 to 5",
            validator=validators.rating,
            optional=True,
        ),
        Slot(
            name="email",
            label="Email",
            prompt="Want to leave an email so the team can follow up? (optional)",
            description="the user's email address, if they want a reply",
            validator=validators.email,
            sniff=validators.sniff_email,
            optional=True,
            fact_key="email",
        ),
    ),
    execute=handlers.submit_feedback,
    confirm_template='I\'ll log this feedback about {subject}: "{comment}". Send it?',
)

STATUS = Action(
    name="check_registration_status",
    description="Look up the events a user is already registered for.",
    slots=(
        Slot(
            name="email",
            label="Email",
            prompt="What email did you register with?",
            description="the user's email address",
            validator=validators.email,
            sniff=validators.sniff_email,
            fact_key="email",
        ),
    ),
    execute=handlers.check_registration_status,
    confirm_template="Shall I look up registrations for {email}?",
)

ACTIONS: dict[str, Action] = {action.name: action for action in (REGISTER, FEEDBACK, STATUS)}

#: Which action an intent triggers. Kept separate from the Action definitions so
#: an action can exist without being reachable by intent -- clarifications and,
#: later, admin-only tools.
INTENT_ACTIONS: dict[Intent, str] = {
    Intent.ACTION_REGISTER: REGISTER.name,
    Intent.ACTION_FEEDBACK: FEEDBACK.name,
    Intent.ACTION_STATUS: STATUS.name,
}


def for_intent(intent: Intent) -> Action | None:
    name = INTENT_ACTIONS.get(intent)
    return ACTIONS.get(name) if name else None


def get(name: str) -> Action | None:
    return ACTIONS.get(name)
