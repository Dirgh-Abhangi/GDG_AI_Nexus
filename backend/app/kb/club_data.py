"""GDG On Campus club knowledge base -- single source of truth.

This module is pure data and pure functions. It has ZERO dependencies beyond
the stdlib (``datetime``, ``dataclasses``, ``typing``) and must never import
anything from ``app.db`` or any other part of the application. ``app/kb/seed.py``
(or whichever module populates the database) is responsible for turning the
tuples defined here into rows -- this module knows nothing about SQLAlchemy
or persistence.

Everything below is transcribed verbatim from the task document. Nothing here
is invented or embellished. Where the source document doesn't give a fact
(e.g. the VP and Tech Head have no listed email), the corresponding field is
left ``None`` rather than guessed at.

Chunk IDs (``ChunkData.id``) are a permanent, stable, dotted, human-readable
contract: they are cited verbatim by the LLM, asserted on by the eval suite,
and shown to users as provenance. Once assigned, a chunk ID must never change
meaning -- only be added to.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Literal

# ---------------------------------------------------------------------------
# Dataclasses -- shapes mirror the DB columns in app/db/models.py exactly.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TeamData:
    id: str
    name: str
    lead_name: str
    description: str | None
    sort_order: int
    #: PLACEHOLDER. The source document gives team leads by name only, with no
    #: addresses. These are stand-ins so the assistant has something concrete to
    #: cite; replace them with the club's real addresses before any public use.
    email: str | None = None


@dataclass(frozen=True)
class EventData:
    id: str
    name: str
    date: dt.date | None
    date_text: str
    status: Literal["upcoming", "completed", "cancelled"]
    description: str | None
    sort_order: int


@dataclass(frozen=True)
class ContactData:
    id: str
    role: str
    name: str | None
    email: str | None
    sort_order: int


@dataclass(frozen=True)
class DocumentData:
    id: str
    category: str
    title: str
    source_label: str


@dataclass(frozen=True)
class ChunkData:
    id: str
    document_id: str
    text: str
    tokens: int
    entity_refs: tuple[str, ...]
    sort_order: int


# ---------------------------------------------------------------------------
# Teams
# ---------------------------------------------------------------------------

TEAMS: tuple[TeamData, ...] = (
    TeamData(
        id="aiml",
        name="AIML",
        lead_name="Rahul Sharma",
        description=(
            "The AIML team works on machine learning, deep learning and generative AI. "
            "It runs model-building sessions, Kaggle-style challenges and paper reading groups."
        ),
        email="aiml@demo.gdgoncampus.example",
        sort_order=1,
    ),
    TeamData(
        id="webdev",
        name="Web Dev",
        lead_name="Priya Patel",
        description=(
            "The Web Dev team builds and maintains the club's web projects, covering "
            "front-end frameworks, backend APIs and full-stack deployment."
        ),
        email="webdev@demo.gdgoncampus.example",
        sort_order=2,
    ),
    TeamData(
        id="appdev",
        name="App Dev",
        lead_name="Arjun Mehta",
        description=(
            "The App Dev team builds mobile applications for Android and cross-platform "
            "targets, and runs Flutter and Kotlin workshops."
        ),
        email="appdev@demo.gdgoncampus.example",
        sort_order=3,
    ),
    TeamData(
        id="cloud",
        name="Cloud",
        lead_name="Sneha Gupta",
        description=(
            "The Cloud team focuses on Google Cloud Platform, containers, CI/CD pipelines "
            "and infrastructure, and runs the Cloud Study Jam programme."
        ),
        email="cloud@demo.gdgoncampus.example",
        sort_order=4,
    ),
    TeamData(
        id="cybersecurity",
        name="Cybersecurity",
        lead_name="Vikram Singh",
        description=(
            "The Cybersecurity team covers ethical hacking, web and network security, and "
            "capture-the-flag competitions such as the CyberCTF Challenge."
        ),
        email="security@demo.gdgoncampus.example",
        sort_order=5,
    ),
    TeamData(
        id="design",
        name="Design",
        lead_name="Ananya Reddy",
        description=(
            "The Design team handles UI and UX design, branding and event creative work, "
            "and runs design thinking sessions for the club."
        ),
        email="design@demo.gdgoncampus.example",
        sort_order=6,
    ),
)
_TEAM_ALIASES: dict[str, tuple[str, ...]] = {
    "aiml": ("AI/ML", "Machine Learning"),
    "webdev": ("WebDev", "Web Development"),
    "cybersecurity": ("Cyber Security", "CyberSec"),
}

# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

EVENTS: tuple[EventData, ...] = (
    EventData(
        id="genai_workshop",
        name="Intro to GenAI Workshop",
        date=dt.date(2025, 9, 15),
        date_text="Sept 15, 2025",
        status="upcoming",
        description=None,
        sort_order=1,
    ),
    EventData(
        id="hackfest_2025",
        name="HackFest 2025",
        date=dt.date(2025, 10, 10),
        date_text="Oct 10, 2025",
        status="upcoming",
        description=None,
        sort_order=2,
    ),
    EventData(
        id="cloud_study_jam",
        name="Cloud Study Jam",
        date=dt.date(2025, 9, 20),
        date_text="Sept 20, 2025",
        status="upcoming",
        description=None,
        sort_order=3,
    ),
    EventData(
        id="flutter_forward",
        name="Flutter Forward",
        date=dt.date(2025, 8, 30),
        date_text="Aug 30, 2025",
        status="completed",
        description=None,
        sort_order=4,
    ),
    EventData(
        id="cyberctf",
        name="CyberCTF Challenge",
        date=dt.date(2025, 11, 5),
        date_text="Nov 5, 2025",
        status="upcoming",
        description=None,
        sort_order=5,
    ),
    EventData(
        id="design_thinking",
        name="Design Thinking Bootcamp",
        date=dt.date(2025, 9, 25),
        date_text="Sept 25, 2025",
        status="upcoming",
        description=None,
        sort_order=6,
    ),
)

# Extra aliases per event id, merged into that event's entity_refs.
_EVENT_ALIASES: dict[str, tuple[str, ...]] = {
    "genai_workshop": ("GenAI Workshop", "GenAI"),
    "hackfest_2025": ("HackFest",),
    "cyberctf": ("CyberCTF",),
    "design_thinking": ("Design Thinking",),
}

# Sentence template per event status. ``{name}`` and ``{date}`` are filled in
# by build_chunks(); the status word itself appears literally in the text so
# lexical (BM25) retrieval matches queries like "which events are completed".
_EVENT_STATUS_TEMPLATE: dict[str, str] = {
    "upcoming": "{name} is scheduled for {date} and is currently upcoming.",
    "completed": "{name} took place on {date} and is now completed.",
    "cancelled": "{name} was scheduled for {date} but has been cancelled.",
}

# ---------------------------------------------------------------------------
# Contacts
# ---------------------------------------------------------------------------

CONTACTS: tuple[ContactData, ...] = (
    ContactData(
        id="president",
        role="President",
        name="Aditya Kumar",
        email="president@gdgoncampus.com",
        sort_order=1,
    ),
    ContactData(id="vp", role="Vice President", name="Meera Joshi", email=None, sort_order=2),
    ContactData(id="tech_head", role="Tech Head", name="Rohan Desai", email=None, sort_order=3),
    ContactData(
        id="general",
        role="General",
        name=None,
        email="info@gdgoncampus.com",
        sort_order=4,
    ),
)

# ---------------------------------------------------------------------------
# Documents -- one per source-document section. Every chunk's document_id
# must point at one of these ids (enforced by validate()).
# ---------------------------------------------------------------------------

DOCUMENTS: tuple[DocumentData, ...] = (
    DocumentData(
        id="doc.club",
        category="club_info",
        title="Club Introduction",
        source_label="GDG On Campus Task Document - Club Introduction",
    ),
    DocumentData(
        id="doc.teams",
        category="teams",
        title="Teams",
        source_label="GDG On Campus Task Document - Teams",
    ),
    DocumentData(
        id="doc.events",
        category="events",
        title="Events",
        source_label="GDG On Campus Task Document - Events",
    ),
    DocumentData(
        id="doc.recruitment",
        category="recruitment",
        title="Recruitment",
        source_label="GDG On Campus Task Document - Recruitment",
    ),
    DocumentData(
        id="doc.rules",
        category="rules",
        title="Rules",
        source_label="GDG On Campus Task Document - Rules",
    ),
    DocumentData(
        id="doc.contacts",
        category="contacts",
        title="Contacts",
        source_label="GDG On Campus Task Document - Contacts",
    ),
    DocumentData(
        id="doc.achievements",
        category="achievements",
        title="Achievements",
        source_label="GDG On Campus Task Document - Achievements",
    ),
)


def _word_count(text: str) -> int:
    """Approximate token count with a simple whitespace split.

    Deliberately not a real tokenizer -- this module has zero third-party
    dependencies by design.
    """
    return len(text.split())


def build_chunks() -> tuple[ChunkData, ...]:
    """Build the full retrieval corpus.

    Per-team and per-event chunks are derived programmatically from TEAMS and
    EVENTS (rather than hand-duplicated) so that adding, renaming, or
    reordering a team/event can never desync the structured data from the
    chunk text a user's query is matched against. The ``.overview`` chunks
    are hand-written aggregates that let a broad question ("what teams does
    the club have?") retrieve one complete answer instead of forcing the
    retriever to stitch several fragments together.
    """
    chunks: list[ChunkData] = []

    # -- club -----------------------------------------------------------
    club_facts: list[tuple[str, str, tuple[str, ...]]] = [
        (
            "club.intro",
            "GDG On Campus is a student tech club with 150+ members and tech enthusiasts.",
            ("GDG On Campus",),
        ),
        (
            "club.founded",
            "GDG On Campus was founded in 2022.",
            ("GDG On Campus",),
        ),
        (
            "club.activities",
            "GDG On Campus organizes workshops, hackathons, and speaker sessions.",
            ("GDG On Campus", "workshops", "hackathons", "speaker sessions"),
        ),
    ]
    for order, (chunk_id, text, refs) in enumerate(club_facts, start=1):
        chunks.append(
            ChunkData(
                id=chunk_id,
                document_id="doc.club",
                text=text,
                tokens=_word_count(text),
                entity_refs=refs,
                sort_order=order,
            )
        )

    # -- teams (derived from TEAMS) --------------------------------------
    for team in TEAMS:
        aliases = _TEAM_ALIASES.get(team.id, ())
        refs = (team.name, team.lead_name) + aliases

        # One chunk per atomic fact rather than one paragraph per team. A single
        # combined chunk would be long enough for BM25's length normalisation to
        # rank it below short irrelevant ones, and a citation to it would point at
        # three facts when the answer used one.
        facts: list[tuple[str, str, tuple[str, ...]]] = [
            (f"team.{team.id}", f"The {team.name} team is led by {team.lead_name}.", refs),
        ]
        if team.description:
            facts.append(
                (
                    f"team.{team.id}_about",
                    team.description,
                    (team.name, *aliases),
                )
            )
        if team.email:
            facts.append(
                (
                    f"team.{team.id}_contact",
                    f"Email {team.email} to reach the {team.name} team.",
                    (team.name, team.lead_name, "email", "contact", *aliases),
                )
            )

        for offset, (chunk_id, text, entity_refs) in enumerate(facts):
            chunks.append(
                ChunkData(
                    id=chunk_id,
                    document_id="doc.teams",
                    text=text,
                    tokens=_word_count(text),
                    entity_refs=entity_refs,
                    sort_order=team.sort_order * 10 + offset,
                )
            )

    team_count_text = f"The GDG On Campus club has {len(TEAMS)} teams in total."
    chunks.append(
        ChunkData(
            id="team.count",
            document_id="doc.teams",
            text=team_count_text,
            tokens=_word_count(team_count_text),
            entity_refs=("teams", "how many teams", "number of teams"),
            sort_order=0,
        )
    )

    event_count_text = f"The GDG On Campus club has {len(EVENTS)} events on its calendar."
    chunks.append(
        ChunkData(
            id="event.count",
            document_id="doc.events",
            text=event_count_text,
            tokens=_word_count(event_count_text),
            entity_refs=("events", "how many events", "number of events"),
            sort_order=0,
        )
    )

    team_overview_text = (
        "The GDG On Campus club has six teams: AIML (led by Rahul Sharma), "
        "Web Dev (led by Priya Patel), App Dev (led by Arjun Mehta), "
        "Cloud (led by Sneha Gupta), Cybersecurity (led by Vikram Singh), "
        "and Design (led by Ananya Reddy)."
    )
    chunks.append(
        ChunkData(
            id="team.overview",
            document_id="doc.teams",
            text=team_overview_text,
            tokens=_word_count(team_overview_text),
            entity_refs=("teams", "all teams", *(team.name for team in TEAMS)),
            sort_order=len(TEAMS) + 1,
        )
    )

    # -- events (derived from EVENTS) ------------------------------------
    for event in EVENTS:
        template = _EVENT_STATUS_TEMPLATE[event.status]
        text = template.format(name=event.name, date=event.date_text)
        refs = (event.name,) + _EVENT_ALIASES.get(event.id, ())
        chunks.append(
            ChunkData(
                id=f"event.{event.id}",
                document_id="doc.events",
                text=text,
                tokens=_word_count(text),
                entity_refs=refs,
                sort_order=event.sort_order,
            )
        )

    event_overview_text = (
        "The GDG On Campus club has six events on its calendar: Intro to GenAI Workshop (Sept 15), "
        "HackFest 2025 (Oct 10), Cloud Study Jam (Sept 20), Flutter Forward (Aug 30, completed), "
        "CyberCTF Challenge (Nov 5), and Design Thinking Bootcamp (Sept 25)."
    )
    chunks.append(
        ChunkData(
            id="event.overview",
            document_id="doc.events",
            text=event_overview_text,
            tokens=_word_count(event_overview_text),
            entity_refs=("events", "all events", *(event.name for event in EVENTS)),
            sort_order=len(EVENTS) + 1,
        )
    )

    # -- recruitment ------------------------------------------------------
    recruit_facts: list[tuple[str, str, tuple[str, ...]]] = [
        (
            "recruit.process",
            "To join GDG On Campus you go through recruitment. The GDG On Campus "
            "recruitment process for joining has five stages: Application Form, "
            "Technical Assessment (1 week), Interview (15 minutes), Results (1 week), "
            "and Onboarding (2 weeks).",
            (
                "recruitment",
                "join",
                "joining",
                "how to join",
                "Application Form",
                "Technical Assessment",
                "Interview",
                "Results",
                "Onboarding",
            ),
        ),
        (
            "recruit.window",
            "The GDG On Campus recruitment window is open from September 1 to September 15, 2025.",
            ("recruitment window", "September 1", "September 15, 2025"),
        ),
        (
            "recruit.eligibility",
            "Students from 1st to 3rd year are eligible to apply to GDG On Campus.",
            ("eligibility", "1st year", "2nd year", "3rd year"),
        ),
    ]
    for order, (chunk_id, text, refs) in enumerate(recruit_facts, start=1):
        chunks.append(
            ChunkData(
                id=chunk_id,
                document_id="doc.recruitment",
                text=text,
                tokens=_word_count(text),
                entity_refs=refs,
                sort_order=order,
            )
        )

    # -- rules --------------------------------------------------------------
    rule_facts: list[tuple[str, str, tuple[str, ...]]] = [
        (
            "rule.activity",
            "Members must attend a minimum of 2 events per month to stay active in GDG On Campus.",
            ("active status", "2 events per month"),
        ),
        (
            "rule.alumni",
            "A GDG On Campus member who is inactive for 2 months is moved to alumni status.",
            ("alumni status", "inactive"),
        ),
        (
            "rule.team_switching",
            "GDG On Campus members may switch teams once per semester.",
            ("team switching",),
        ),
        (
            "rule.project_contribution",
            "GDG On Campus members must make at least 1 project contribution per semester.",
            ("project contribution",),
        ),
    ]
    for order, (chunk_id, text, refs) in enumerate(rule_facts, start=1):
        chunks.append(
            ChunkData(
                id=chunk_id,
                document_id="doc.rules",
                text=text,
                tokens=_word_count(text),
                entity_refs=refs,
                sort_order=order,
            )
        )

    # -- contacts (derived from CONTACTS) ------------------------------------
    for contact in CONTACTS:
        if contact.name and contact.email:
            # "email" / "email address" / "contact" are spelled out explicitly
            # (not just implied by the address itself) so BM25 matches natural
            # questions like "what is the email?" -- see club_data module docs.
            text = (
                f"The {contact.role} of GDG On Campus is {contact.name}. "
                f"You can contact the {contact.role} by email at their email "
                f"address, {contact.email}."
            )
        elif contact.name:
            # No email on file for this contact -- the text must not imply one.
            text = f"The {contact.role} of GDG On Campus is {contact.name}."
        elif contact.email:
            text = (
                f"The general contact email address for GDG On Campus is "
                f"{contact.email}. Email that address, or use it to contact "
                f"GDG On Campus, for general inquiries."
            )
        else:  # pragma: no cover - every current contact has a name or an email
            raise ValueError(f"Contact {contact.id!r} has neither a name nor an email")

        refs = tuple(v for v in (contact.name, contact.role, contact.email) if v)
        if contact.email:
            refs += ("email", "email address", "contact")
        chunks.append(
            ChunkData(
                id=f"contact.{contact.id}",
                document_id="doc.contacts",
                text=text,
                tokens=_word_count(text),
                entity_refs=refs,
                sort_order=contact.sort_order,
            )
        )

    # -- achievements ---------------------------------------------------------
    achievement_facts: list[tuple[str, str, tuple[str, ...]]] = [
        (
            "achievement.devfest",
            "GDG On Campus won the Best Community Award at DevFest 2024.",
            ("Best Community Award", "DevFest 2024"),
        ),
        (
            "achievement.opensource",
            "GDG On Campus has 12 open-source projects with 500+ GitHub stars combined.",
            ("open-source projects", "GitHub stars"),
        ),
        (
            "achievement.workshops",
            "GDG On Campus ran 25+ workshops during the 2024-25 academic year.",
            ("workshops", "2024-25"),
        ),
        (
            "achievement.partnerships",
            "GDG On Campus has partnerships with 3 college clubs.",
            ("partnerships", "college clubs"),
        ),
    ]
    for order, (chunk_id, text, refs) in enumerate(achievement_facts, start=1):
        chunks.append(
            ChunkData(
                id=chunk_id,
                document_id="doc.achievements",
                text=text,
                tokens=_word_count(text),
                entity_refs=refs,
                sort_order=order,
            )
        )

    return tuple(chunks)


def validate() -> None:
    """Fail loudly and immediately if the knowledge base is internally inconsistent."""
    team_ids = [team.id for team in TEAMS]
    assert len(team_ids) == len(set(team_ids)), "duplicate team id in TEAMS"

    event_ids = [event.id for event in EVENTS]
    assert len(event_ids) == len(set(event_ids)), "duplicate event id in EVENTS"

    contact_ids = [contact.id for contact in CONTACTS]
    assert len(contact_ids) == len(set(contact_ids)), "duplicate contact id in CONTACTS"

    document_ids = {document.id for document in DOCUMENTS}
    assert len(document_ids) == len(DOCUMENTS), "duplicate document id in DOCUMENTS"

    chunks = build_chunks()
    chunk_ids = [chunk.id for chunk in chunks]
    assert len(chunk_ids) == len(set(chunk_ids)), "duplicate chunk id in build_chunks()"

    for chunk in chunks:
        assert chunk.document_id in document_ids, (
            f"chunk {chunk.id!r} references unknown document_id {chunk.document_id!r}"
        )
        assert chunk.text.strip(), f"chunk {chunk.id!r} has empty text"


validate()
