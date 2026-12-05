import base64
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import Mock, patch

import tp_review
from ep_review_scope import PullSnapshot, ReviewReadError, ReviewSkipped
from tp_hooks import SCORE_COMMENT_TAG, TestPlanHooks


BOT = "github-actions[bot]"


class TestPlanCommentTests(unittest.TestCase):
    def setUp(self):
        self.hooks = TestPlanHooks(
            repo="test/repo", skills_path="/tmp", shadow=False,
        )
        self.body = f"## Test Plan Review: TP-42\n{SCORE_COMMENT_TAG}\n"

    @staticmethod
    def _response(*comments):
        return "\n".join(json.dumps(comment) for comment in comments)

    @staticmethod
    def _metadata_response(*comments):
        candidates = []
        for comment in comments:
            if comment["user"]["login"] != BOT:
                continue
            body = comment.get("body") or ""
            if SCORE_COMMENT_TAG in body:
                kind = "preferred"
            elif body.lstrip().startswith("## Test Plan Review:"):
                kind = "fallback"
            else:
                continue
            candidates.append({
                "id": comment["id"],
                "user": comment["user"],
                "created_at": comment["created_at"],
                "candidate_kind": kind,
            })
        return TestPlanCommentTests._response(*candidates)

    @staticmethod
    def _comment(comment_id, body, created_at="2026-09-14T00:00:00Z",
                 login=BOT):
        return {
            "id": comment_id,
            "user": {"login": login},
            "body": body,
            "created_at": created_at,
        }

    def test_find_score_comment_uses_bot_and_stable_marker(self):
        human = self._comment(1, self.body, login="developer")
        unrelated_bot = self._comment(
            2, "## Test Plan Review: old", created_at="2026-09-16T00:00:00Z",
        )
        canonical = self._comment(3, self.body, created_at="2026-09-15T00:00:00Z")

        with patch.object(
            self.hooks, "_gh", side_effect=[
                self._metadata_response(human, unrelated_bot, canonical),
                self._response(canonical),
            ],
        ) as gh:
            found = self.hooks._find_score_comment("42")

        self.assertEqual(found["id"], 3)
        args = gh.call_args_list[0].args[0]
        self.assertIn("issues/42/comments?per_page=100", args[1])
        self.assertIn("--paginate", args)
        self.assertIn("--jq", args)
        self.assertIn("max_by(.created_at)", args[args.index("--jq") + 1])

    def test_legacy_bot_comment_is_adopted_and_updated(self):
        legacy = self._comment(9, "## Test Plan Review: [TP-42]\n<!-- sha:abc12345 -->")
        captured = {}

        def fake_gh(args, check=False):
            if args[0] == "api" and "issues/42/comments?per_page=100" in args[1]:
                return self._metadata_response(legacy)
            if args[0] == "api" and "issues/comments/9" in args[1]:
                return self._response(legacy)
            captured["path"] = Path(args[args.index("-F") + 1].split("@", 1)[1])
            captured["body"] = captured["path"].read_text()
            return ""

        with patch.object(
            self.hooks, "_gh", side_effect=fake_gh,
        ):
            updated = self.hooks._upsert_score_comment("42", self.body)
        self.assertTrue(updated)
        self.assertIn(SCORE_COMMENT_TAG, captured["body"])
        self.assertFalse(captured["path"].exists())

    @unittest.skipUnless(shutil.which("jq"), "jq is required for filter integration")
    def test_generated_page_filter_executes_without_comment_bodies(self):
        canonical = self._comment(3, self.body)
        captured = {}

        def fake_gh(args, check=False):
            if "issues/42/comments?per_page=100" in args[1]:
                captured["filter"] = args[args.index("--jq") + 1]
                return self._metadata_response(canonical)
            return self._response(canonical)

        with patch.object(self.hooks, "_gh", side_effect=fake_gh):
            self.hooks._find_score_comment("42")

        page = [canonical]
        result = subprocess.run(
            ["jq", "-r", "-c", captured["filter"]],
            input=json.dumps(page), capture_output=True, text=True, check=True,
        )
        output = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(output[0]["id"], 3)
        self.assertEqual(output[0]["user"], {"login": BOT})
        self.assertEqual(output[0]["candidate_kind"], "preferred")
        self.assertNotIn("body", output[0])

    def test_creates_comment_when_no_score_comment_exists(self):
        captured = {}

        def fake_gh(args, check=False):
            if args[0] == "api":
                return ""
            captured["args"] = args
            captured["path"] = Path(args[args.index("--body-file") + 1])
            captured["body"] = captured["path"].read_text()
            return ""

        with patch.object(self.hooks, "_gh", side_effect=fake_gh):
            updated = self.hooks._upsert_score_comment("42", self.body)

        self.assertFalse(updated)
        self.assertEqual(captured["args"][:2], ["pr", "comment"])
        self.assertIn(SCORE_COMMENT_TAG, captured["body"])
        self.assertFalse(captured["path"].exists())

    def test_updates_existing_comment_in_place(self):
        existing = self._comment(23, self.body)
        calls = []
        captured = {}

        def fake_gh(args, check=False):
            calls.append(args)
            if args[0] == "api" and "issues/42/comments?per_page=100" in args[1]:
                return self._metadata_response(existing)
            if args[0] == "api" and "issues/comments/23" in args[1]:
                return self._response(existing)
            captured["path"] = Path(args[args.index("-F") + 1].split("@", 1)[1])
            return ""

        with patch.object(self.hooks, "_gh", side_effect=fake_gh):
            updated = self.hooks._upsert_score_comment("42", self.body)

        self.assertTrue(updated)
        self.assertTrue(any("PATCH" in call for call in calls))
        patch_call = next(call for call in calls if "PATCH" in call)
        self.assertIn("issues/comments/23", " ".join(patch_call))
        self.assertFalse(any(call[:2] == ["pr", "comment"] for call in calls))
        self.assertFalse(captured["path"].exists())

    def test_failed_update_cleans_up_comment_file(self):
        existing = self._comment(23, self.body)
        captured = {}

        def fake_gh(args, check=False):
            if args[0] == "api" and "issues/42/comments?per_page=100" in args[1]:
                return self._metadata_response(existing)
            if args[0] == "api" and "issues/comments/23" in args[1]:
                return self._response(existing)
            captured["path"] = Path(args[args.index("-F") + 1].split("@", 1)[1])
            raise RuntimeError("GitHub unavailable")

        with patch.object(self.hooks, "_gh", side_effect=fake_gh):
            with self.assertRaises(RuntimeError):
                self.hooks._upsert_score_comment("42", self.body)

        self.assertFalse(captured["path"].exists())

    def test_same_sha_is_skipped_and_changed_sha_is_scored(self):
        body = f"{self.body}<!-- sha:abc12345 -->"
        existing = self._comment(23, body)
        def fake_gh(args, check=False):
            if "issues/42/comments?per_page=100" in args[1]:
                return self._metadata_response(existing)
            if "issues/comments/23" in args[1]:
                return self._response(existing)
            return ""

        with patch.object(self.hooks, "_gh", side_effect=fake_gh):
            same_sha = self.hooks.check_already_scored(
                "TP-42", {"headRefOid": "abc12345deadbeef"},
                mode="resolve", work_dir=tempfile.gettempdir(),
            )
            changed_sha = self.hooks.check_already_scored(
                "TP-42", {"headRefOid": "fedcba98deadbeef"},
                mode="resolve", work_dir=tempfile.gettempdir(),
            )

        self.assertIn("labels need manual verification", same_sha)
        self.assertIsNone(changed_sha)


