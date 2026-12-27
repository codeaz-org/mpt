#!/usr/bin/env python3
"""Regression tests for the autopilot flow.

No network, no API keys, no MoneyPrinterTurbo checkout: every external call is stubbed.
The point is to prove the wiring still holds -- that a run reaches MPT with the right
arguments, that each failing dependency degrades instead of killing the run, and that
DRY_RUN never uploads.

Run: python3 test_pipeline.py
"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

os.environ.pop("DRY_RUN", None)

import autopilot  # noqa: E402
import buffer  # noqa: E402
import critic  # noqa: F401,E402
import explainer_queue  # noqa: E402
import questions  # noqa: E402
import llm  # noqa: E402
import repos  # noqa: E402
import rescue  # noqa: E402
import remotion_render  # noqa: E402
import research  # noqa: E402

# The repo's own waiting videos must not leak into the tests.
explainer_queue.QUEUE_DIR = Path(tempfile.mkdtemp()) / "explainers"

SCRIPT = ("Two waiters just sold the same table twice. Picture a Friday night restaurant "
          "with one table left and a paper reservation book. Each waiter is a thread. The "
          "last table is the shared resource. The book is your database row. A lock is the "
          "rule that only one waiter touches it. Skip it and two customers are charged for "
          "one seat, which is a duplicate payment under load. Lock the row.")

NICHE = {
    "id": "codeaz", "name": "CodeAZ", "voice": "en-GB-RyanNeural-Male",
    "topic_prompt": "topics", "hashtags": "#programming #coding",
    "youtube_tags": ["programming"], "videos_per_run": 1, "video_mode": "stock",
}


class Response:
    def __init__(self, status=200, payload=None, text="{}"):
        self.status_code, self._payload, self.text = status, payload or {}, text
        self.ok = status < 400
        self.headers = {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if not self.ok:
            import requests
            raise requests.HTTPError(f"{self.status_code}", response=self)


def chat_payload(content):
    return {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}


class LlmClientTest(unittest.TestCase):
    def test_reasoning_model_null_content_grows_budget(self):
        """gpt-oss returns content: null when reasoning eats the token budget."""
        budgets = []

        def post(url, **kw):
            budgets.append(kw["json"]["max_tokens"])
            if len(budgets) < 3:
                return Response(200, {"choices": [{"finish_reason": "length", "message": {
                    "content": None, "reasoning_content": "thinking"}}]})
            return Response(200, chat_payload("done"))

        with mock.patch.object(llm.requests, "post", post), mock.patch.object(llm.time, "sleep"):
            self.assertEqual(llm.nim_chat("s", "u"), "done")
        self.assertEqual(budgets, [512, 2048, 8000])

    def test_timeout_is_retried(self):
        import requests
        calls = []

        def post(url, **kw):
            calls.append(1)
            if len(calls) < 2:
                raise requests.Timeout("read timed out")
            return Response(200, chat_payload("recovered"))

        with mock.patch.object(llm.requests, "post", post), mock.patch.object(llm.time, "sleep"):
            self.assertEqual(llm.nim_chat("s", "u"), "recovered")

    def test_json_helper_survives_prose_around_the_object(self):
        payload = chat_payload('Sure, here you go:\n```json\n{"topic": "x"}\n```')
        with mock.patch.object(llm.requests, "post", lambda *a, **k: Response(200, payload)):
            self.assertEqual(llm.nim_json("s", "u"), {"topic": "x"})


class ScriptQualityTest(unittest.TestCase):
    def test_drift_terms_are_per_niche(self):
        """A finance script must not be judged against programming vocabulary."""
        finance = {"id": "moneymech", "drift_terms": ["crypto", "day trading", "get rich"]}
        hype = ("Your savings account is like a bucket. Put crypto in it and day trading "
                "will get rich fast, guaranteed.")
        self.assertTrue(autopilot._drift_terms(hype, "Compound interest", finance))
        # the programming list must not fire on a finance topic
        threads = "Each teller is a thread holding a lock on the shared resource."
        self.assertEqual(autopilot._drift_terms(threads, "Compound interest", finance), [])

    def test_dormant_niche_is_skipped_not_failed(self):
        """A configured niche whose channel does not exist yet must not fail the run."""
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(autopilot.niche_is_ready({"id": "moneymech"}))
        with mock.patch.dict(os.environ, {"YT_REFRESH_TOKEN_MONEYMECH": "1//real"}):
            self.assertTrue(autopilot.niche_is_ready({"id": "moneymech"}))
        with mock.patch.dict(os.environ, {"YT_REFRESH_TOKEN_MONEYMECH": "xxxx"}):
            self.assertFalse(autopilot.niche_is_ready({"id": "moneymech"}))

    def test_every_configured_niche_has_the_required_fields(self):
        niches = json.loads((Path(__file__).parent / "niches.json").read_text())["niches"]
        for n in niches:
            self.assertIn("id", n)
            self.assertIn("name", n)
            self.assertIn("hashtags", n)
            if n.get("content_type") == "images":
                for field in ("images_per_video", "min_images", "captions", "ai_disclosure"):
                    self.assertIn(field, n, f"{n['id']} is missing {field}")
                continue
            for field in ("voice", "video_mode"):
                self.assertIn(field, n, f"{n.get('id')} is missing {field}")
            # A niche must tell the model what to write about. The original
            # `topic_prompt` was split into `select_prompt` + `script_prompt` when
            # topics started coming from harvested questions instead of a single
            # invent-a-topic call; either shape is accepted.
            self.assertTrue(
                n.get("topic_prompt") or (n.get("select_prompt") and n.get("script_prompt")),
                f"{n.get('id')} is missing topic_prompt (or select_prompt + script_prompt)")
            self.assertTrue(n["voice"].endswith(("-Male", "-Female")),
                            f"{n['id']} voice must carry the gender suffix MPT expects")
            self.assertIn("Neural", n["voice"], f"{n['id']} voice must be a real edge-tts id")

    def test_offtopic_concurrency_terms_are_rejected(self):
        drifted = ("A drive-thru is like a program. The cashier is the main thread and the "
                   "menu board is the API. The last car is the shared resource, which causes "
                   "a deadlock under load, and that is a race condition you must lock.")
        terms = autopilot._drift_terms(drifted, "Loops explained like a coffee shop drive-thru")
        self.assertGreater(len(terms), autopilot.MAX_DRIFT, f"drift not detected: {terms}")

    def test_concurrency_terms_allowed_when_topic_is_concurrency(self):
        self.assertEqual(
            autopilot._drift_terms(SCRIPT, "Race conditions, explained by two waiters"), [])

    def _approve(self):
        return mock.patch.object(critic, "review",
                                 lambda *a, **k: ("publish", {"hook": 9}, [], ""))

    def test_regenerates_until_on_topic(self):
        bad = ("A drive-thru is like a program. The cashier is the main thread. The menu is "
               "the API. The last car is the shared resource and causes a deadlock. " * 3)
        good = ("A drive-thru is like a loop. Each car is an iteration. The lane is the "
                "condition. The window is the loop body. Miss the exit and it is an infinite "
                "loop, so the queue never clears and orders stall. Loops repeat until done. " * 4)
        replies = [bad, bad, good]
        with mock.patch.object(autopilot, "nim_chat", lambda *a, **k: replies.pop(0)), \
             self._approve():
            out = autopilot.generate_script("Loops explained like a drive-thru", NICHE)
        self.assertIn("iteration", out)
        self.assertEqual(autopilot._drift_terms(out, "Loops explained like a drive-thru"), [])

    def test_thinking_block_never_reaches_narration(self):
        cleaned = autopilot._clean_script("<think>plan: map waiter to thread</think>Each waiter is a thread.")
        self.assertNotIn("plan", cleaned)
        self.assertTrue(cleaned.startswith("Each waiter"))


USED_TOPICS = [
    "Loops explained like a coffee shop drive-thru",
    "Functions like a recipe book",
    "Variables like labeled kitchen jars",
    "Garbage collection explained by city recycling trucks on scheduled routes",
    "Deadlocks explained by two cars stuck on intersecting one-way bridges",
    "Why lazy functions stay idle, explained by a restaurant's order ticket system",
]


class TopicNoveltyTest(unittest.TestCase):
    """A researched topic once slipped through that was the same video as an earlier one
    in different words. Exact-match checking cannot see that."""

    def test_reworded_repeats_are_caught(self):
        for topic in [
            # the real regression: 77% identical phrasing to the lazy-functions video
            "Why your async function stalls, explained by a restaurant reservation system",
            "Loops explained like a coffee shop drive thru",       # punctuation only
            "Functions explained like a recipe book",              # one word added
            "Garbage collection, explained by recycling trucks on their routes",
        ]:
            clash, why = autopilot.too_similar(topic, USED_TOPICS)
            self.assertIsNotNone(clash, f"missed repeat: {topic}")

    def test_same_concept_with_a_new_analogy_is_still_a_repeat(self):
        for topic in [
            "Loops explained like a subway turnstile queue",
            "Garbage collection, explained by a hotel housekeeping rota",
            "Deadlocks, explained by two people in a narrow doorway",
        ]:
            clash, why = autopilot.too_similar(topic, USED_TOPICS)
            self.assertIsNotNone(clash, f"swapping the analogy is not a new video: {topic}")
            self.assertIn("concept", why)

    def test_genuinely_new_topics_pass(self):
        for topic in [
            "Database indexes, explained like a library card catalogue",
            "Cache invalidation, explained by a stale specials board",
            "Hash collisions, explained by two guests with the same locker key",
            "Why your API rate limits, explained by a nightclub door policy",
            "Type inference, explained like a librarian's catalog system",
            "Event bubbling, explained by a postal mail sorting office",
        ]:
            clash, why = autopilot.too_similar(topic, USED_TOPICS)
            self.assertIsNone(clash, f"false positive: {topic} vs {clash} ({why})")

    def test_topic_must_come_from_a_harvested_question(self):
        """Ideas come from humans: with no questions available the run stops rather than
        letting the model invent a subject."""
        niche = {**NICHE, "subreddits": ["learnprogramming"]}
        with mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(questions, "harvest", lambda n: []):
            with self.assertRaises(RuntimeError) as ctx:
                autopilot.pick_topic(niche, USED_TOPICS)
        self.assertIn("no unanswered questions", str(ctx.exception))

    def test_already_answered_questions_are_filtered(self):
        harvested = [
            {"id": "reddit:1", "title": "Why does my loop run forever?", "score": 9,
             "num_comments": 4, "url": "u1"},
            {"id": "reddit:2", "title": "How does a hash map find a key so fast?",
             "score": 12, "num_comments": 6, "url": "u2"},
        ]
        left = questions.unused(harvested, {"reddit:1"}, [], autopilot.too_similar)
        self.assertEqual([q["id"] for q in left], ["reddit:2"])

    def test_question_matching_an_existing_video_is_filtered(self):
        harvested = [{"id": "reddit:9", "title": "Functions like a recipe book",
                      "score": 9, "num_comments": 4, "url": "u"}]
        self.assertEqual(questions.unused(harvested, set(), USED_TOPICS,
                                          autopilot.too_similar), [])


class HookTest(unittest.TestCase):
    """The topic is itself a question, so the model kept opening by restating it. The
    critic scored that 6 forever without ever forcing a rewrite."""

    def test_weak_openers_are_caught(self):
        for opener in [
            "When normalizing RGB values, should you divide by 255 or 256?",
            "Have you ever wondered how a hash map works? It uses buckets.",
            "In this video we look at loops.",
            "Did you know your cache can lie?",
            "Let's talk about closures.",
            # hedged abstractions: statements that promise nothing
            "Using the wrong divisor can lead to inaccurate color representation.",
            "Choosing the right divisor is important for color accuracy.",
            "Race conditions can be tricky to debug.",
        ]:
            self.assertIsNotNone(autopilot.weak_hook(opener), opener)

    def test_real_hooks_pass(self):
        for opener in [
            "Divide by 256 and every colour in your app shifts one shade dark.",
            "Two waiters just sold the same table twice.",
            "Your cache is lying to you right now, and the fix is one line.",
            "Your loop never exits because the counter resets on every pass.",
        ]:
            self.assertIsNone(autopilot.weak_hook(opener), opener)

    def test_weak_opener_is_repaired_by_the_dedicated_hook_call(self):
        """One call cannot answer the question, map the analogy, stay accurate and land a
        hook -- the hook is what it drops. So the hook gets its own call."""
        sent = []

        def chat(system, user, **kw):
            sent.append(system)
            if "opening line" in system:
                return "Divide by 256 and every colour comes out one shade dark."
            return "Should you divide by 255 or 256? " + "word " * 120

        with mock.patch.object(autopilot, "nim_chat", chat), \
             mock.patch.object(critic, "review",
                               lambda *a, **k: ("publish", {"hook": 9}, [], "")):
            out = autopilot.generate_script("Divide RGB by 255 or 256?", NICHE)
        self.assertTrue(out.startswith("Divide by 256"), f"opener not replaced: {out[:60]}")
        self.assertIsNone(autopilot.weak_hook(out))
        self.assertTrue(any("opening line" in x for x in sent), "hook call never happened")

    def test_hook_rewrite_keeps_the_body_intact(self):
        script = "Should you divide by 255 or 256? The ruler has 256 marks. Divide by 255."
        with mock.patch.object(autopilot, "nim_chat",
                               lambda *a, **k: "Every colour comes out one shade dark."):
            out = autopilot._rewrite_hook(script, "topic")
        self.assertTrue(out.startswith("Every colour comes out one shade dark."))
        self.assertIn("The ruler has 256 marks.", out)

    def test_hook_rewrite_gives_up_rather_than_ruining_the_script(self):
        script = "Should you divide by 255 or 256? The ruler has 256 marks."
        with mock.patch.object(autopilot, "nim_chat", lambda *a, **k: "Have you ever wondered?"):
            out = autopilot._rewrite_hook(script, "topic", attempts=2)
        self.assertEqual(out, script, "a bad candidate must not replace the opener")


class CriticTest(unittest.TestCase):
    """A model asked to write and approve its own work approves nearly everything, so the
    critic is a separate call that can send a script back."""

    def test_low_score_forces_a_revision_even_if_the_verdict_says_publish(self):
        payload = {"scores": {"hook": 3, "accuracy": 9}, "verdict": "publish",
                   "problems": ["generic opener"], "fix": "Open with the failure."}
        with mock.patch.object(critic, "nim_json", lambda *a, **k: payload):
            verdict, scores, problems, fix = critic.review("t", "s")
        self.assertEqual(verdict, "revise")

    def test_loop_stops_as_soon_as_it_passes(self):
        drafts = []

        def write(feedback):
            drafts.append(feedback)
            return "draft " + str(len(drafts))

        verdicts = [("revise", {"hook": 4}, ["weak hook"], "open with the failure"),
                    ("publish", {"hook": 9}, [], "")]
        with mock.patch.object(critic, "review", lambda *a, **k: verdicts.pop(0)):
            script, verdict, scores = critic.refine("topic", write)
        self.assertEqual(verdict, "publish")
        self.assertEqual(len(drafts), 2)
        self.assertEqual(drafts[0], None, "first draft gets no feedback")
        self.assertIn("open with the failure", drafts[1], "the fix must reach the writer")

    def test_never_passing_returns_the_best_attempt_flagged_as_revise(self):
        with mock.patch.object(critic, "review",
                               lambda *a, **k: ("revise", {"hook": 4}, [], "sharper")):
            script, verdict, scores = critic.refine("topic", lambda f: "draft", rounds=2)
        self.assertEqual(verdict, "revise")

    def test_a_failing_critic_cannot_approve(self):
        with mock.patch.object(critic, "nim_json", mock.Mock(side_effect=RuntimeError("down"))):
            verdict, scores, problems, fix = critic.review("t", "s")
        self.assertEqual(verdict, "revise")

    def test_script_that_never_passes_is_not_published(self):
        with mock.patch.object(autopilot, "nim_chat", lambda *a, **k: "word " * 120), \
             mock.patch.object(critic, "review",
                               lambda *a, **k: ("revise", {"hook": 3}, ["weak"], "fix it")):
            with self.assertRaises(RuntimeError) as ctx:
                autopilot.generate_script("topic", NICHE)
        self.assertIn("never passed review", str(ctx.exception))


class QuestionHarvestTest(unittest.TestCase):
    def test_only_real_questions_survive(self):
        keep = [{"title": "Why does my loop run forever?"},
                {"title": "How does a hash map find a key so fast"},
                {"title": "Can someone explain closures"}]
        drop = [{"title": "Show HN: my new database"},
                {"title": "What laptop should I buy for coding"},   # off-topic shape
                {"title": "Rust 2.0 released"},
                {"title": "Should I quit my job to learn programming"}]
        for q in keep:
            self.assertTrue(questions.looks_like_a_question(q), q["title"])
        for q in drop:
            self.assertFalse(questions.looks_like_a_question(q), q["title"])

    def test_low_engagement_questions_are_dropped(self):
        posts = [{"title": "Why does my loop run forever?", "score": 0, "num_comments": 0,
                  "id": "a"},
                 {"title": "How does a hash map work?", "score": 5, "num_comments": 4,
                  "id": "b"}]
        with mock.patch.object(questions.research, "fetch_subreddit", lambda *a, **k: posts), \
             mock.patch.object(questions.research, "fetch_ask_hn", lambda *a, **k: []):
            got = questions.harvest({"id": "x", "subreddits": ["s"]})
        self.assertEqual([q["id"] for q in got], ["b"])

    def test_selection_must_come_from_the_shortlist(self):
        qs = [{"title": "Why does my loop run forever?", "url": "u", "id": "a"}]
        with mock.patch.object(questions, "nim_json",
                               lambda *a, **k: {"index": 7, "topic": "Something"}):
            with self.assertRaises(RuntimeError):
                questions.choose({"name": "n"}, qs)


class ResearchTest(unittest.TestCase):
    def test_arctic_shift_parses_and_filters(self):
        payload = {"data": [
            {"title": "Real post", "selftext": "body", "score": 42, "num_comments": 7},
            {"title": "Pinned", "selftext": "", "score": 10, "num_comments": 1, "stickied": True},
            {"title": "", "selftext": "", "score": 5, "num_comments": 0},
        ]}
        with mock.patch.object(research, "_get", lambda *a, **k: Response(200, payload)):
            posts = research.fetch_subreddit_arctic("learnprogramming")
        self.assertEqual([p["title"] for p in posts], ["Real post"])

    def test_all_sources_down_raises_so_caller_can_fall_back(self):
        niche = {"id": "codeaz", "name": "CodeAZ", "subreddits": ["x"], "hn_queries": [""],
                 "stackexchange_tags": ["python"]}
        boom = mock.Mock(side_effect=RuntimeError("down"))
        with mock.patch.object(research, "fetch_subreddit", boom), \
             mock.patch.object(research, "fetch_hn", boom), \
             mock.patch.object(research, "fetch_stackexchange", boom), \
             mock.patch.object(research.time, "sleep"):
            with self.assertRaises(RuntimeError):
                research.research_topic(niche, [])


def _item(full_name, stars, created_at):
    """A raw GitHub Search API row, as _normalise expects to receive one."""
    return {
        "full_name": full_name, "name": full_name.split("/")[-1],
        "owner": {"login": full_name.split("/")[0]},
        "description": "A self-hosted tool that replaces a paid subscription for small teams.",
        "html_url": f"https://github.com/{full_name}", "stargazers_count": stars,
        "created_at": created_at, "language": "Go", "topics": [],
    }


def repo(full_name="acme/thing", desc=None, stars=1200, age_days=30, **kw):
    """A normalised repo record as repos._normalise would produce one."""
    r = {
        "full_name": full_name, "name": full_name.split("/")[-1],
        "owner": full_name.split("/")[0],
        "description": desc if desc is not None else
        "Self-hosted invoicing app that sends, tracks and reconciles client invoices.",
        "url": f"https://github.com/{full_name}", "stars": stars,
        "language": "TypeScript", "topics": ["self-hosted", "invoicing"],
        "license": "MIT", "created_at": "2026-08-01T00:00:00Z",
        "pushed_at": "2026-09-01T00:00:00Z", "archived": False, "fork": False,
        "age_days": float(age_days), "stars_per_day": stars / age_days,
        "kind": "rising",
    }
    r.update(kw)
    return r


class StarRisingSourceTest(unittest.TestCase):
    """Star Rising sources videos from trending repos instead of from questions."""

    def test_repos_without_a_usable_description_are_dropped(self):
        self.assertTrue(repos.usable_description(repo()))
        self.assertFalse(repos.usable_description(repo(desc="")))
        self.assertFalse(repos.usable_description(repo(desc="A tool.")))
        self.assertFalse(repos.usable_description(repo(desc="https://example.com/docs/here/now")))
        # Non-Latin descriptions are good software and unnarratable in an English voice.
        self.assertFalse(repos.usable_description(
            repo(desc="一个用于管理发票的自托管应用程序，支持多种货币和自动对账功能")))

    def test_reading_material_is_not_a_product_video(self):
        self.assertTrue(repos.is_runnable_shape(repo()))
        for junk in ("Awesome self-hosted apps",
                     "A curated list of automation tools",
                     "Roadmap to becoming a backend developer",
                     "My dotfiles",
                     "System design interview questions"):
            self.assertFalse(repos.is_runnable_shape(repo(desc=junk)), junk)

    def test_velocity_ranks_ahead_of_raw_star_count(self):
        """A repo that took four years to reach 5,000 stars is not news."""
        payload = {"items": [
            {"full_name": "old/famous", "name": "famous", "owner": {"login": "old"},
             "description": "A self-hosted analytics dashboard for small business sites.",
             "stargazers_count": 5000, "created_at": "2022-01-01T00:00:00Z",
             "html_url": "u", "topics": [], "language": "Go"},
            {"full_name": "new/rising", "name": "rising", "owner": {"login": "new"},
             "description": "A self-hosted booking system that replaces per-seat scheduling apps.",
             "stargazers_count": 900, "created_at": "2026-08-25T00:00:00Z",
             "html_url": "u", "topics": [], "language": "Python"},
        ]}
        with mock.patch.object(repos, "_api_get", lambda *a, **k: payload), \
             mock.patch.object(repos.time, "sleep"):
            got = repos.fetch_candidates({"id": "codeaz", "star_rising": {"queries": [""]}})
        self.assertEqual([r["full_name"] for r in got], ["new/rising", "old/famous"])

    def test_each_query_is_represented_in_the_shortlist(self):
        """A global velocity sort hands all twenty rows to whatever is going viral
        that week; the niche's own queries have to survive into the shortlist."""
        payloads = {
            "": {"items": [_item(f"viral/hype{i}", 9000, "2026-09-01T00:00:00Z")
                           for i in range(5)]},
            "topic:self-hosted": {"items": [_item("small/selfhosted", 400,
                                                  "2026-08-01T00:00:00Z")]},
        }
        calls = []

        def fake_api(params, **kw):
            calls.append(params["q"])
            extra = params["q"].split("stars:>=300")[-1].strip()
            return payloads[extra]

        with mock.patch.object(repos, "_api_get", fake_api), \
             mock.patch.object(repos.time, "sleep"):
            got = repos.fetch_candidates(
                {"id": "codeaz", "star_rising": {"queries": ["", "topic:self-hosted"]}})
        names = [r["full_name"] for r in got]
        self.assertEqual(names[1], "small/selfhosted",
                         "the second slot belongs to the second query, not to rank 2 of the first")
        self.assertEqual(len(calls), 2)

    def test_already_covered_repos_are_never_covered_twice(self):
        candidates = [repo("acme/thing"), repo("other/tool")]
        fresh = repos.unused(candidates, {"ACME/Thing"})   # GitHub is case-insensitive
        self.assertEqual([r["full_name"] for r in fresh], ["other/tool"])

    def test_the_exclude_list_keeps_a_project_out_for_good(self):
        """Repo dedupe only fires after something publishes; a project the channel
        is sick of has to be blockable before it ever does."""
        candidates = [repo("n8n-io/n8n"), repo("other/tool")]
        fresh = repos.unused(candidates, set(), exclude=["n8n"])
        self.assertEqual([r["full_name"] for r in fresh], ["other/tool"])

    def test_recently_covered_subjects_reach_the_gate(self):
        """Three different projects can each be sold as 'the free Zapier'."""
        seen = {}
        with mock.patch.object(repos, "nim_json",
                               lambda system, user, **kw:
                               seen.setdefault("system", system) and {} or
                               {"index": 0, "topic": "A topic", "replaces": ""}):
            repos.choose({"name": "CodeAZ"}, [repo()],
                         recent=["acme/old (replaced Zapier)"])
        self.assertIn("RECENTLY COVERED", seen["system"])
        self.assertIn("replaced Zapier", seen["system"])

    def test_the_shortlist_rotates_so_one_giant_cannot_camp_row_one(self):
        """Sorted by stars, the biggest established repo is row 1 every run until
        it publishes -- which a dry run never does."""
        candidates = [repo(f"owner/r{i}", stars=100000 - i) for i in range(40)]
        firsts = set()
        for _ in range(12):
            seen = {}
            with mock.patch.object(repos, "nim_json",
                                   lambda system, user, **kw:
                                   seen.setdefault("user", user) and {} or
                                   {"index": 0, "topic": "t", "replaces": ""}):
                repos.choose({"name": "n"}, candidates)
            firsts.add(seen["user"].splitlines()[3])
        self.assertGreater(len(firsts), 1, "the same repo led every shortlist")

    def test_a_shortlist_with_nothing_worth_covering_raises(self):
        """-1 means the gate rejected every candidate; that must fall back, not publish."""
        with mock.patch.object(repos, "nim_json",
                               lambda *a, **k: {"index": -1, "why": "all research code"}):
            with self.assertRaises(RuntimeError):
                repos.choose({"name": "CodeAZ"}, [repo()])

    def test_selection_must_come_from_the_shortlist(self):
        with mock.patch.object(repos, "nim_json",
                               lambda *a, **k: {"index": 9, "topic": "Something"}):
            with self.assertRaises(RuntimeError):
                repos.choose({"name": "CodeAZ"}, [repo()])

    def test_posted_repos_reads_both_the_pick_log_and_the_uploads(self):
        state = {"repos": {"codeaz": ["a/one"]},
                 "uploads": [{"niche": "codeaz", "repo": "b/two"},
                             {"niche": "other", "repo": "c/three"}]}
        self.assertEqual(autopilot.posted_repos(state, "codeaz"), {"a/one", "b/two"})


