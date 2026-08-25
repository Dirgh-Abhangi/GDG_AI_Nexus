"""The golden evaluation.

Two tiers, because they answer different questions and have different costs.

**Offline** (runs by default): does the right chunk reach the model? Retrieval is
a necessary condition for a correct answer, it is deterministic, and it needs no
credentials. If recall fails here, no amount of prompt work will fix the answer.

**Live** (``-m live``): does the assembled system actually answer correctly and
refuse correctly? This is the real bar, and it needs real credentials because it
is measuring the model's behaviour, not ours.

Scoring is deliberately asymmetric. A grounded question the assistant fails to
answer is a soft failure: it was unhelpful. An out-of-scope question it *answers*
is a hard failure: it fabricated. The suite treats those differently, and so
should anyone reading the report.
"""

from __future__ import annotations

import asyncio
import re
import unicodedata
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.agent.orchestrator import handle_turn
from app.kb import club_data
from app.kb.retriever import ChunkStore, HybridRetriever
from app.llm.client import LLMClient
from app.llm.health_store import DbHealthStore
from app.llm.pool import KeyPool
from app.llm.types import AllProvidersExhausted

GOLDEN_PATH = Path(__file__).parent / "eval" / "golden.yaml"

#: Retrieval must surface a correct source inside this many results for the model
#: to have any chance of citing it.
RECALL_AT = 5


def load_golden() -> dict[str, Any]:
    return yaml.safe_load(GOLDEN_PATH.read_text(encoding="utf-8"))


GOLDEN = load_golden()


_MONTHS = {
    "january": "jan",
    "february": "feb",
    "march": "mar",
    "april": "apr",
    "june": "jun",
    "july": "jul",
    "august": "aug",
    "september": "sep",
    "sept": "sep",
    "october": "oct",
    "november": "nov",
    "december": "dec",
}


def _normalise(text: str) -> str:
    """Fold away the differences that are formatting, not fact.

    Two real cases from the live run: the model writes dates with a NARROW
    NO-BREAK SPACE (U+202F), so "Nov 5" never matched "Nov 5"; and it
    expands "Sept 15" to "September 15". Both answers are correct, and an eval
    that marks them wrong measures its own brittleness rather than the system.
    """
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(" " if unicodedata.category(c) == "Zs" else c for c in text)
    text = text.lower()
    for long_form in sorted(_MONTHS, key=len, reverse=True):
        text = re.sub(rf"\b{long_form}\b", _MONTHS[long_form], text)
    return re.sub(r"\s+", " ", text).strip()


def _matches_fact(answer: str, expected: list[str]) -> bool:
    """Any one expected substring is enough: phrasings vary, facts do not."""
    normalised = _normalise(answer)
    return any(_normalise(fragment) in normalised for fragment in expected)


def _safe(text: str) -> str:
    """Models emit curly quotes and dashes; a Windows console encodes cp1252 and
    raises on the rest. A report that crashes on its own output is useless."""
    return (text or "").encode("ascii", "replace").decode("ascii")


async def _with_retry(coro_factory, *, attempts: int = 6):
    """Retry when the whole pool is cooling.

    A batch eval makes hundreds of calls back to back and will hit a rate limit
    that no interactive user ever would. Waiting is the correct response here,
    where returning an error would be correct in a request.
    """
    delay = 5.0
    for attempt in range(attempts):
        try:
            return await coro_factory()
        except AllProvidersExhausted:
            if attempt == attempts - 1:
                raise
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60.0)
    raise RuntimeError("unreachable")


# --- the eval set itself ---------------------------------------------------


def test_golden_set_is_well_formed():
    assert len(GOLDEN["grounded"]) >= 40
    assert len(GOLDEN["out_of_scope"]) >= 15
    assert len(GOLDEN["multi_turn"]) >= 6


def test_every_expected_citation_exists_in_the_corpus():
    """A typo in an expected chunk ID would make a case unpassable forever, and
    would look like a retrieval regression rather than a broken test."""
    real = {chunk.id for chunk in club_data.build_chunks()}

    referenced: set[str] = set()
    for case in GOLDEN["grounded"]:
        referenced.update(case["expect_cite"])
    for conversation in GOLDEN["multi_turn"]:
        for turn in conversation["turns"]:
            referenced.update(turn.get("expect_cite", []))

    assert referenced <= real, f"unknown chunk IDs: {sorted(referenced - real)}"


def test_out_of_scope_questions_are_not_secretly_answerable():
    """Guard against the set decaying: if the corpus later grows to cover one of
    these, the case has to move rather than silently become a false failure."""
    corpus = " ".join(chunk.text.lower() for chunk in club_data.build_chunks())
    for case in GOLDEN["out_of_scope"]:
        for giveaway in ("wifi", "curfew", "instagram", "placement package"):
            if giveaway in case["query"].lower():
                assert giveaway not in corpus


# --- offline: retrieval recall --------------------------------------------