class ScoreRecoveryTests(unittest.TestCase):
    HEAD = "a" * 40
    BASE = "b" * 40
    SNAPSHOT = PullSnapshot(HEAD, BASE, "main", 1)
    TICKET = {"headRefOid": HEAD}

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.work_dir = Path(directory) / "workdir-test-plan-score"
        self.enterContext(chdir(directory))
        self.enterContext(patch.dict(os.environ, {
            "GITHUB_STEP_SUMMARY": str(Path(directory) / "step-summary.md"),
        }))
        self.comment = None
        self.labels = set()
        self.writes = []
        self.fail_label = None
        self.current = Mock(side_effect=lambda: {"labels": [{"name": name} for name in self.labels]})

    def _gh(self, args, check=False):
        if args[0] == "api" and "issues/42/comments?" in args[1]:
            return TestPlanCommentTests._metadata_response(self.comment) if self.comment else ""
        if args[:2] == ["api", "repos/test/repo/issues/comments/17"]:
            return TestPlanCommentTests._response(self.comment)
        if args[:2] == ["pr", "comment"]:
            self.assertTrue(check)
            body = Path(args[args.index("--body-file") + 1]).read_text()
            self.comment = TestPlanCommentTests._comment(17, body)
            self.writes.append("comment")
            return ""
        if args[:2] == ["pr", "edit"]:
            self.assertTrue(check)
            label = args[args.index("--add-label") + 1]
            self.writes.append(label)
            if label == self.fail_label:
                raise RuntimeError("label write failed")
            self.labels.add(label)
            return ""
        self.fail(f"Unexpected offline command: {args}")

    def _hooks(self, *, snapshot=None, shadow=False):
        return TestPlanHooks(repo="test/repo", skills_path="/tmp", shadow=shadow,
                             ensure_current=self.current, review_snapshot=snapshot or self.SNAPSHOT)

    def _retry(self, hooks):
        with patch.object(hooks, "_gh", side_effect=self._gh):
            return hooks.check_already_scored("TP-42", self.TICKET, "resolve", self.work_dir)

    def _score(self, hooks, verdict):
        rubric = {"verdict": verdict, "scores": {
            "specificity": 2, "grounding": 2, "scope_fidelity": 2,
            "actionability": 2, "consistency": 2,
        }}
        with patch.object(hooks, "_gh", side_effect=self._gh), \
                patch.object(hooks, "write_context"), \
                patch.object(tp_review, "render_prompt", return_value="rubric"), \
                patch.object(tp_review, "request_verdict", return_value=(rubric, {})) as model:
            tp_review.run_review(hooks, "test-plan-score", "TP-42", self.TICKET, self.work_dir,
                                 model="fixture")
        return model.call_count

    def test_interrupted_score_is_repaired_once_without_comment_or_model_retry(self):
        policy = ["test-plan-scored", "test-plan-human-sign-off"]
        for interrupted in range(len(policy)):
            with self.subTest(label=policy[interrupted]):
                self.comment = None
                self.labels.clear()
                self.writes.clear()
                self.fail_label = policy[interrupted]
                hooks = self._hooks()
                self.assertEqual(self._score(hooks, "Ready"), 1)
                self.assertIs(hooks.publication_failed, True)
                self.assertEqual(self.writes, ["comment", *policy])
                self.assertEqual(self.labels, set(policy) - {policy[interrupted]})
                self.assertIn("test-plan-review-bot:result:v1", self.comment["body"])
                self.fail_label = None
                self.writes.clear()

                self.assertEqual(self._score(self._hooks(), "Ready"), 0)
                self.assertEqual(self.writes, [policy[interrupted]])
                self.assertEqual(self.labels, set(policy))
                self.writes.clear()
                self.assertEqual(self._score(self._hooks(), "Ready"), 0)
                self.assertEqual(self.writes, [])

    def test_label_policy_is_shared_for_first_score_and_retry(self):
        for verdict, expected in (("Revise", ["test-plan-scored"]),
                                  ("Rework", ["test-plan-scored", "test-plan-rubric-fail"])):
            with self.subTest(verdict=verdict):
                self.comment = None
                self.labels.clear()
                self.writes.clear()
                self.assertEqual(self._score(self._hooks(), verdict), 1)
                self.assertEqual(self.writes, ["comment", *expected])
                self.labels.clear()
                self.writes.clear()
                self.assertEqual(self._score(self._hooks(), verdict), 0)
                self.assertEqual(self.writes, expected)

    def test_recovery_label_failure_remains_fatal_and_retryable(self):
        self._score(self._hooks(), "Ready")
        self.labels.clear()
        self.writes.clear()
        self.fail_label = "test-plan-scored"
        with self.assertRaisesRegex(RuntimeError, "label write failed"):
            self._retry(self._hooks())
        self.assertEqual(self.writes, ["test-plan-scored"])
        self.fail_label = None
        self.writes.clear()
        self.assertIsNotNone(self._retry(self._hooks()))
        self.assertEqual(self.writes, ["test-plan-scored", "test-plan-human-sign-off"])

    def test_recovery_timeout_remains_fatal(self):
        self._score(self._hooks(), "Ready")
        self.labels.clear()
        timeout = subprocess.TimeoutExpired(["gh", "dummy-command"], 120)
        hooks = self._hooks()
        with patch.object(hooks, "_gh", side_effect=timeout) as mutation:
            with self.assertRaises(subprocess.TimeoutExpired) as caught:
                hooks._publish_score_labels("42", "Ready")
        self.assertIs(caught.exception, timeout)
        mutation.assert_called_once()
        self.assertIs(hooks.publication_failed, False)

    def test_failed_same_revision_recovery_preserves_prior_outputs(self):
        hooks = self._hooks()
        self._score(hooks, "Ready")
        with tempfile.TemporaryDirectory() as directory:
            work_dir = Path(directory) / "review"
            work_dir.mkdir()
            for filename in ("verdict.json", "testplan-output.md"):
                (work_dir / filename).write_text("preceding output")
            failure = ReviewReadError("dummy read failure")
            self.labels.clear()
            self.current.side_effect = failure
            with patch.object(hooks, "_gh", side_effect=self._gh), patch.object(
                tp_review, "complete", side_effect=AssertionError("Unexpected model call"),
            ):
                with self.assertRaises(ReviewReadError) as caught:
                    tp_review.run_review(hooks, "test-plan-score", "TP-42", self.TICKET,
                                         work_dir, model="fixture")
            self.assertIs(caught.exception, failure)
            for filename in ("verdict.json", "testplan-output.md"):
                self.assertTrue((work_dir / filename).exists())
                self.assertEqual((work_dir / filename).read_text(), "preceding output")

    def test_nonfatal_publication_does_not_swallow_currentness_failures(self):
        for error in (ReviewSkipped("PR moved"), ReviewReadError("invalid PR labels"),
                      subprocess.TimeoutExpired(["gh", "dummy-read"], 120)):
            with self.subTest(error=type(error)):
                self.labels.clear()
                self.writes.clear()
                self.current.side_effect = [{"labels": []}, error]
                hooks = self._hooks()
                with patch.object(hooks, "_gh", side_effect=self._gh):
                    with self.assertRaises(type(error)) as caught:
                        hooks._publish_score_labels("42", "Ready", nonfatal=True)
                self.assertIs(caught.exception, error)
                self.assertEqual(self.writes, ["test-plan-scored"])
                self.assertIs(hooks.publication_failed, False)

    def test_invalid_model_verdict_cannot_publish(self):
        with self.assertRaisesRegex(ValueError, "verdict must be"):
            self._score(self._hooks(), "Needs discussion")
        self.assertEqual(self.writes, [])

    def test_only_a_canonical_exact_revision_record_can_repair_labels(self):
        self._score(self._hooks(), "Ready")
        canonical = self.comment["body"]
        self.labels.clear()
        self.writes.clear()
        cases = (
            (canonical, "another-bot[bot]", None),
            (canonical.replace("## Test Plan Review:", "## Status:"), BOT, None),
            (canonical.replace(SCORE_COMMENT_TAG, "<!-- another status -->"), BOT, None),
            (canonical.replace(" Ready -->", " Unknown -->"), BOT, "manual verification"),
            (f"## Test Plan Review: TP-42\n{SCORE_COMMENT_TAG}\n<!-- sha:{self.HEAD[:8]} -->",
             BOT, "manual verification"),
            (f"## Test Plan Review: TP-42\n<!-- sha:{self.HEAD[:8]} -->",
             BOT, "manual verification"),
        )
        for body, login, expected in cases:
            with self.subTest(login=login, expected=expected):
                self.comment = TestPlanCommentTests._comment(17, body, login=login)
                outcome = self._retry(self._hooks())
                if expected:
                    self.assertIn(expected, outcome)
                else:
                    self.assertIsNone(outcome)
                self.assertEqual(self.writes, [])
        self.comment = TestPlanCommentTests._comment(17, canonical)
        self.assertIn("manual verification", self._retry(
            self._hooks(snapshot=PullSnapshot(self.HEAD, "c" * 40, "main", 1)),
        ))
        self.assertEqual(self.writes, [])

    def test_score_entrypoint_uses_live_labels_and_keeps_the_base_only_skip(self):
        for shadow, manual, base, expected in (
            (False, False, self.BASE, ["test-plan-human-sign-off"]),
            (False, True, self.BASE, ["reaction", "test-plan-human-sign-off"]),
            (True, False, self.BASE, []),
            (False, False, "c" * 40, []),
        ):
            with self.subTest(shadow=shadow, manual=manual, base=base):
                self.comment = None
                self.labels.clear()
                self._score(self._hooks(), "Ready")
                self.labels = {"test-plan-scored"}
                self.writes.clear()
                path = "enhancements/example/TestPlan.md"

                def gh(args, check=True):
                    if args == ["api", "repos/test/repo/pulls/42"]:
                        return json.dumps({
                            "head": {"sha": self.HEAD, "repo": {"full_name": "test/repo"}},
                            "base": {"sha": base, "ref": "main"}, "changed_files": 1,
                            "labels": [{"name": name} for name in self.labels],
                        })
                    if args == ["api", "repos/test/repo/pulls/42/files?per_page=100",
                                "--paginate", "--slurp"]:
                        return json.dumps([[{"filename": path, "status": "modified", "changes": 1}]])
                    if args == ["api", "repos/test/repo/issues/comments/123/reactions",
                                "-f", "content=eyes", "--silent"]:
                        self.writes.append("reaction")
                        return ""
                    if args == ["api", "-X", "GET", f"repos/test/repo/contents/{path}?ref={self.HEAD}"]:
                        return json.dumps({"encoding": "base64", "content": "cGxhbg==", "sha": "blob"})
                    if args[:3] == ["api", "-X", "GET"] and not check:
                        return ""
                    self.fail(f"Unexpected offline read: {args}")

                env = {"PR_NUMBER": "42", "PR_HEAD_SHA": self.HEAD, "MODE": "score",
                       "TP_SHADOW": str(shadow).lower()}
                if manual:
                    env["REVIEW_COMMENT_ID"] = "123"
                with patch.dict(os.environ, env, clear=True), patch.object(tp_review, "REPO", "test/repo"), \
                        patch.object(tp_review, "gh", side_effect=gh), \
                        patch.object(TestPlanHooks, "_gh", side_effect=self._gh), \
                        patch.object(tp_review, "request_verdict", side_effect=AssertionError("model retry")):
                    tp_review.main()
                self.assertEqual(self.writes, expected)

    def test_no_retry_writes_when_shadow_or_currentness_is_unavailable(self):
        self._score(self._hooks(), "Ready")
        self.labels.clear()
        self.writes.clear()
        self.assertIsNotNone(self._retry(self._hooks(shadow=True)))
        for error in (ReviewReadError("GitHub unavailable"), ReviewSkipped("PR moved")):
            with self.subTest(error=error):
                self.current.side_effect = error
                with self.assertRaises(type(error)):
                    self._retry(self._hooks())
        self.current.side_effect = None
        self.current.return_value = {"labels": None}
        with self.assertRaisesRegex(ReviewReadError, "invalid PR labels"):
            self._retry(self._hooks())
        self.assertEqual(self.writes, [])