class StarRisingAlternationTest(unittest.TestCase):
    NICHE = {"id": "codeaz", "star_rising": {"enabled": True, "every_other_run": True}}

    def test_disabled_niche_never_takes_the_repo_path(self):
        self.assertFalse(autopilot.star_rising_turn({"id": "codeaz"}, {}))
        self.assertFalse(autopilot.star_rising_turn(
            {"id": "codeaz", "star_rising": {"enabled": False}}, {}))

    def test_runs_alternate_with_the_question_pipeline(self):
        state = {}
        self.assertTrue(autopilot.star_rising_turn(self.NICHE, state))
        autopilot._record_mode(state, "codeaz", "star_rising")
        self.assertFalse(autopilot.star_rising_turn(self.NICHE, state))
        autopilot._record_mode(state, "codeaz", "question")
        self.assertTrue(autopilot.star_rising_turn(self.NICHE, state))

    def test_every_other_run_off_means_every_run(self):
        niche = {"id": "codeaz", "star_rising": {"enabled": True, "every_other_run": False}}
        state = {"modes": {"codeaz": ["star_rising"]}}
        self.assertTrue(autopilot.star_rising_turn(niche, state))


class StarRisingRenderTest(unittest.TestCase):
    def test_api_numbers_win_over_anything_the_model_extracted(self):
        """The star count on screen is GitHub's, never a rounded narration figure."""
        props = autopilot._repo_props(repo(stars=4210, age_days=30))
        self.assertEqual(props["repo"], "acme/thing")
        self.assertEqual(props["stars"], "4.2k")
        self.assertIn("TypeScript", props["starsNote"])
        self.assertIn("MIT", props["starsNote"])

    def test_extracted_tagline_beats_the_raw_description(self):
        captured = {}

        def fake_render(topic, niche, script, **kw):
            captured.update(kw)
            return "/tmp/v.mp4", "StarRising"

        module = mock.Mock(render=fake_render)
        with mock.patch.dict(sys.modules, {"remotion_render": module}), \
             mock.patch.object(autopilot, "check_rendered_video", lambda *a: None):
            autopilot.render_video(
                "topic", {"id": "codeaz", "video_mode": "remotion"}, "script",
                force_archetype="StarRising",
                base_props=autopilot._repo_props(repo()),
                fallback_props=autopilot._repo_fallback_props(repo()))
        self.assertEqual(captured["force_archetype"], "StarRising")
        self.assertEqual(captured["base_props"]["repo"], "acme/thing")
        # the raw description is a fallback, so a script-derived tagline wins
        self.assertIn("tagline", captured["fallback_props"])
        self.assertNotIn("tagline", captured["base_props"])

    def test_merge_precedence_api_over_script_over_source_text(self):
        import remotion_render
        merged = remotion_render.merge_props(
            {"tagline": "A tight line the writer produced.", "stars": "about 4,000",
             "replaces": ""},
            base_props={"repo": "acme/thing", "stars": "4.2k"},
            fallback_props={"tagline": "The raw GitHub description.",
                            "replaces": "A per-seat subscription"})
        # API value replaces the model's rounded one
        self.assertEqual(merged["stars"], "4.2k")
        self.assertEqual(merged["repo"], "acme/thing")
        # a script-derived line survives; an empty one gets the source text
        self.assertEqual(merged["tagline"], "A tight line the writer produced.")
        self.assertEqual(merged["replaces"], "A per-seat subscription")

    def test_merged_values_are_capped_to_their_on_screen_slot(self):
        import remotion_render
        merged = remotion_render.merge_props(
            {}, fallback_props={"tagline": "word " * 60})
        self.assertLessEqual(len(merged["tagline"]),
                             remotion_render._FIELD_CAPS["tagline"])

    def test_star_rising_is_hidden_from_the_classifier(self):
        """It is chosen by where the topic came from, not by how the script reads --
        a cost teardown must never be rendered with repo props it does not have."""
        import remotion_render
        self.assertIn("StarRising", remotion_render.ARCHETYPES)
        self.assertNotIn("StarRising", remotion_render._ARCH_DESCRIPTIONS)
        self.assertEqual(remotion_render.ARCHETYPE_TAGS["StarRising"], "RISING")

    def test_the_repo_is_credited_in_the_description(self):
        with mock.patch.object(autopilot, "nim_chat",
                               lambda *a, **k: '{"title": "T", "description": "D"}'):
            meta = autopilot.make_metadata("topic", NICHE, repo=repo())
        self.assertIn("https://github.com/acme/thing", meta["description"])