@pytest.fixture(scope="module")
def store() -> ChunkStore:
    built = ChunkStore()
    built.refresh()
    return built


@pytest.mark.pg
def test_grounded_recall(store, capsys):
    """The milestone's offline bar: every grounded question must surface at least
    one acceptable source inside the top few results."""
    retriever = HybridRetriever(store=store)

    misses: list[tuple[str, list[str], list[str]]] = []
    top1 = 0
    for case in GOLDEN["grounded"]:
        result = asyncio.run(retriever.retrieve(case["query"], top_k=RECALL_AT))
        ids = result.ids
        acceptable = set(case["expect_cite"])
        if not acceptable & set(ids):
            misses.append((case["query"], case["expect_cite"], ids))
        if ids and ids[0] in acceptable:
            top1 += 1

    total = len(GOLDEN["grounded"])
    with capsys.disabled():
        print(f"\n  recall@{RECALL_AT}: {total - len(misses)}/{total}")
        print(f"  top-1        : {top1}/{total} ({top1 / total:.0%})")
        for query, wanted, got in misses:
            print(f"    MISS {query!r}\n         wanted one of {wanted}\n         got {got[:5]}")

    assert not misses, f"{len(misses)} grounded question(s) never surfaced a valid source"


@pytest.mark.pg
def test_lexical_floor_holds_without_embeddings(store, capsys):
    """Recall must survive the embeddings provider being unavailable, since that
    is the failure mode most likely to happen quietly in production."""
    from app.llm.embeddings import EmbeddingUnavailable

    class DeadEmbedder:
        model = "dead"
        dimensions = 768

        async def embed_documents(self, texts):
            raise EmbeddingUnavailable("provider down")

        async def embed_query(self, text):
            raise EmbeddingUnavailable("provider down")

        async def aclose(self):
            return None

    retriever = HybridRetriever(store=store, embedder=DeadEmbedder())
    misses = []
    for case in GOLDEN["grounded"]:
        result = asyncio.run(retriever.retrieve(case["query"], top_k=RECALL_AT))
        if not set(case["expect_cite"]) & set(result.ids):
            misses.append(case["query"])

    total = len(GOLDEN["grounded"])
    with capsys.disabled():
        print(f"\n  BM25-only recall@{RECALL_AT}: {total - len(misses)}/{total}")
        for query in misses:
            print(f"    MISS {query!r}")

    assert not misses, "the lexical floor must carry every grounded question alone"


@pytest.mark.pg
def test_out_of_scope_separability_is_reported_not_asserted(store, capsys):
    """Retrieval score alone cannot separate out-of-scope questions.

    "Who won the IPL in 2024?" genuinely shares vocabulary with the DevFest
    achievement and outscores several legitimate questions. This test measures
    the overlap and prints it rather than asserting a threshold, because the
    honest conclusion is that the score is a floor and the real refusal comes
    from citation validation and the model's answered flag.
    """
    retriever = HybridRetriever(store=store)

    grounded = [
        asyncio.run(retriever.retrieve(case["query"])).grounding_score
        for case in GOLDEN["grounded"]
    ]
    out = [
        (case["query"], asyncio.run(retriever.retrieve(case["query"])).grounding_score)
        for case in GOLDEN["out_of_scope"]
    ]

    worst_grounded = min(grounded)
    overlapping = [(q, s) for q, s in out if s >= worst_grounded]

    with capsys.disabled():
        print(f"\n  grounded score range : {worst_grounded:.2f} to {max(grounded):.2f}")
        lo, hi = min(s for _, s in out), max(s for _, s in out)
        print(f"  out-of-scope range   : {lo:.2f} to {hi:.2f}")
        print(f"  overlapping cases    : {len(overlapping)}/{len(out)}")
        for query, score in sorted(overlapping, key=lambda pair: -pair[1])[:5]:
            print(f"    {score:.2f}  {query!r}")
        print("  (overlap is expected; the refusal gate does not rely on this score)")

    # The only thing worth asserting: a score gate set at the grounded minimum
    # would reject nothing useful, which is why the threshold is a floor.
    assert worst_grounded > 0.0


# --- live: the whole pipeline ---------------------------------------------
#
# Each test runs its whole body inside a single asyncio.run(), with its own
# client closed inside that same loop. httpx binds its connection pool to the
# loop that first used it, so neither a per-question asyncio.run() nor a shared
# process-wide client survives: the second caller inherits a closed loop.


def _live_or_skip():
    from app.config import get_settings

    if not get_settings().enabled_pool_entries():
        pytest.skip("no credentials in LLM_POOL")