class ApplyScoreTests(unittest.TestCase):
    def test_label_failures_report_failure_without_changing_hook_returns(self):
        for verdict in ("Ready", "Rework"):
            for failed_edit in (0, 1, None):
                with self.subTest(verdict=verdict, failed_edit=failed_edit):
                    hooks = TestPlanHooks(repo="test/repo", skills_path="/tmp")
                    responses = [subprocess.CompletedProcess(
                        ["gh"], 1 if index == failed_edit else 0,
                        stdout="", stderr="label-failure-sentinel",
                    ) for index in range(2)]
                    warning = io.StringIO()
                    with patch.object(hooks, "_upsert_score_comment") as comment, patch(
                        "tp_hooks.subprocess.run", side_effect=responses,
                    ) as run, patch("sys.stderr", warning):
                        result = hooks.apply_labels(
                            "TP-42", {"verdict": verdict}, "resolve", "/tmp",
                            ticket={"_skill_name": "test-plan-score"},
                        )
                    self.assertIsNone(result)
                    self.assertIs(hooks.publication_failed, failed_edit is not None)
                    comment.assert_called_once()
                    self.assertEqual(run.call_count, 2)
                    if failed_edit is None:
                        self.assertEqual(warning.getvalue(), "")
                    else:
                        kind = "scored" if failed_edit == 0 else (
                            "human-sign-off" if verdict == "Ready" else "rubric-fail"
                        )
                        self.assertEqual(
                            warning.getvalue(),
                            f"  [TP-42] WARNING: Score label publication failed (kind={kind})\n",
                        )
                    self.assertNotIn("label-failure-sentinel", warning.getvalue())

    def test_custom_score_label_is_not_copied_to_warning(self):
        hooks = TestPlanHooks(
            repo="test/repo", skills_path="/tmp", scored_label="secret-label-sentinel",
        )
        warning = io.StringIO()
        with patch.object(hooks, "_upsert_score_comment"), patch(
            "tp_hooks.subprocess.run", return_value=subprocess.CompletedProcess(
                ["gh"], 1, stdout="", stderr="secret-error-sentinel",
            ),
        ) as run, patch("sys.stderr", warning):
            self.assertIsNone(hooks.apply_labels(
                "TP-42", {"verdict": "Revise"}, "resolve", "/tmp",
            ))
        run.assert_called_once()
        command, = run.call_args.args
        self.assertEqual(command[command.index("--add-label") + 1], "secret-label-sentinel")
        self.assertIs(hooks.publication_failed, True)
        self.assertEqual(warning.getvalue(),
                         "  [TP-42] WARNING: Score label publication failed (kind=scored)\n")

    def test_score_noop_and_shadow_do_not_report_publication_failure(self):
        for shadow, verdict in ((False, {}), (True, {"verdict": "Ready"})):
            with self.subTest(shadow=shadow):
                hooks = TestPlanHooks(repo="test/repo", skills_path="/tmp", shadow=shadow)
                hooks.publication_failed = True
                with patch.object(hooks, "_gh") as gh:
                    self.assertIsNone(hooks.apply_labels(
                        "TP-42", verdict, "resolve", "/tmp",
                        ticket={"_skill_name": "test-plan-score"},
                    ))
                gh.assert_not_called()
                self.assertIs(hooks.publication_failed, False)

    def test_apply_score_writes_marker_and_head_sha(self):
        hooks = TestPlanHooks(repo="test/repo", skills_path="/tmp", shadow=False)
        captured = {}
        verdict = {
            "verdict": "Rework",
            "scores": {
                "specificity": 1,
                "grounding": 1,
                "scope_fidelity": 1,
                "actionability": 1,
                "consistency": 1,
            },
            "criterionNotes": {},
            "findings": {"critical": [], "important": [], "suggestions": []},
        }

        def fake_gh(args, check=False):
            if args[0] == "api":
                return ""
            if args[:2] == ["pr", "comment"]:
                path = Path(args[args.index("--body-file") + 1])
                captured["path"] = path
                captured["body"] = path.read_text()
            return ""

        with patch.object(hooks, "_gh", side_effect=fake_gh):
            hooks._apply_score(
                "TP-42", verdict, tempfile.gettempdir(),
                ticket={"headRefOid": "abc12345deadbeef"},
            )

        self.assertIn(SCORE_COMMENT_TAG, captured["body"])
        self.assertIn("<!-- sha:abc12345 -->", captured["body"])
        self.assertFalse(captured["path"].exists())