class StarRisingHookTest(unittest.TestCase):
    """Star Rising inverts the channel's hook rule: the segment sells "you can
    have this free", and the question is what makes a viewer stay for the answer."""

    def test_a_question_is_required_not_rejected(self):
        q = "Did you know there is a free Notion you can host yourself? It does X."
        self.assertIsNone(autopilot.weak_hook(q, style="question"))
        # the same opener still fails everywhere else
        self.assertIsNotNone(autopilot.weak_hook(q))

    def test_the_flat_opener_that_shipped_in_the_first_draft_is_caught(self):
        flat = "The project is firecrawl/anydoc. It converts documents."
        self.assertIsNotNone(autopilot.weak_hook(flat, style="question"))
        # ...and it slipped past the statement style, which is why it shipped
        self.assertIsNone(autopilot.weak_hook(flat))

    def test_statement_openers_are_still_the_default_everywhere_else(self):
        statement = "Zapier just charged you $29 to run 100 tasks. Here is why."
        self.assertIsNone(autopilot.weak_hook(statement))
        self.assertIsNotNone(autopilot.weak_hook(statement, style="question"))

    def test_the_rewrite_asks_for_a_question_and_keeps_the_body(self):
        script = "The project is acme/thing. It converts files. It costs nothing."
        with mock.patch.object(autopilot, "nim_chat",
                               lambda system, user, **kw:
                               "Did you know you can convert any PDF for free?"
                               if "FREE" in system else "A flat statement."):
            fixed = autopilot._rewrite_hook(script, "topic", style="question")
        self.assertTrue(fixed.startswith("Did you know"))
        self.assertIn("It converts files.", fixed)


class StarRisingMetadataTest(unittest.TestCase):
    def test_the_description_never_claims_someone_elses_project(self):
        """The first dry run described firecrawl's project as "our open-source tool"."""
        seen = {}
        with mock.patch.object(autopilot, "nim_chat",
                               lambda system, user, **kw:
                               seen.setdefault("system", system) and "" or
                               '{"title": "T", "description": "D"}'):
            autopilot.make_metadata("topic", NICHE, repo=repo())
        self.assertIn("did NOT build", seen["system"])
        self.assertIn("acme/thing", seen["system"])

    def test_ordinary_videos_get_no_credit_line(self):
        seen = {}
        with mock.patch.object(autopilot, "nim_chat",
                               lambda system, user, **kw:
                               seen.setdefault("system", system) and "" or
                               '{"title": "T", "description": "D"}'):
            autopilot.make_metadata("topic", NICHE)
        self.assertNotIn("did NOT build", seen["system"])


class StarRisingScreenshotTest(unittest.TestCase):
    def test_a_failed_capture_costs_the_shot_not_the_episode(self):
        import remotion_render
        with mock.patch.dict(sys.modules, {"screenshot": mock.Mock(
                capture=mock.Mock(side_effect=RuntimeError("no chrome")))}):
            self.assertEqual(remotion_render._capture_repo_page("https://x/y"), {})

    def test_a_capture_returns_the_dimensions_the_pan_needs(self):
        import remotion_render
        fake = mock.Mock(capture=mock.Mock(return_value=(1280, 5000)))
        with mock.patch.dict(sys.modules, {"screenshot": fake}):
            got = remotion_render._capture_repo_page("https://github.com/acme/thing")
        self.assertEqual(got, {"screenshot": "repo.png", "screenshotWidth": 1280,
                               "screenshotHeight": 5000})

    def test_png_header_parsing_matches_the_file(self):
        import screenshot
        png = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
               + (1280).to_bytes(4, "big") + (5000).to_bytes(4, "big"))
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(png)
        self.assertEqual(screenshot.png_size(f.name), (1280, 5000))
        os.unlink(f.name)


class StarRisingScriptTest(unittest.TestCase):
    def test_the_writer_only_gets_facts_the_api_returned(self):
        seen = {}

        def fake_chat(system, user, **kw):
            seen["system"] = system
            return "Narration."

        niche = {"id": "codeaz", "repo_script_prompt": "STAR RISING PROMPT",
                 "script_prompt": "QUESTION PROMPT"}
        with mock.patch.object(autopilot, "nim_chat", fake_chat):
            autopilot._write_script("topic", niche, repo=repo())
        self.assertIn("STAR RISING PROMPT", seen["system"])
        self.assertNotIn("QUESTION PROMPT", seen["system"])
        self.assertIn("acme/thing", seen["system"])
        self.assertIn("1,200", seen["system"])          # exact star count, not rounded
        self.assertIn("You have NOT run this project", seen["system"])

    def test_the_repo_prompt_demands_the_free_capability_question(self):
        cfg = json.loads((Path(__file__).parent / "niches.json").read_text())
        niche = cfg["niches"][0]
        prompt = niche["repo_script_prompt"]
        self.assertIn("question mark", prompt)
        self.assertIn("FREE", prompt)
        # the rubric has to agree with the prompt, or the critic reverts the hook
        rubric = niche["star_rising"]["critic_rubric"]
        self.assertIn("QUESTION", rubric)
        # A dry run described n8n -- a seven-year-old company project -- as having
        # thin docs and "a single maintainer". Neither is knowable from the brief.
        for banned in ("maintain", "documentation"):
            self.assertIn(banned, prompt.lower(),
                          "the prompt must forbid inventing maintainer/doc claims")
        self.assertIn("MAINTAINER COUNT", rubric)
        for axis in niche["star_rising"]["critic_axes"]:
            self.assertIn(axis, rubric, f"{axis} is scored but never described")

    def test_the_question_path_is_untouched_when_no_repo_is_given(self):
        seen = {}
        with mock.patch.object(autopilot, "nim_chat",
                               lambda system, user, **kw: seen.setdefault("system", system) and ""
                               or "Narration."):
            autopilot._write_script("topic", {"id": "codeaz",
                                              "repo_script_prompt": "STAR RISING PROMPT",
                                              "script_prompt": "QUESTION PROMPT"})
        self.assertIn("QUESTION PROMPT", seen["system"])
        self.assertNotIn("STAR RISING PROMPT", seen["system"])


class StaticCheckTest(unittest.TestCase):
    def test_no_undefined_names(self):
        """A NameError in write_mpt_config once killed a run after the script had already
        been generated -- it only fires when MPT is actually invoked, which no stubbed
        test reaches. pyflakes catches that class of bug without executing anything."""
        try:
            import pyflakes
            del pyflakes
        except ImportError:
            self.skipTest("pyflakes not installed (pip install pyflakes)")
        files = ["autopilot.py", "llm.py", "research.py", "repos.py",
                 "screenshot.py"]
        r = subprocess.run([sys.executable, "-m", "pyflakes", *files],
                           cwd=Path(__file__).parent, capture_output=True, text=True)
        undefined = [ln for ln in r.stdout.splitlines() if "undefined name" in ln]
        self.assertEqual(undefined, [], "undefined names:\n" + "\n".join(undefined))


class ConfigTest(unittest.TestCase):
    def test_written_config_has_model_voice_and_keys(self):
        """write_mpt_config interpolates module-level constants; exercise it for real."""
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(autopilot, "MPT_DIR", Path(tmp)), \
                 mock.patch.dict(os.environ, {"PEXELS_API_KEY": "pk", "PIXABAY_API_KEY": "xk",
                                              "NIM_API_KEY": "nk"}):
                autopilot.write_mpt_config(NICHE, "pexels")
            cfg = (Path(tmp) / "config.toml").read_text()
        self.assertIn('voice_name = "en-GB-RyanNeural-Male"', cfg)
        self.assertIn(f'openai_model_name = "{autopilot.NIM_MODEL}"', cfg)
        self.assertIn('video_source = "pexels"', cfg)
        self.assertIn('pexels_api_keys = ["pk"]', cfg)
        self.assertNotIn("{NIM", cfg, "every placeholder must be interpolated")

    def test_placeholder_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(autopilot, "MPT_DIR", Path(tmp)), \
                 mock.patch.dict(os.environ, {"PEXELS_API_KEY": "xxxx", "PIXABAY_API_KEY": "",
                                              "NIM_API_KEY": "nk"}):
                autopilot.write_mpt_config(NICHE, "pexels")
                cfg = (Path(tmp) / "config.toml").read_text()
                self.assertIn('pexels_api_keys = [""]', cfg)
                with self.assertRaises(RuntimeError):
                    autopilot.pick_sources(NICHE)