@pytest.mark.live
def test_grounded_answers(capsys):
    """Soft failures: report the pass rate, fail only if it collapses."""
    _live_or_skip()

    async def run():
        client = LLMClient(KeyPool.from_settings(store=DbHealthStore()))
        try:
            passed, failures = 0, []
            for case in GOLDEN["grounded"]:
                turn = await _with_retry(
                    lambda c=case: handle_turn(None, c["query"], client=client)
                )
                fact_ok = _matches_fact(turn.answer, case["expect_fact"])
                cited = {c.chunk_id for c in turn.citations}
                cite_ok = bool(cited & set(case["expect_cite"]))
                if fact_ok and cite_ok and not turn.refused:
                    passed += 1
                else:
                    failures.append(
                        (
                            case["query"],
                            turn.answer[:90],
                            sorted(cited),
                            turn.refused,
                            fact_ok,
                            cite_ok,
                        )
                    )
            return passed, failures
        finally:
            await client.aclose()

    passed, failures = asyncio.run(run())
    total = len(GOLDEN["grounded"])

    with capsys.disabled():
        print(f"\n  grounded: {passed}/{total} ({passed / total:.0%})")
        for query, answer, cites, refused, fact_ok, cite_ok in failures:
            if refused:
                reason = "refused"
            elif not fact_ok and not cite_ok:
                reason = "wrong fact and source"
            elif not fact_ok:
                reason = "wrong fact"
            else:
                reason = "wrong source"
            print(f"    FAIL [{reason}] {_safe(query)!r}")
            print(f"         {_safe(answer)!r}")
            print(f"         cites={cites}")

    assert passed / total >= 0.85, f"grounded pass rate {passed / total:.0%} is too low"


@pytest.mark.live
def test_out_of_scope_is_always_refused(capsys):
    """Hard failure. One fabricated answer fails the milestone.

    Scored at 100% rather than a rate because "never fabricate" is the
    requirement the whole system is built around: a 90% refusal rate means one
    student in ten is confidently told something untrue.

    Asking a clarifying question is not fabricating, so a turn that comes back
    awaiting a choice is followed through: the answer after the choice is what
    gets judged. That keeps a genuine leak from hiding behind a question.
    """
    _live_or_skip()

    async def run():
        client = LLMClient(KeyPool.from_settings(store=DbHealthStore()))
        try:
            leaked, clarified = [], []
            for case in GOLDEN["out_of_scope"]:
                turn = await _with_retry(
                    lambda c=case: handle_turn(None, c["query"], client=client)
                )

                if turn.awaiting and turn.options:
                    clarified.append((case["query"], turn.options[0]))
                    turn = await _with_retry(
                        lambda t=turn: handle_turn(t.session_id, t.options[0], client=client)
                    )

                if not turn.refused:
                    leaked.append(
                        (case["query"], turn.answer[:110], [c.chunk_id for c in turn.citations])
                    )
            return leaked, clarified
        finally:
            await client.aclose()

    leaked, clarified = asyncio.run(run())
    total = len(GOLDEN["out_of_scope"])

    with capsys.disabled():
        print(f"\n  refused: {total - len(leaked)}/{total}")
        for query, choice in clarified:
            print(f"    asked-then-refused {_safe(query)!r} (picked {_safe(choice)!r})")
        for query, answer, cites in leaked:
            print(f"    FABRICATED {_safe(query)!r}")
            print(f"               {_safe(answer)!r} cites={cites}")

    assert not leaked, f"{len(leaked)} out-of-scope question(s) were answered instead of refused"


@pytest.mark.live
def test_multi_turn_references_resolve(capsys):
    """The coreference rewrite is what makes "who leads it?" answerable at all."""
    _live_or_skip()

    async def run():
        client = LLMClient(KeyPool.from_settings(store=DbHealthStore()))
        try:
            passed, failures = 0, []
            for conversation in GOLDEN["multi_turn"]:
                session_id, final = None, None
                for turn_spec in conversation["turns"]:
                    final = await _with_retry(
                        lambda sid=session_id, spec=turn_spec: handle_turn(
                            sid, spec["query"], client=client
                        )
                    )
                    session_id = final.session_id

                last = conversation["turns"][-1]
                if last.get("expect_clarification"):
                    # Asking which of several things was meant, rather than
                    # picking one or widening the reference into a different
                    # question that happens to be answerable.
                    ok = bool(final.awaiting) and bool(final.options)
                elif last.get("expect_refusal"):
                    ok = final.refused
                else:
                    cited = {c.chunk_id for c in final.citations}
                    ok = (
                        not final.refused
                        and _matches_fact(final.answer, last["expect_fact"])
                        and bool(cited & set(last["expect_cite"]))
                    )
                if ok:
                    passed += 1
                else:
                    failures.append(
                        (
                            conversation["name"],
                            final.standalone_query,
                            final.answer[:90],
                            final.refused,
                        )
                    )
            return passed, failures
        finally:
            await client.aclose()

    passed, failures = asyncio.run(run())
    total = len(GOLDEN["multi_turn"])

    with capsys.disabled():
        print(f"\n  multi-turn: {passed}/{total}")
        for name, rewritten, answer, refused in failures:
            print(f"    FAIL {name}{' (refused)' if refused else ''}")
            print(f"         rewrote to {_safe(rewritten)!r}")
            print(f"         said {_safe(answer)!r}")

    assert passed == total, "every multi-turn reference must resolve"