class ApplyRespondTests(unittest.TestCase):
    def test_apply_respond_updates_only_the_testplan_via_contents_api(self):
        hooks = TestPlanHooks(
            repo="test/repo",
            skills_path="/tmp",
            shadow=False,
            pr_data={
                "head_repo": "test/repo",
                "head_branch": "test-plan/osac-42",
                "testplan_path": "enhancements/osac-42/TestPlan.md",
                "testplan_sha": "existing-file-sha",
            },
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "testplan-output.md"
            revised = "# Revised plan\n" + ("scenario details\n" * 50)
            output.write_text(revised)
            with patch.object(hooks, "_gh", return_value="") as gh:
                hooks._apply_respond(
                    "TP-42", {}, tmpdir,
                    ticket={"_ep_slug": "osac-42"},
                )

        args = gh.call_args.args[0]
        self.assertEqual(args[0:2], [
            "api", "repos/test/repo/contents/enhancements/osac-42/TestPlan.md"
        ])
        self.assertIn("PUT", args)
        self.assertIn("sha=existing-file-sha", args)
        self.assertIn("branch=test-plan/osac-42", args)
        encoded = args[args.index("-f", args.index("-f") + 1) + 1]
        self.assertEqual(base64.b64decode(encoded.removeprefix("content=")).decode(), revised)

    def test_apply_respond_does_not_try_to_write_a_fork(self):
        hooks = TestPlanHooks(
            repo="test/repo",
            skills_path="/tmp",
            shadow=False,
            pr_data={
                "head_repo": "contributor/repo",
                "head_branch": "test-plan/osac-42",
                "testplan_path": "enhancements/osac-42/TestPlan.md",
                "testplan_sha": "existing-file-sha",
            },
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / "testplan-output.md").write_text("x" * 600)
            with patch.object(hooks, "_gh") as gh:
                hooks._apply_respond(
                    "TP-42", {}, tmpdir,
                    ticket={"_ep_slug": "osac-42"},
                )
        gh.assert_not_called()


class ScoreRecoveryIsolationTests(unittest.TestCase):
    def test_recovery_fixture_preserves_ambient_workdir_and_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            ambient = Path(directory)
            (ambient / "workdir-test-plan-score").mkdir()
            (ambient / "workdir-test-plan-score" / "keep.txt").write_text("preceding output")
            summary = ambient / "summary.md"
            summary.write_text("preceding summary\n")
            before = {str(path.relative_to(ambient)): path.read_bytes()
                      for path in ambient.rglob("*") if path.is_file()}
            with chdir(ambient), patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}):
                fixture = ScoreRecoveryTests()
                try:
                    fixture.setUp()
                    with patch("tp_hooks.subprocess.run", side_effect=AssertionError(
                        "Unexpected GitHub command",
                    )):
                        fixture.test_score_entrypoint_uses_live_labels_and_keeps_the_base_only_skip()
                finally:
                    fixture.doCleanups()
                self.assertEqual(Path.cwd(), ambient)
            after = {str(path.relative_to(ambient)): path.read_bytes()
                     for path in ambient.rglob("*") if path.is_file()}
            self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