class RenderedVideoCheckTest(unittest.TestCase):
    """A three second clip carrying only the opening line once reached a channel, and
    nothing between the renderer and the upload noticed."""

    SCRIPT = "word " * 150   # ~58s of narration

    def test_truncated_render_is_refused(self):
        with mock.patch.object(autopilot, "video_duration", lambda p: 3.0), \
             mock.patch.object(autopilot.subprocess, "run",
                               lambda *a, **k: mock.Mock(stdout="video\naudio\n")):
            with self.assertRaises(RuntimeError) as ctx:
                autopilot.check_rendered_video("/tmp/v.mp4", self.SCRIPT)
        self.assertIn("cut short", str(ctx.exception))

    def test_silent_video_is_refused(self):
        with mock.patch.object(autopilot, "video_duration", lambda p: 60.0), \
             mock.patch.object(autopilot.subprocess, "run",
                               lambda *a, **k: mock.Mock(stdout="video\n")):
            with self.assertRaises(RuntimeError) as ctx:
                autopilot.check_rendered_video("/tmp/v.mp4", self.SCRIPT)
        self.assertIn("no audio", str(ctx.exception))

    def test_a_healthy_render_passes(self):
        with mock.patch.object(autopilot, "video_duration", lambda p: 58.0), \
             mock.patch.object(autopilot.subprocess, "run",
                               lambda *a, **k: mock.Mock(stdout="video\naudio\n")):
            self.assertEqual(autopilot.check_rendered_video("/tmp/v.mp4", self.SCRIPT), 58.0)

    def test_short_but_proportionate_video_still_fails_the_floor(self):
        """Even a proportionate render is refused below the absolute floor: a 15s short
        is not what this pipeline is for."""
        with mock.patch.object(autopilot, "video_duration", lambda p: 15.0), \
             mock.patch.object(autopilot.subprocess, "run",
                               lambda *a, **k: mock.Mock(stdout="video\naudio\n")):
            with self.assertRaises(RuntimeError):
                autopilot.check_rendered_video("/tmp/v.mp4", "word " * 40)


class RenderTest(unittest.TestCase):
    def test_mpt_command_has_voice_and_subtitle_flags(self):
        captured = {}

        def run(cmd, **kw):
            captured["cmd"] = cmd
            return mock.Mock(returncode=0, stdout="", stderr="")

        with mock.patch.object(autopilot.subprocess, "run", run), \
             mock.patch.object(autopilot.glob, "glob", return_value=["/tmp/final-1.mp4"]), \
             mock.patch.object(autopilot.os.path, "getmtime", return_value=9e9):
            autopilot.generate_video("topic", NICHE, "pexels", script="s", terms="t")

        cmd = captured["cmd"]
        # The voice regression: MPT's CLI default overrides config.toml, so this flag
        # must always be present or narration reverts to Chinese.
        self.assertIn("--voice-name", cmd)
        self.assertEqual(cmd[cmd.index("--voice-name") + 1], "en-GB-RyanNeural-Male")
        for flag in ("--video-script", "--video-terms", "--font-name", "--font-size",
                     "--subtitle-position", "--custom-position", "--stroke-width"):
            self.assertIn(flag, cmd)
        # MPT's bundled background music draws YouTube copyright claims.
        self.assertEqual(cmd[cmd.index("--bgm-type") + 1], "none")
        self.assertEqual(cmd[cmd.index("--bgm-volume") + 1], "0")
        self.assertEqual(cmd[cmd.index("--font-name") + 1], "BeVietnamPro-Bold.ttf")

    def test_falls_back_to_other_stock_source(self):
        tried = []

        def gen(topic, niche, source, script=None, terms=None):
            tried.append(source)
            if len(tried) == 1:
                raise RuntimeError("MPT failed:\nstage=materials, error: failed to "
                                   "download video materials from pixabay")
            return "/tmp/final.mp4"

        with mock.patch.dict(os.environ, {"PEXELS_API_KEY": "a", "PIXABAY_API_KEY": "b"}), \
             mock.patch.object(autopilot, "generate_video", gen), \
             mock.patch.object(autopilot, "write_mpt_config", lambda *a: None):
            self.assertEqual(autopilot.render_with_fallback("t", NICHE, "s", "x"), "/tmp/final.mp4")
        self.assertEqual(len(tried), 2)

    def test_real_mpt_failure_is_not_retried(self):
        tried = []

        def gen(topic, niche, source, script=None, terms=None):
            tried.append(source)
            raise RuntimeError("MPT failed:\nffmpeg: invalid codec")

        with mock.patch.dict(os.environ, {"PEXELS_API_KEY": "a", "PIXABAY_API_KEY": "b"}), \
             mock.patch.object(autopilot, "generate_video", gen), \
             mock.patch.object(autopilot, "write_mpt_config", lambda *a: None):
            with self.assertRaises(RuntimeError):
                autopilot.render_with_fallback("t", NICHE, "s", "x")
        self.assertEqual(len(tried), 1, "a codec error must not burn the other source")

    def test_unknown_video_mode_is_rejected(self):
        with self.assertRaises(RuntimeError):
            autopilot.render_video("t", {**NICHE, "video_mode": "slideshow"}, "s")


class YouTubeCredentialsTest(unittest.TestCase):
    """Quota is per Cloud project, so a channel with its own Google account has its own
    OAuth client -- and a refresh token only works with the client that minted it."""

    def test_per_niche_client_overrides_the_shared_one(self):
        with mock.patch.dict(os.environ, {
                "YT_CLIENT_ID": "shared", "YT_CLIENT_SECRET": "shared-secret",
                "YT_CLIENT_ID_MONEYMECH": "own", "YT_CLIENT_SECRET_MONEYMECH": "own-secret",
                "YT_REFRESH_TOKEN_MONEYMECH": "tok"}, clear=True):
            self.assertEqual(autopilot.youtube_credentials("moneymech"),
                             ("own", "own-secret", "tok"))

    def test_falls_back_to_the_shared_client(self):
        with mock.patch.dict(os.environ, {
                "YT_CLIENT_ID": "shared", "YT_CLIENT_SECRET": "shared-secret",
                "YT_REFRESH_TOKEN_CODEAZ": "tok"}, clear=True):
            self.assertEqual(autopilot.youtube_credentials("codeaz"),
                             ("shared", "shared-secret", "tok"))

    def test_placeholder_refresh_token_counts_as_absent(self):
        with mock.patch.dict(os.environ, {"YT_REFRESH_TOKEN_AIWORKS": "xxxx"}, clear=True):
            self.assertEqual(autopilot.youtube_credentials("aiworks")[2], "")


class YouTubeUploadTest(unittest.TestCase):
    def test_upload_uses_public_privacy_and_no_synthetic_flag(self):
        """The upload no longer self-declares altered media -- the flag was removed
        by request. The body still ships public and not-for-kids."""
        captured = {}

        class Insert:
            def next_chunk(self):
                return None, {"id": "vid123"}

        class Videos:
            def insert(self, part, body, media_body):
                captured["body"] = body
                captured["part"] = part
                return Insert()

        class YT:
            def videos(self):
                return Videos()

        with mock.patch.dict("sys.modules", {
                "google.oauth2.credentials": mock.MagicMock(),
                "googleapiclient.discovery": mock.MagicMock(build=lambda *a, **k: YT()),
                "googleapiclient.http": mock.MagicMock(
                    MediaFileUpload=lambda *a, **k: object())}), \
             mock.patch.dict(os.environ, {"YT_CLIENT_ID": "i", "YT_CLIENT_SECRET": "s",
                                          "YT_REFRESH_TOKEN_CODEAZ": "r"}):
            autopilot.upload_youtube("/tmp/v.mp4",
                                     {"title": "T", "description": "D"}, NICHE)
        self.assertEqual(captured["body"]["status"]["privacyStatus"], "public")
        self.assertNotIn("containsSyntheticMedia", captured["body"]["status"])
        self.assertIn("status", captured["part"])


class TikTokCaptionTest(unittest.TestCase):
    def test_caption_merges_title_description_and_hashtags(self):
        meta = {"title": "Race conditions", "description": "Two waiters, one table."}
        caption = autopilot.tiktok_caption(meta, NICHE)
        self.assertIn("Race conditions", caption)
        self.assertTrue(caption.endswith(NICHE["hashtags"]))

    def test_long_caption_keeps_hashtags(self):
        meta = {"title": "T" * 80, "description": "D" * 4000}
        caption = autopilot.tiktok_caption(meta, NICHE)
        self.assertLessEqual(len(caption), 2200)
        self.assertTrue(caption.endswith(NICHE["hashtags"]),
                        "hashtags must survive truncation")


class BufferChannelRoutingTest(unittest.TestCase):
    """Several niches share one Buffer account, so the channel must be chosen per niche
    rather than guessed -- otherwise one niche's video reaches another's audience."""

    def _gql(self, channels):
        def gql(query, variables=None):
            if "account" in query:
                return {"account": {"organizations": [{"id": "org1"}]}}
            return {"channels": channels}
        return gql

    def test_per_niche_channel_env_wins(self):
        with mock.patch.dict(os.environ, {"BUFFER_CHANNEL_ID_AIWORKS": "ch-ai"}), \
             mock.patch.object(buffer, "gql", self._gql([])):
            self.assertEqual(buffer.tiktok_channel("aiworks")[0], "ch-ai")

    def test_several_channels_without_mapping_is_an_error(self):
        channels = [{"id": "a", "name": "codeaz", "service": "tiktok"},
                    {"id": "b", "name": "aiworks", "service": "tiktok"}]
        with mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(buffer, "gql", self._gql(channels)):
            with self.assertRaises(RuntimeError) as ctx:
                buffer.tiktok_channel("aiworks")
        self.assertIn("BUFFER_CHANNEL_ID_AIWORKS", str(ctx.exception))

    def test_single_channel_still_resolves(self):
        channels = [{"id": "only", "name": "codeaz", "service": "tiktok"}]
        with mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(buffer, "gql", self._gql(channels)):
            self.assertEqual(buffer.tiktok_channel("codeaz")[0], "only")


class BufferTest(unittest.TestCase):
    def test_publish_sends_caption_without_ai_flag(self):
        sent = {}

        def gql(query, variables=None):
            if "account" in query:
                return {"account": {"organizations": [{"id": "org1"}]}}
            if "channels" in query:
                return {"channels": [{"id": "ch1", "name": "codeazorg", "service": "tiktok"}]}
            sent["input"] = variables["input"]
            return {"createPost": {"__typename": "PostActionSuccess",
                                   "post": {"id": "post1", "dueAt": None}}}

        with mock.patch.object(buffer, "gql", gql):
            post_id = buffer.publish(None, "caption #tag", title="T",
                                     video_url="https://example.com/v.mp4")
        self.assertEqual(post_id, "post1")
        inp = sent["input"]
        self.assertEqual(inp["channelId"], "ch1")
        self.assertEqual(inp["text"], "caption #tag")
        self.assertEqual(inp["assets"], [{"video": {"url": "https://example.com/v.mp4"}}])
        self.assertEqual(inp["schedulingType"], "automatic")
        # queueing it put videos days out behind an existing backlog
        self.assertEqual(inp["mode"], "shareNow")
        # isAiGenerated was removed by request; ensure it does not sneak back
        self.assertNotIn("isAiGenerated", inp["metadata"]["tiktok"])

    def test_error_union_is_reported(self):
        def gql(query, variables=None):
            if "account" in query:
                return {"account": {"organizations": [{"id": "org1"}]}}
            if "channels" in query:
                return {"channels": [{"id": "ch1", "service": "tiktok"}]}
            return {"createPost": {"__typename": "InvalidInputError",
                                   "message": "Video could not be read from its URL."}}

        with mock.patch.object(buffer, "gql", gql):
            with self.assertRaises(RuntimeError) as ctx:
                buffer.publish(None, "c", video_url="https://example.com/bad.mp4")
        self.assertIn("could not be read", str(ctx.exception))

    def test_missing_tiktok_channel_is_explicit(self):
        def gql(query, variables=None):
            if "account" in query:
                return {"account": {"organizations": [{"id": "org1"}]}}
            return {"channels": [{"id": "c", "service": "mastodon"}]}

        with mock.patch.object(buffer, "gql", gql):
            with self.assertRaises(RuntimeError) as ctx:
                buffer.tiktok_channel()
        self.assertIn("no TikTok channel", str(ctx.exception))


class PublishDispatchTest(unittest.TestCase):
    def test_buffer_replaces_the_inbox_draft(self):
        with mock.patch.object(buffer, "enabled", lambda: True), \
             mock.patch.object(buffer, "publish",
                               lambda v, c, title=None, niche_id=None: "post1"), \
             mock.patch.object(autopilot, "upload_tiktok",
                               mock.Mock(side_effect=AssertionError("inbox must not run"))):
            ok, via, pid = autopilot.publish_tiktok("/tmp/v.mp4", {"title": "T"}, NICHE, "cap")
        self.assertEqual((ok, via, pid), (True, "buffer", "post1"))

    def test_buffer_failure_falls_back_to_inbox(self):
        def boom(*a, **k):
            raise RuntimeError("buffer down")

        with mock.patch.object(buffer, "enabled", lambda: True), \
             mock.patch.object(buffer, "publish", boom), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "inbox1"):
            ok, via, pid = autopilot.publish_tiktok("/tmp/v.mp4", {"title": "T"}, NICHE, "cap")
        self.assertEqual((ok, via, pid), (True, "inbox", "inbox1"))

    def test_without_token_it_uses_the_inbox(self):
        with mock.patch.object(buffer, "enabled", lambda: False), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "inbox1"):
            ok, via, pid = autopilot.publish_tiktok("/tmp/v.mp4", {"title": "T"}, NICHE, "cap")
        self.assertEqual(via, "inbox")

    def test_captions_file_skips_posts_buffer_already_captioned(self):
        import tempfile as tf
        with tf.TemporaryDirectory() as tmp:
            state = {"uploads": [
                {"ts": "t1", "niche": "codeaz", "tiktok": True, "tiktok_via": "buffer",
                 "tiktok_caption": "already published"},
                {"ts": "t2", "niche": "codeaz", "tiktok": True, "tiktok_via": "inbox",
                 "tiktok_caption": "needs pasting"},
            ]}
            with mock.patch.object(autopilot, "ROOT", Path(tmp)):
                autopilot.write_pending_captions(state)
                text = (Path(tmp) / "CAPTIONS.md").read_text()
        self.assertIn("needs pasting", text)
        self.assertNotIn("already published", text)


class RetryTest(unittest.TestCase):
    def test_transient_failure_is_retried_within_the_run(self):
        calls = []

        def run_niche(niche, state):
            calls.append(1)
            if len(calls) < 3:
                raise RuntimeError("NIM read timeout")

        with mock.patch.object(autopilot, "run_niche", run_niche), \
             mock.patch.object(autopilot.time, "sleep"):
            autopilot.run_niche_with_retries(NICHE, {}, attempts=3)
        self.assertEqual(len(calls), 3)

    def test_persistent_failure_still_raises(self):
        with mock.patch.object(autopilot, "run_niche",
                               mock.Mock(side_effect=RuntimeError("still broken"))), \
             mock.patch.object(autopilot.time, "sleep"):
            with self.assertRaises(RuntimeError):
                autopilot.run_niche_with_retries(NICHE, {}, attempts=2)


class RunNicheTest(unittest.TestCase):
    """The full loop, with MPT and both upload targets stubbed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.patches = [
            mock.patch.object(autopilot, "ROOT", root),
            mock.patch.object(autopilot, "STATE_FILE", root / "posted.json"),
            mock.patch.object(autopilot, "OUT_DIR", root / "out"),
            mock.patch.object(autopilot, "pick_topic",
                              lambda n, u, ids=(): ("Race conditions, two waiters",
                                                   {"id": "reddit:x", "title": "why?", "url": "u"})),
            mock.patch.object(autopilot, "generate_script", lambda t, n, q=None, **kw: SCRIPT),
            mock.patch.object(autopilot, "generate_terms", lambda t, s, n: "waiter,table"),
            mock.patch.object(autopilot, "render_with_fallback",
                              lambda t, n, s, x: str(root / "video.mp4")),
            # render_video now returns (path, archetype); the stubbed
            # render_with_fallback above is called via that wrapper.
            mock.patch.object(autopilot, "render_video",
                              lambda t, n, s, **kw:
                              (str(root / "video.mp4"),
                               kw.get("force_archetype") or "QuestionAnswer")),
            # the stub file is not a real video; the render check has its own tests
            mock.patch.object(autopilot, "check_rendered_video", lambda p, s: 60.0),
            mock.patch.object(autopilot, "make_metadata",
                              lambda t, n, question=None, repo=None, **kw:
                              {"title": "Race Conditions", "description": "desc",
                               "hashtags": ["#test", "#tags"]}),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        (root / "video.mp4").write_bytes(b"x")
        self.root = root

    def test_uploads_and_state(self):
        uploads = {}
        with mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(autopilot, "upload_youtube",
                               lambda v, m, n: (uploads.__setitem__("yt", True), "yt123")[1]), \
             mock.patch.object(autopilot, "upload_tiktok",
                               lambda v, m, n: (uploads.__setitem__("tt", True), "pub1")[1]), \
             mock.patch.object(buffer, "enabled", lambda: False):
            state = {"topics": {}, "uploads": []}
            autopilot.run_niche(NICHE, state)

        self.assertEqual(uploads, {"yt": True, "tt": True})
        entry = state["uploads"][-1]
        self.assertEqual(entry["youtube"], "yt123")
        self.assertTrue(entry["tiktok"])
        # Caption should carry whatever hashtags make_metadata returned for THIS
        # video (dynamic per-topic tags); niche-static #programming is now only
        # a fallback and not exercised by this path.
        self.assertIn("#test", entry["tiktok_caption"])
        self.assertTrue((self.root / "CAPTIONS.md").exists())
        self.assertIn("Race Conditions", (self.root / "CAPTIONS.md").read_text())

    def test_dry_run_uploads_nothing_and_keeps_state_clean(self):
        def fail(*a, **k):
            raise AssertionError("DRY_RUN must not upload")

        with mock.patch.object(autopilot, "DRY_RUN", True), \
             mock.patch.object(autopilot, "upload_youtube", fail), \
             mock.patch.object(buffer, "publish", fail), \
             mock.patch.object(autopilot, "upload_tiktok", fail):
            state = {"topics": {}, "uploads": []}
            autopilot.run_niche(NICHE, state)

        self.assertEqual(state["uploads"], [], "a dry run must not record an upload")
        self.assertFalse((self.root / "posted.json").exists(),
                         "a dry run must not write state the next real run reads")
        out = list((self.root / "out").glob("*.mp4"))
        self.assertEqual(len(out), 1, "the video should be left in ./out for review")
        sidecar = out[0].with_suffix(".txt").read_text()
        self.assertIn("tiktok caption:", sidecar)
        self.assertIn("script:", sidecar)

    def test_star_rising_run_records_the_repo_and_flips_the_mode(self):
        niche = {**NICHE, "star_rising": {"enabled": True, "every_other_run": True}}
        picked = repo("acme/thing")
        with mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(repos, "pick",
                               lambda n, covered=(), **kw:
                               ("The self-hosted invoicing app", picked)), \
             mock.patch.object(autopilot, "upload_youtube", lambda v, m, n: "yt123"), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "pub1"), \
             mock.patch.object(buffer, "enabled", lambda: False):
            state = {"topics": {}, "uploads": []}
            autopilot.run_niche(niche, state)

        entry = state["uploads"][-1]
        self.assertEqual(entry["mode"], "star_rising")
        self.assertEqual(entry["repo"], "acme/thing")
        self.assertEqual(entry["archetype"], "StarRising")
        self.assertIsNone(entry["question_id"], "a repo episode answers no harvested question")
        self.assertIn("acme/thing", state["repos"]["codeaz"])
        # the next run must go back to the question pipeline
        self.assertFalse(autopilot.star_rising_turn(niche, state))

    def test_a_dry_run_does_not_spend_the_repo_a_real_run_would_cover(self):
        niche = {**NICHE, "star_rising": {"enabled": True, "every_other_run": True}}
        picked = repo("acme/thing")
        with mock.patch.object(autopilot, "DRY_RUN", True), \
             mock.patch.object(repos, "pick",
                               lambda n, covered=(), **kw:
                               ("The self-hosted invoicing app", picked)), \
             mock.patch.object(autopilot, "upload_youtube",
                               mock.Mock(side_effect=AssertionError("no uploads"))):
            state = {"topics": {}, "uploads": []}
            autopilot.run_niche(niche, state)

        self.assertFalse((self.root / "posted.json").exists())
        # in-memory only, so a second video in the same run still picks a new repo
        self.assertIn("acme/thing", state["repos"]["codeaz"])

    def test_a_dead_github_falls_back_to_the_question_pipeline(self):
        """A quiet week on GitHub costs a topic, never a run."""
        niche = {**NICHE, "star_rising": {"enabled": True, "every_other_run": True}}
        with mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(repos, "pick",
                               mock.Mock(side_effect=RuntimeError("no fresh repos"))), \
             mock.patch.object(autopilot, "upload_youtube", lambda v, m, n: "yt123"), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "pub1"), \
             mock.patch.object(buffer, "enabled", lambda: False):
            state = {"topics": {}, "uploads": []}
            autopilot.run_niche(niche, state)

        entry = state["uploads"][-1]
        self.assertEqual(entry["mode"], "question")
        self.assertIsNone(entry["repo"])
        self.assertEqual(entry["question_id"], "reddit:x")

    def test_a_paused_question_pipeline_ships_nothing_rather_than_a_question_video(self):
        """With questions paused, a day where GitHub yields nothing must publish
        nothing -- not quietly fall back to a format the channel has stopped."""
        niche = {**NICHE, "star_rising": {"enabled": True, "every_other_run": False,
                                          "fallback_to_questions": False}}
        with mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(repos, "pick",
                               mock.Mock(side_effect=RuntimeError("no fresh repos"))), \
             mock.patch.object(autopilot, "upload_youtube",
                               mock.Mock(side_effect=AssertionError("must not publish"))):
            state = {"topics": {}, "uploads": []}
            autopilot.run_niche(niche, state)
        self.assertEqual(state["uploads"], [])

    def test_the_fallback_still_works_for_niches_that_want_it(self):
        niche = {**NICHE, "star_rising": {"enabled": True, "every_other_run": False,
                                          "fallback_to_questions": True}}
        with mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(repos, "pick",
                               mock.Mock(side_effect=RuntimeError("no fresh repos"))), \
             mock.patch.object(autopilot, "upload_youtube", lambda v, m, n: "yt123"), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "pub1"), \
             mock.patch.object(buffer, "enabled", lambda: False):
            state = {"topics": {}, "uploads": []}
            autopilot.run_niche(niche, state)
        self.assertEqual(state["uploads"][-1]["mode"], "question")

    def test_one_failing_niche_does_not_stop_the_others(self):
        calls = []

        def run_niche(niche, state):
            calls.append(niche["id"])
            if niche["id"] == "bad":
                raise RuntimeError("boom")

        niches = {"niches": [{**NICHE, "id": "bad"}, {**NICHE, "id": "good"}]}
        (self.root / "niches.json").write_text(json.dumps(niches))
        with mock.patch.object(autopilot, "run_niche", run_niche), \
             mock.patch.object(autopilot, "load_state", lambda: {"topics": {}, "uploads": []}), \
             mock.patch.object(autopilot.time, "sleep"):
            with self.assertRaises(SystemExit) as ctx:
                autopilot.main()
        # the bad niche is retried, then the good one still runs
        self.assertEqual(calls, ["bad"] * autopilot.RUN_ATTEMPTS + ["good"],
                         "a failing niche must not stop the rest")
        self.assertIn("bad", str(ctx.exception))


RESCUE_NICHE = {**NICHE, "app_rescue": {
    "enabled": True, "every": 3, "url": "rescue.example.org",
    "script_prompt": "VOICE", "format_prompts": {"check": "CHECK SHAPE"},
    "critic_rubric": "RUBRIC {min_score}", "critic_axes": ["honesty"],
    "critic_notes": {"check": "OWN APP ONLY"},
    "question_sources": {"subreddits": ["lovable"]}}}
BANK = [
    {"id": "a", "topic": "Problem A", "symptoms": ["s1", "s2"], "cause": "Because. More.",
     "fixes": ["f1", "f2"], "builders": ["Lovable"], "check": ["c1", "c2"],
     "prompts": ["fix it"], "prompt_fails": "Prompting fails. Really.", "checklist": "A is right"},
    {"id": "b", "topic": "Problem B", "symptoms": ["s1"], "cause": "Why.", "fixes": ["f1"],
     "builders": ["Bolt"], "checklist": "B is right"},
]
CHECKLIST = ["b", "a"]


def pick(used=None, last=None, harvest=None, matcher=None, qids=()):
    return rescue.pick(RESCUE_NICHE, used or {}, last_format=last, used_question_ids=qids,
                       bank=BANK, checklist=CHECKLIST, harvest=harvest, matcher=matcher)


class AppRescueTest(unittest.TestCase):
    """The App Rescue segment: rotation, the five formats, and the bank."""

    def test_one_rescue_every_third_video(self):
        on = RESCUE_NICHE
        self.assertFalse(rescue.is_turn(NICHE, []), "off unless the niche enables it")
        self.assertTrue(rescue.is_turn(on, []), "a freshly enabled niche starts on rescue")
        self.assertTrue(rescue.is_turn(on, ["star_rising"] * 5))
        self.assertFalse(rescue.is_turn(on, ["rescue"]))
        self.assertFalse(rescue.is_turn(on, ["rescue", "star_rising"]))
        self.assertTrue(rescue.is_turn(on, ["rescue", "star_rising", "star_rising"]))

    def test_formats_take_turns_in_order(self):
        self.assertEqual(rescue.rotation(RESCUE_NICHE),
                         ["explainer", "check", "prompt_fix", "checklist", "question"])
        self.assertEqual(rescue.rotation(RESCUE_NICHE, "prompt_fix")[:2], ["checklist", "question"])
        self.assertEqual(rescue.rotation(RESCUE_NICHE, "question")[0], "explainer")
        self.assertEqual(pick(last="explainer")["format"], "check")

    def test_each_format_only_uses_topics_that_can_carry_it(self):
        for _ in range(10):
            self.assertEqual(pick(last="explainer")["topic"]["id"], "a", "only a has checks")
            self.assertEqual(pick(last="check")["topic"]["id"], "a", "only a has prompts")

    def test_a_topic_burns_per_format_not_globally(self):
        used = {"explainer": ["a", "b"]}
        ep = pick(used, last="explainer")
        self.assertEqual((ep["format"], ep["topic"]["id"]), ("check", "a"),
                         "a used as an explainer can still be a check episode")
        self.assertEqual(rescue.record(used, ep), {"explainer": ["a", "b"], "check": ["a"]})

    def test_old_flat_record_counts_as_explainers(self):
        ep = pick(["a"], last="question")
        self.assertEqual((ep["format"], ep["topic"]["id"]), ("explainer", "b"))
        self.assertEqual(rescue.record(["a"], ep), {"explainer": ["a", "b"]})

    def test_a_dry_format_hands_over_to_the_next(self):
        used = {"check": ["a"]}
        self.assertEqual(pick(used, last="explainer")["format"], "prompt_fix")

    def test_checklist_runs_in_order_and_numbers_its_items(self):
        ep = pick(last="prompt_fix")
        self.assertEqual((ep["format"], ep["topic"]["id"], ep["number"], ep["of"]),
                         ("checklist", "b", 1, 2))
        self.assertIn("#1", ep["title"])
        ep = pick({"checklist": ["b"]}, last="prompt_fix")
        self.assertEqual((ep["topic"]["id"], ep["number"]), ("a", 2))
        done = pick({"checklist": ["a", "b"]}, last="prompt_fix", harvest=lambda n: [])
        self.assertEqual(done["format"], "explainer", "a finished checklist hands over")

    def test_founder_question_is_matched_to_a_bank_topic(self):
        asked = [{"id": "q1", "title": "Why is my list empty?", "source": "r/lovable", "url": "u"},
                 {"id": "q2", "title": "Which builder is best?", "source": "r/x"}]
        seen = {}
        def matcher(system, user):
            if system is rescue.VERIFY_SYSTEM:
                return {"score": 9}
            seen["user"] = user
            return {"index": 0, "problem_id": "b", "score": 8, "title": "Why your list is empty"}
        ep = pick(last="checklist", harvest=lambda n: (seen.setdefault("subs", n["subreddits"]), asked)[1],
                  matcher=matcher)
        self.assertEqual((ep["format"], ep["topic"]["id"], ep["asked"]["id"]), ("question", "b", "q1"))
        self.assertEqual(ep["title"], "Why is my list empty?", "the title is the founder's question")
        self.assertEqual(seen["subs"], ["lovable"], "questions come from the rescue sources")
        self.assertIn("a: Problem A", seen["user"])

    def test_no_forced_match_and_no_reused_question(self):
        asked = [{"id": "q1", "title": "Why?", "source": "r/lovable"}]
        none = pick(last="checklist", harvest=lambda n: asked,
                    matcher=lambda s, u: {"index": -1})
        self.assertEqual(none["format"], "explainer", "no strong match means no question video")
        reused = pick(last="checklist", harvest=lambda n: asked, qids={"q1"},
                      matcher=lambda s, u: self.fail("an answered question must not be offered"))
        self.assertEqual(reused["format"], "explainer")

    def test_the_best_of_several_matches_wins(self):
        asked = [{"id": "q1", "title": "Credits?", "source": "r/x"},
                 {"id": "q2", "title": "Tenant data?", "source": "r/Supabase"}]
        ep = pick(last="checklist", harvest=lambda n: asked,
                  matcher=lambda s, u: {"score": 9} if s is rescue.VERIFY_SYSTEM else
                  {"matches": [{"index": 0, "problem_id": "a", "score": 3},
                               {"index": 1, "problem_id": "b", "score": 9, "title": "T"}]})
        self.assertEqual((ep["format"], ep["asked"]["id"], ep["topic"]["id"]), ("question", "q2", "b"))

    def test_the_verifier_can_veto_a_match(self):
        asked = [{"id": "q1", "title": "Is RLS enough?", "source": "r/Supabase"}]
        ep = pick(last="checklist", harvest=lambda n: asked,
                  matcher=lambda s, u: {"score": 4} if s is rescue.VERIFY_SYSTEM else
                  {"matches": [{"index": 0, "problem_id": "b", "score": 8}]})
        self.assertEqual(ep["format"], "explainer", "a vetoed pairing is not published")

    def test_question_titles_are_the_founders_words(self):
        self.assertEqual(rescue.clean_question("is RLS enough or am I screwed????"),
                         "Is RLS enough or am I screwed?")

    def test_a_weak_match_is_refused(self):
        asked = [{"id": "q1", "title": "Why?", "source": "r/lovable"}]
        ep = pick(last="checklist", harvest=lambda n: asked,
                  matcher=lambda s, u: {"index": 0, "problem_id": "b", "score": 5})
        self.assertEqual(ep["format"], "explainer", "a 5/10 match is not an answer")

    def test_narration_is_written_the_way_it_is_said(self):
        out = rescue.spoken("LAUNCH CHECKLIST #3: RLS is on. Visit https://rescue.example.org today.",
                            RESCUE_NICHE)
        self.assertEqual(out, "Launch checklist number 3: RLS is on. Visit rescue dot codeaz dot org today.")

    def test_format_rules_are_checked_in_code(self):
        ok = "First do this, then that. Get it audited at rescue dot codeaz dot org."
        explainer = rescue._episode("explainer", BANK[0], "t")
        self.assertEqual(rescue.script_problems(explainer, ok), [])
        listy = "Fix it: 1) this 2) that. rescue dot codeaz dot org."
        self.assertIn("numbered list", rescue.script_problems(explainer, listy)[0][0])
        twice = ok + " Again: rescue dot codeaz dot org."
        self.assertIn("2 times", rescue.script_problems(explainer, twice)[0][0])
        pf = rescue._episode("prompt_fix", BANK[0], "t")
        self.assertIn("never names the prompt", rescue.script_problems(pf, ok)[0][0])
        self.assertEqual(rescue.script_problems(pf, 'You typed "fix it" again. ' + ok), [])
        cl = rescue._episode("checklist", BANK[1], "t", number=4, of=9)
        self.assertIn("number 4", rescue.script_problems(cl, ok)[0][0])
        self.assertEqual(rescue.script_problems(cl, "Launch checklist, number 4. " + ok), [])
        self.assertEqual(rescue.script_problems(cl, "Launch checklist, number four. " + ok), [])

    def test_descriptions_come_from_the_bank(self):
        by = {t["id"]: t for t in BANK}
        self.assertEqual(rescue.description(rescue._episode("explainer", by["a"], "t")),
                         "Problem A. Because. More.")
        self.assertEqual(rescue.description(rescue._episode("prompt_fix", by["a"], "t")),
                         "Problem A. Prompting fails. Really.")
        self.assertEqual(rescue.description(rescue._episode("checklist", by["b"], "t", number=3, of=9)),
                         "Launch checklist, number 3: B is right. Why.")
        self.assertTrue(rescue.description(rescue._episode(
            "question", by["b"], "t", asked={"title": "Why empty?"})).startswith('A founder asked: "Why empty?"'))

    def test_founder_question_cannot_describe_the_askers_app(self):
        ep = rescue._episode("question", BANK[1], "t", asked={"title": "How do I keep data private?"})
        tail = " Explain the fix. Get it audited at rescue dot codeaz dot org."
        good = "A founder asked how to keep data private." + tail
        other = "A founder asked how to handle login tokens." + tail
        self.assertIn("does not restate", rescue.script_problems(ep, other)[0][0])
        self.assertEqual(rescue.script_problems(ep, good), [])
        no_frame = "Data leaks when rules are off." + tail
        self.assertIn("does not open", rescue.script_problems(ep, no_frame)[0][0])
        invented = "A founder asked about private data. The founder built a multi-tenant app." + tail
        self.assertIn("claims things", rescue.script_problems(ep, invented)[0][0])
        long = "A founder asked about private data. " + "word " * 140 + tail
        self.assertIn("runs long", rescue.script_problems(ep, long)[0][0])

    def test_rescue_titles_are_calm(self):
        self.assertEqual(autopilot._calm("Stop Data Breaches—Lock Every Table First! 🔒"),
                         "Stop Data Breaches—Lock Every Table First.")

    def test_briefs_carry_each_formats_facts(self):
        by = {t["id"]: t for t in BANK}
        b = rescue.brief(rescue._episode("check", by["a"], "t"), RESCUE_NICHE)
        self.assertIn("HOW TO CHECK, ON YOUR OWN APP", b)
        self.assertIn("rescue.example.org", b)
        b = rescue.brief(rescue._episode("prompt_fix", by["a"], "t"), RESCUE_NICHE)
        self.assertIn('"fix it"', b)
        self.assertIn("WHY PROMPTING CANNOT FIX IT: Prompting fails", b)
        b = rescue.brief(rescue._episode("checklist", by["b"], "t", number=1, of=2), RESCUE_NICHE)
        self.assertIn("LAUNCH CHECKLIST ITEM #1 of 2: B is right", b)
        b = rescue.brief(rescue._episode("question", by["b"], "t",
                                         asked={"title": "Why?", "source": "r/lovable"}), RESCUE_NICHE)
        self.assertIn('asked on r/lovable): "Why?"', b)

    def test_each_format_gets_its_own_shape_and_review_rules(self):
        self.assertEqual(rescue.script_prompt(RESCUE_NICHE, "check"), "VOICE\n\nCHECK SHAPE")
        rules = rescue.critic_overrides(RESCUE_NICHE, "check")
        self.assertIn("OWN APP ONLY", rules["critic_rubric"])
        self.assertEqual(rules["critic_axes"], ["honesty"])
        self.assertNotIn("OWN APP ONLY", rescue.critic_overrides(RESCUE_NICHE, "explainer")["critic_rubric"])

    def test_screen_props_per_format(self):
        by = {t["id"]: t for t in BANK}
        p = rescue.base_props(rescue._episode("check", by["a"], "t"), RESCUE_NICHE)
        self.assertEqual((p["format"], p["fixes"], p["labelAfter"]), ("check", ["c1", "c2"], "Check it yourself"))
        p = rescue.base_props(rescue._episode("prompt_fix", by["a"], "t"), RESCUE_NICHE)
        self.assertEqual(p["symptoms"], ["fix it"])
        p = rescue.base_props(rescue._episode("checklist", by["b"], "t", number=1, of=2), RESCUE_NICHE)
        self.assertEqual((p["number"], p["of"], p["symptoms"]), (1, 2, ["B is right"]))
        p = rescue.base_props(rescue._episode("question", by["b"], "t",
                                              asked={"title": "Why?", "source": "r/lovable"}), RESCUE_NICHE)
        self.assertEqual((p["asked"], p["askedOn"]), ("Why?", "r/lovable"))
        merged = remotion_render.merge_props(
            {"hook": "h", "cause": "", "fixes": ["invented"]}, p,
            rescue.fallback_props(rescue._episode("question", by["b"], "t")))
        self.assertEqual(merged["fixes"], ["f1"], "fixes come from the bank")
        self.assertEqual(merged["cause"], "Why.", "the why line is the bank's first sentence")
        self.assertTrue(remotion_render._is_complete("RescueSplit", merged)[0])

    def test_the_writer_gets_the_bank_facts_and_the_honesty_rules(self):
        seen = {}
        ep = rescue._episode("explainer", BANK[0], "Problem A")
        with mock.patch.object(autopilot, "nim_chat",
                               lambda system, user, **kw: seen.setdefault("system", system) and SCRIPT):
            autopilot._write_script("Problem A", RESCUE_NICHE, rescue_ep=ep)
        self.assertIn("WHY IT HAPPENS: Because. More.", seen["system"])
        self.assertIn("No client stories", seen["system"])
        self.assertTrue(seen["system"].startswith("VOICE"))

    def test_the_real_bank_and_config_are_complete(self):
        topics = rescue.load_bank()
        order = rescue.load_checklist()
        by = {t["id"]: t for t in topics}
        caps = remotion_render._FIELD_CAPS
        self.assertGreaterEqual(len(topics), 20)
        self.assertGreaterEqual(len(order), 15)
        for tid in order:
            self.assertTrue(by[tid].get("checklist"), tid)
            self.assertLessEqual(len(by[tid]["checklist"]), caps["symptoms"], tid)
        for t in topics:
            for key in ("id", "topic", "symptoms", "cause", "fixes", "builders"):
                self.assertTrue(t.get(key), f"{t.get('id')} is missing {key}")
            for key in ("symptoms", "fixes", "check", "prompts"):
                for line in (t.get(key) or [])[:3]:
                    self.assertLessEqual(len(line), caps["symptoms"], f"{t['id']} {key}: {line}")
        for fmt in rescue.FORMATS:
            self.assertTrue(any(rescue.eligible(t, fmt) for t in topics), fmt)
        niche = next(n for n in json.loads((Path(autopilot.__file__).parent / "niches.json")
                                           .read_text())["niches"] if n["id"] == "codeaz")
        cfg = rescue.config(niche)
        self.assertEqual(rescue.formats(niche), list(rescue.FORMATS))
        for fmt in rescue.FORMATS:
            self.assertIn("FORMAT:", rescue.script_prompt(niche, fmt), fmt)
            rubric = rescue.critic_overrides(niche, fmt)["critic_rubric"]
            rubric.format(min_score=7)  # the critic formats it; a stray brace would crash a run
        self.assertTrue(cfg["question_sources"]["subreddits"])


class AppRescueRunTest(RunNicheTest):
    """Rescue runs end to end, reusing the RunNiche stubs."""

    def run_rescue(self, state, **patches):
        calls = {}
        def script(t, n, q=None, **kw):
            calls["ep"] = kw.get("rescue_ep")
            return SCRIPT
        def render(t, n, s, **kw):
            calls["render"] = kw
            return str(self.root / "video.mp4"), kw.get("force_archetype")
        with mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(rescue, "load_bank", lambda path=None: BANK), \
             mock.patch.object(rescue, "load_checklist", lambda path=None: CHECKLIST), \
             mock.patch.object(autopilot, "generate_script", script), \
             mock.patch.object(autopilot, "render_video", render), \
             mock.patch.object(autopilot, "upload_youtube", lambda v, m, n: "yt123"), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "pub1"), \
             mock.patch.object(autopilot, "publish_instagram", lambda v, m, n, c: "ig9"), \
             mock.patch.object(autopilot, "publish_linkedin", lambda v, m, n, c: "li9"), \
             mock.patch.object(buffer, "enabled", lambda: False), \
             mock.patch.multiple(autopilot, **patches) if patches else mock.patch.object(autopilot, "log"):
            autopilot.run_niche(RESCUE_NICHE, state)
        return calls

    def test_a_rescue_run_records_everything_and_posts_everywhere(self):
        state = {"topics": {}, "uploads": [], "modes": {"codeaz": ["star_rising"] * 2}}
        calls = self.run_rescue(state)
        entry = state["uploads"][-1]
        self.assertEqual((entry["mode"], entry["archetype"], entry["rescue_format"]),
                         ("rescue", "RescueSplit", "explainer"))
        self.assertEqual(state["rescue"]["codeaz"], {"explainer": [entry["rescue"]]})
        self.assertEqual(calls["render"]["base_props"]["url"], "rescue.example.org")
        self.assertEqual(calls["render"]["base_props"]["seriesTag"], "RESCUE · 01")
        self.assertEqual((entry["instagram_post_id"], entry["linkedin_post_id"]), ("ig9", "li9"))
        self.assertIsNone(entry["question_id"])
        self.assertFalse(autopilot.rescue_turn(RESCUE_NICHE, state), "the next two are not rescue")

    def test_the_next_rescue_run_moves_to_the_next_format(self):
        state = {"topics": {}, "uploads": [], "modes": {"codeaz": ["star_rising"] * 2}}
        self.run_rescue(state)
        state["modes"]["codeaz"] += ["star_rising", "star_rising"]
        calls = self.run_rescue(state)
        self.assertEqual(calls["ep"]["format"], "check")
        self.assertEqual(calls["render"]["base_props"]["seriesTag"], "CHECK · 01")

    def test_a_founder_question_run_burns_the_question(self):
        asked = {"id": "reddit:q1", "title": "Why is my list empty?", "source": "r/lovable", "url": "https://r"}
        ep = rescue._episode("question", BANK[1], "Why your list is empty", asked=asked)
        state = {"topics": {}, "uploads": [], "modes": {"codeaz": ["star_rising"] * 2}}
        self.run_rescue(state, pick_rescue_episode=lambda n, s: ep)
        entry = state["uploads"][-1]
        self.assertEqual((entry["rescue_format"], entry["question_id"], entry["question_url"]),
                         ("question", "reddit:q1", "https://r"))
        self.assertIn("reddit:q1", autopilot.used_question_ids(state, "codeaz"))

    def test_a_spent_segment_falls_back_to_the_normal_format(self):
        used = {f: ["a", "b"] for f in rescue.FORMATS}
        state = {"topics": {}, "uploads": [], "rescue": {"codeaz": used}}
        with mock.patch.object(autopilot.questions, "harvest", lambda n: []):
            self.run_rescue(state)
        self.assertEqual(state["uploads"][-1]["mode"], "question")

    def test_an_approved_video_is_published_as_approved_then_leaves_the_queue(self):
        item = self.root / "queue" / "approved" / "01-check"
        item.mkdir(parents=True)
        (item / "video.mp4").write_bytes(b"approved")
        (item / "post.json").write_text(json.dumps({
            "niche": "codeaz", "format": "check", "topic_id": "a",
            "title": "Approved title", "description": "Approved description.",
            "hashtags": ["#one"]}))
        published = {}
        def yt(v, m, n):
            published.update(video=Path(v).read_bytes(), meta=m)
            return "yt9"
        def fail(*a, **k):
            raise AssertionError("an approved video must not be regenerated")
        state = {"topics": {}, "uploads": [], "modes": {"codeaz": ["star_rising"] * 2}}
        with mock.patch.object(autopilot, "QUEUE_DIR", self.root / "queue" / "approved"), \
             mock.patch.object(rescue, "load_bank", lambda path=None: BANK), \
             mock.patch.object(autopilot, "generate_script", fail), \
             mock.patch.object(autopilot, "render_video", fail), \
             mock.patch.object(autopilot, "make_metadata", fail), \
             mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(autopilot, "upload_youtube", yt), \
             mock.patch.object(autopilot, "upload_tiktok",
                               lambda v, m, n: published.setdefault("tiktok", Path(v).read_bytes()) and "pub1"), \
             mock.patch.object(autopilot, "publish_instagram",
                               lambda v, m, n, c: published.setdefault("instagram", Path(v).read_bytes()) and "ig1"), \
             mock.patch.object(autopilot, "publish_linkedin",
                               lambda v, m, n, c: published.setdefault("linkedin", Path(v).read_bytes()) and "li1"), \
             mock.patch.object(buffer, "enabled", lambda: False):
            autopilot.run_niche(RESCUE_NICHE, state)
        self.assertEqual(published["video"], b"approved")
        # The regression that shipped: the queue folder was deleted straight after
        # YouTube, so every later platform failed with FileNotFoundError.
        for platform in ("tiktok", "instagram", "linkedin"):
            self.assertEqual(published.get(platform), b"approved", f"{platform} never got the video")
        self.assertEqual(published["meta"]["title"], "Approved title")
        entry = state["uploads"][-1]
        self.assertEqual((entry["mode"], entry["rescue_format"], entry["rescue"]), ("rescue", "check", "a"))
        self.assertEqual(state["rescue"]["codeaz"], {"check": ["a"]})
        self.assertFalse(item.exists(), "published items leave the queue")

    def test_catch_up_finishes_other_platforms_without_youtube(self):
        item = self.root / "queue" / "approved" / "00-finish"
        item.mkdir(parents=True)
        (item / "video.mp4").write_bytes(b"live")
        (item / "post.json").write_text(json.dumps({
            "niche": "codeaz", "format": "checklist", "topic_id": "a", "title": "T",
            "description": "D", "youtube": "yt-live", "only": ["tiktok", "instagram", "linkedin"]}))
        state = {"topics": {}, "uploads": [{"niche": "codeaz", "youtube": "yt-live", "tiktok": False,
                                            "instagram": False, "linkedin": False}],
                 "modes": {"codeaz": ["rescue"]}}
        calls = []
        def ig(v, m, n, c):
            raise RuntimeError("instagram down")
        with mock.patch.object(autopilot, "QUEUE_DIR", self.root / "queue" / "approved"), \
             mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(autopilot, "upload_youtube",
                               lambda v, m, n: calls.append(Path(v).read_bytes()) or "yt-new"), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "pub1"), \
             mock.patch.object(autopilot, "publish_instagram", ig), \
             mock.patch.object(autopilot, "publish_linkedin", lambda v, m, n, c: "li1"), \
             mock.patch.object(buffer, "enabled", lambda: False):
            autopilot.run_niche(RESCUE_NICHE, state)
        live = state["uploads"][0]
        self.assertTrue(live["tiktok"])
        self.assertEqual(live["linkedin_post_id"], "li1")
        self.assertNotIn(b"live", calls, "a catch-up never re-uploads to YouTube")
        left = json.loads((item / "post.json").read_text())["only"]
        self.assertEqual(left, ["instagram"], "only the failed platform is retried next run")

    def test_the_queue_waits_for_a_rescue_slot(self):
        item = self.root / "queue" / "approved" / "01-check"
        item.mkdir(parents=True)
        (item / "video.mp4").write_bytes(b"approved")
        (item / "post.json").write_text(json.dumps({
            "niche": "codeaz", "format": "check", "topic_id": "a", "title": "T", "description": "D"}))
        state = {"topics": {}, "uploads": [], "modes": {"codeaz": ["rescue"]}}
        with mock.patch.object(autopilot, "QUEUE_DIR", self.root / "queue" / "approved"), \
             mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(autopilot, "upload_youtube", lambda v, m, n: "yt"), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "pub1"), \
             mock.patch.object(buffer, "enabled", lambda: False):
            autopilot.run_niche(RESCUE_NICHE, state)
        self.assertTrue(item.exists(), "not rescue's turn: the approved video waits")
        self.assertNotEqual(state["uploads"][-1]["mode"], "rescue")

    def test_a_failed_reel_does_not_lose_the_run(self):
        def boom(*a):
            raise RuntimeError("instagram down")
        with mock.patch.object(autopilot, "DRY_RUN", False), \
             mock.patch.object(autopilot, "upload_youtube", lambda v, m, n: "yt123"), \
             mock.patch.object(autopilot, "upload_tiktok", lambda v, m, n: "pub1"), \
             mock.patch.object(autopilot, "publish_instagram", boom), \
             mock.patch.object(buffer, "enabled", lambda: False):
            state = {"topics": {}, "uploads": []}
            autopilot.run_niche(NICHE, state)
        self.assertEqual(state["uploads"][-1]["youtube"], "yt123")
        self.assertFalse(state["uploads"][-1]["instagram"])

class InstagramTest(unittest.TestCase):
    def test_off_unless_the_niche_names_its_channel(self):
        with mock.patch.object(buffer, "enabled", lambda: True), \
             mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BUFFER_CHANNEL_ID_IG_CODEAZ", None)
            self.assertIsNone(autopilot.publish_instagram("v.mp4", {}, NICHE, "cap"))

    def test_posts_a_reel_shared_to_feed_and_disclosed_as_ai(self):
        sent = {}
        def gql(query, variables=None):
            sent.update(variables["input"])
            return {"createPost": {"__typename": "PostActionSuccess", "post": {"id": "p1"}}}
        with mock.patch.object(buffer, "enabled", lambda: True), \
             mock.patch.object(buffer, "gql", gql), \
             mock.patch.object(buffer, "host_file", lambda p: "https://x/v.mp4"), \
             mock.patch.dict(os.environ, {"BUFFER_CHANNEL_ID_IG_CODEAZ": "ig-chan"}):
            post = autopilot.publish_instagram("v.mp4", {}, NICHE, "caption")
        self.assertEqual(post, "p1")
        self.assertEqual(sent["channelId"], "ig-chan")
        self.assertEqual(sent["metadata"],
                         {"instagram": {"type": "reel", "shouldShareToFeed": True,
                                        "isAiGenerated": True}})
        self.assertEqual(sent["assets"], [{"video": {"url": "https://x/v.mp4"}}])

    def test_one_upload_serves_tiktok_and_instagram(self):
        buffer._hosted.clear()
        uploads = []
        with mock.patch.object(buffer, "_release",
                               lambda r, t: {"upload_url": "https://u{?name}", "assets": []}), \
             mock.patch.object(buffer, "_prune", lambda *a, **k: None), \
             mock.patch.object(buffer, "_gh_api",
                               lambda *a, **k: (uploads.append(1), Response(
                                   payload={"browser_download_url": "https://dl"}))[1]):
            with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
                a = buffer.host_file(f.name, token="t", repo="o/r")
                b = buffer.host_file(f.name, token="t", repo="o/r")
        self.assertEqual((a, b, len(uploads)), ("https://dl", "https://dl", 1))
        buffer._hosted.clear()


class LinkedInTest(unittest.TestCase):
    def test_off_unless_the_niche_names_its_page(self):
        with mock.patch.object(buffer, "enabled", lambda: True):
            os.environ.pop("BUFFER_CHANNEL_ID_LI_CODEAZ", None)
            self.assertIsNone(autopilot.publish_linkedin("v.mp4", {}, NICHE, "cap"))

    def test_link_moves_to_the_first_comment_and_tags_are_trimmed(self):
        caption = ("Your app fails silently\n\nWhy it happens.\n\nBuilt your app with Lovable? "
                   "Get it audited: https://rescue.codeaz.org\n\n#a #b #c #d #e")
        sent = {}
        def gql(query, variables=None):
            sent.update(variables["input"])
            return {"createPost": {"__typename": "PostActionSuccess", "post": {"id": "li1"}}}
        with mock.patch.object(buffer, "enabled", lambda: True), \
             mock.patch.object(buffer, "gql", gql), \
             mock.patch.object(buffer, "host_file", lambda p: "https://x/v.mp4"), \
             mock.patch.dict(os.environ, {"BUFFER_CHANNEL_ID_LI_CODEAZ": "li-page"}):
            post = autopilot.publish_linkedin("v.mp4", {}, NICHE, caption)
        self.assertEqual(post, "li1")
        self.assertEqual(sent["channelId"], "li-page")
        # Buffer's free plan rejects firstComment, so the link rides in the post body,
        # on its own line above the three tags.
        self.assertEqual(sent["metadata"], {"linkedin": {}})
        self.assertIn("Get it audited\n\nhttps://rescue.codeaz.org\n\n#a #b #c", sent["text"])
        self.assertEqual(sent["text"].count("https://"), 1)

    def test_first_comment_when_the_plan_allows_it(self):
        sent = {}
        def gql(query, variables=None):
            sent.update(variables["input"])
            return {"createPost": {"__typename": "PostActionSuccess", "post": {"id": "li2"}}}
        with mock.patch.object(buffer, "gql", gql), \
             mock.patch.object(buffer, "host_file", lambda p: "https://x/v.mp4"), \
             mock.patch.dict(os.environ, {"BUFFER_LINKEDIN_FIRST_COMMENT": "1"}):
            buffer.publish_linkedin("v.mp4", "Body https://rescue.codeaz.org\n\n#a", "li-page")
        self.assertEqual(sent["metadata"], {"linkedin": {"firstComment": "https://rescue.codeaz.org"}})
        self.assertNotIn("http", sent["text"])


class ExplainerQueueTest(unittest.TestCase):
    """Videos in queue/explainers go first; the autopilot's own only when none waits."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.queue, self.out = self.root / "explainers", self.root / "out"
        self.queue.mkdir(); self.out.mkdir()
        self.own, self.sent = [], []

    def item(self, name, **extra):
        d = self.queue / name
        d.mkdir()
        (d / "scenes.js").write_text("")
        (d / "video.json").write_text(json.dumps({
            "title": f"Title {name}", "description": "Why? Because.", "hashtags": ["#ai"],
            "question": "why", "scenes": [{"id": "a", "say": "Hello there."}], **extra}))
        return d

    def run_once(self, state, render=None, dry=False, **patches):
        def make(item, out):
            Path(out).write_bytes(item.name.encode()); return out
        def own(*a, **k):
            self.own.append(1); raise RuntimeError("own video")
        def send(where, answer):
            return lambda v, *a: self.sent.append((where, Path(v).read_bytes().decode())) or answer
        base = dict(DRY_RUN=dry, OUT_DIR=self.out, STATE_FILE=self.root / "posted.json",
                    niche_is_ready=lambda n: True, log=lambda m: None, pick_topic=own,
                    check_rendered_video=lambda p, s: 40, write_pending_captions=lambda s: None,
                    upload_youtube=send("youtube", "yt1"), upload_tiktok=send("tiktok", "t1"),
                    publish_instagram=send("instagram", "i1"), publish_linkedin=send("linkedin", "l1"))
        with mock.patch.multiple(autopilot, **{**base, **patches}), \
             mock.patch.object(explainer_queue, "QUEUE_DIR", self.queue), \
             mock.patch.object(explainer_queue, "fetch", render or make), \
             mock.patch.object(buffer, "enabled", lambda: False):
            autopilot.run_niche(NICHE, state)

    def test_the_lowest_number_goes_out_everywhere_and_nothing_else_is_made(self):
        first, second = self.item("01-a"), self.item("02-b")
        state = {"topics": {}, "uploads": [], "modes": {"codeaz": ["rescue"]}}
        self.run_once(state)
        self.assertEqual(self.sent, [(p, "01-a") for p in ("youtube", "tiktok", "instagram", "linkedin")])
        self.assertEqual(self.own, [], "a waiting video means the autopilot makes none")
        self.assertFalse(first.exists()); self.assertTrue(second.exists())
        entry = state["uploads"][-1]
        self.assertEqual((entry["mode"], entry["youtube"], entry["linkedin"]), ("explainer", "yt1", True))
        self.assertEqual(state["modes"], {"codeaz": ["rescue"]}, "the autopilot's rotation is untouched")
        self.assertIn("Title 01-a", state["topics"]["codeaz"])

    def test_an_empty_queue_lets_the_autopilot_make_its_own(self):
        with self.assertRaisesRegex(RuntimeError, "own video"):
            self.run_once({"topics": {}, "uploads": []})
        self.assertEqual(self.own, [1])

    def test_a_broken_video_is_marked_and_the_next_one_goes_out(self):
        broken = self.item("01-a"); self.item("02-b")
        def render(item, out):
            if item.name == "01-a": raise RuntimeError("scenes.js: x is not defined")
            Path(out).write_bytes(b"02-b"); return out
        self.run_once({"topics": {}, "uploads": []}, render=render)
        self.assertEqual(self.sent[0], ("youtube", "02-b"))
        self.assertIn("x is not defined", json.loads((broken / "video.json").read_text())["problem"])

    def test_a_failed_upload_keeps_the_video_and_does_not_render_twice(self):
        item, renders = self.item("01-a"), []
        def render(i, out):
            renders.append(1); Path(out).write_bytes(b"01-a"); return out
        def down(*a): raise RuntimeError("youtube down")
        state = {"topics": {}, "uploads": []}
        with self.assertRaisesRegex(RuntimeError, "youtube down"):
            self.run_once(state, render=render, upload_youtube=down)
        self.assertTrue(item.exists()); self.assertEqual(state["uploads"], [])
        self.run_once(state, render=render)
        self.assertEqual(renders, [1]); self.assertFalse(item.exists())

    def test_one_platform_down_never_posts_the_video_twice(self):
        item = self.item("01-a")
        def down(*a): raise RuntimeError("down")
        state = {"topics": {}, "uploads": []}
        self.run_once(state, publish_instagram=down)
        self.assertFalse(item.exists())
        self.assertFalse(state["uploads"][0]["instagram"]); self.assertTrue(state["uploads"][0]["linkedin"])

    def test_a_dry_run_publishes_nothing_and_leaves_the_queue_alone(self):
        item, state = self.item("01-a"), {"topics": {}, "uploads": []}
        self.run_once(state, dry=True)
        self.assertEqual((self.sent, state["uploads"]), ([], []))
        self.assertTrue(item.exists()); self.assertTrue((self.out / "01-a.mp4").exists())

    def test_the_page_lists_what_is_next_and_what_is_stuck(self):
        from datetime import datetime, timezone
        self.item("01-a"); self.item("02-b", problem="RuntimeError: bad"); self.item("03-c")
        flow = self.root / "flow.yml"; flow.write_text('- cron: "0 1 * * *"\n- cron: "0 9 * * *"\n')
        now = datetime(2026, 12, 27, 20, 0, tzinfo=timezone.utc)
        text = explainer_queue.page([{"niche": "codeaz", "title": "Old", "youtube": "x", "mode": "explainer", "ts": "2026-12-27T01:05:00"}],
                                    now=now, folder=self.queue, workflow=flow)
        self.assertIn("**2 videos waiting.**", text)
        self.assertRegex(text, r"\| 1 \| \[Title 01-a\].*Mon 28 Dec, 03:00")
        self.assertRegex(text, r"\| 2 \| \[Title 03-c\].*Mon 28 Dec, 11:00")
        self.assertIn("## Needs fixing", text); self.assertIn("RuntimeError: bad", text)
        self.assertIn("| Queue |", text)

    def test_the_reviewed_file_is_used_and_an_edit_makes_it_stale(self):
        item, out = self.item("01-a"), self.out / "v.mp4"
        name = explainer_queue.file_name(item)
        explainer_queue.note_problem(item, "RuntimeError: x")
        self.assertEqual(explainer_queue.file_name(item), name, "a noted problem is not an edit")
        (item / "scenes.js").write_text("changed")
        self.assertNotEqual(explainer_queue.file_name(item), name)
        with mock.patch.object(explainer_queue.urllib.request, "urlretrieve", lambda u, p: Path(p).write_bytes(b"reviewed")), \
             mock.patch.object(explainer_queue, "render", side_effect=AssertionError("must not render")):
            explainer_queue.fetch(item, out)
        self.assertEqual(out.read_bytes(), b"reviewed")
        with mock.patch.object(explainer_queue.urllib.request, "urlretrieve", side_effect=OSError("404")), \
             mock.patch.object(explainer_queue, "render", lambda i, o: "fresh"):
            self.assertEqual(explainer_queue.fetch(item, out), "fresh")

    def test_the_page_can_remove_reorder_and_restore(self):
        for n in ("01-a", "02-b", "03-c"): self.item(n)
        names = lambda: [i.name for i, _ in explainer_queue.waiting()]
        with mock.patch.object(explainer_queue, "QUEUE_DIR", self.queue), \
             mock.patch.object(explainer_queue, "REMOVED_DIR", self.root / "removed"):
            before = explainer_queue.file_name(self.queue / "03-c")
            self.assertIn("goes out next", explainer_queue.apply("queue: next 03-c"))
            self.assertEqual(names(), ["03-c", "01-a", "02-b"])
            self.assertEqual(explainer_queue.file_name(self.queue / "03-c"), before, "moving is not an edit")
            explainer_queue.apply("queue: next 02-b")
            self.assertEqual(names(), ["02-b", "03-c", "01-a"])
            explainer_queue.apply("queue: remove 02-b")
            self.assertEqual(names(), ["03-c", "01-a"])
            explainer_queue.apply("queue: restore 02-b")
            self.assertEqual(names(), ["03-c", "01-a", "02-b"])
            for bad in ("queue: remove ../../etc", "queue: remove 09-none", "queue: publish 01-a",
                        "queue: remove 01-a; rm -rf /", "hello"):
                with self.assertRaises(ValueError): explainer_queue.apply(bad)
            self.assertEqual(len(names()), 3)

    def test_words_get_their_times_from_the_voice(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest('numpy lives in the explainer venv')
        sys.path.insert(0, str(Path(__file__).parent / 'explainer'))
        import render
        marks = [[0.1, 'Edit'], [0.5, 'Button'], [0.9, 'tsx'], [1.4, '17']]
        self.assertEqual(render.word_times('Edit Button.tsx, 17.', 2, marks, lead=0),
                         [['Edit', 0.1], ['Button.tsx,', 0.5], ['17.', 1.4]])
        import numpy as np
        rate, tone = render.RATE, np.full(render.RATE * 4, .5, np.float32)
        said = [[0.2, 'One'], [0.6, 'two'], [2.0, 'Three']]
        with mock.patch.object(render, 'speak', lambda *a: (tone, said)):
            (a, am), (b, bm) = render.speak_lines(['One two.', 'Three.'], 'v')
        self.assertAlmostEqual(len(a) / rate, 1.8, places=2)
        self.assertAlmostEqual(am[1][0], 0.45, places=3); self.assertAlmostEqual(bm[0][0], 0.05, places=3)
        guessed = render.word_times('One two.', 2, [], lead=0)
        self.assertEqual(guessed[0], ['One', 0.0]); self.assertGreater(guessed[1][1], 0.5)

    def test_every_waiting_video_in_the_repo_is_complete(self):
        root = Path(explainer_queue.__file__).parent / "queue" / "explainers"
        for item, video in explainer_queue.waiting(folder=root):
            self.assertTrue(video["title"] and len(video["title"]) <= 100, item.name)
            self.assertTrue(video["hashtags"] and video["sources"], item.name)
            self.assertTrue((item / "preview.jpg").exists(), item.name)
            drawn = (item / "scenes.js").read_text()
            for s in video["scenes"]:
                self.assertTrue(f"scene('{s['id']}'" in drawn or f"W.play('{s['id']}'" in drawn, f"{item.name}: {s['id']}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
