"""Shared scope and entry-point regressions for OSAC-8587."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest import mock

import yaml

import ep_review
import ep_review_scope as scope
import tp_review
from ep_hooks import EPHooks
from tp_hooks import TestPlanHooks


HEAD = "a" * 40
BASE = "b" * 40
NEW_SHA = "c" * 40
EP = "enhancements/OSAC-1-example"
OTHER_EP = "enhancements/OSAC-2-other"
PLAN = f"{EP}/TeStPlAn.md"
PRD = f"{EP}/PRD.md"
DESIGN = f"{EP}/Design.md"
REPO = "test/repo"
NUMBER = "42"


def change(filename, status="added", **metadata):
    return {"filename": filename, "status": status, "changes": 1, **metadata}


def pr(count, *, head=HEAD, base=BASE, base_ref="main", head_repo=REPO):
    return {"head": {"sha": head, "repo": {"full_name": head_repo}},
            "base": {"sha": base, "ref": base_ref}, "changed_files": count}


def github(pages, *, before=None, after=None):
    metadata = pr(sum(len(page) for page in pages))
    snapshots = iter((before or metadata, after or metadata))
    endpoint = f"repos/{REPO}/pulls/{NUMBER}"

    def gh(args, **kwargs):
        if args == ["api", endpoint]:
            result = next(snapshots, after or metadata)
        elif args == ["api", f"{endpoint}/files?per_page=100", "--paginate", "--slurp"]:
            result = pages
        else:
            raise AssertionError(f"Unexpected gh call: {args}")
        return json.dumps(result)

    return mock.Mock(side_effect=gh)


class ScopeTests(unittest.TestCase):
    def load(self, gh, runner="tp", **kwargs):
        return scope.load_review_scope(gh, REPO, NUMBER, HEAD, runner, **kwargs)

    def test_duplicate_documents_of_each_kind(self):
        for first, second in ((PLAN, f"{EP}/testplan.md"),
                              (PRD, f"{EP}/prd.md"),
                              (DESIGN, f"{EP}/rEaDmE.mD")):
            with self.subTest(first=first, second=second):
                with self.assertRaisesRegex(scope.ReviewSkipped, "same kind") as error:
                    self.load(github([[change(first), change(second)]]))
                self.assertCountEqual(error.exception.paths, [first, second])

    def test_mixed_document_types_in_different_features(self):
        gh = github([[change(PLAN), change(f"{OTHER_EP}/design.md")]])
        with self.assertRaisesRegex(scope.ReviewSkipped, "multiple feature directories"):
            self.load(gh)

    def test_same_feature_bundle_is_eligible_in_both_runners(self):
        for runner in ("ep", "tp"):
            with self.subTest(runner=runner):
                gh = github([[change(PLAN), change(PRD), change(DESIGN)]])
                _, _, _, documents = self.load(gh, runner)
                self.assertEqual(documents, {"test plan": PLAN, "PRD": PRD, "design": DESIGN})

    def test_legacy_readme_counts_as_design_in_an_enhancement(self):
        legacy = f"{EP}/ReAdMe.mD"
        gh = github([[change(legacy), change("README.md"), change("docs/enhancements/design.md")]])
        _, _, _, documents = self.load(gh, "ep")
        self.assertEqual(documents, {"design": legacy})

    def test_nested_readmes_do_not_conflict_with_design_or_select_an_ep(self):
        nested = [change(f"{directory}/examples/ReAdMe.mD") for directory in (EP, OTHER_EP)]
        _, _, _, documents = self.load(github([[change(DESIGN), *nested]]), "ep")
        self.assertEqual(documents, {"design": DESIGN})
        with self.assertRaisesRegex(scope.ReviewSkipped, "no changed PRD or design"):
            self.load(github([nested]), "ep")

    def test_readme_rename_uses_destination_to_determine_review_kind(self):
        legacy = f"{EP}/ReAdMe.md"
        case_rename = change(legacy, "renamed", changes=0, previous_filename=f"{EP}/README.md")
        _, _, _, documents = self.load(github([[case_rename]]), "ep")
        self.assertEqual(documents, {"design": legacy})

        nested = change(f"{EP}/examples/README.md", "renamed", changes=0,
                        previous_filename=f"{EP}/docs/README.md")
        _, _, _, documents = self.load(github([[change(DESIGN), nested]]), "ep")
        self.assertEqual(documents, {"design": DESIGN})

    def test_deleted_unchanged_and_rename_source_do_not_count(self):
        gh = github([[
            change(f"{OTHER_EP}/testplan.md", "removed"),
            change(f"{OTHER_EP}/design.md", "unchanged"),
            change(f"{EP}/old-notes.md", "renamed", previous_filename=f"{OTHER_EP}/prd.md"),
            change(PLAN, "renamed", previous_filename=f"{OTHER_EP}/TestPlan.md"),
        ]])
        _, _, _, documents = self.load(gh)
        self.assertEqual(documents, {"test plan": PLAN})

    def test_rename_destination_can_make_a_bundle_ineligible(self):
        gh = github([[change(PLAN), change(f"{OTHER_EP}/design.md", "renamed",
                                           previous_filename=f"{EP}/notes.md")]])
        with self.assertRaisesRegex(scope.ReviewSkipped, "multiple feature directories"):
            self.load(gh)

    def test_rename_out_of_review_path_does_not_create_a_target(self):
        gh = github([[change(f"{EP}/notes.md", "renamed", previous_filename=PLAN)]])
        with self.assertRaisesRegex(scope.ReviewSkipped, "no changed test plan"):
            self.load(gh)

    def test_last_page_can_make_a_bundle_ineligible(self):
        page_one = [change(PLAN)] + [change(f"docs/file-{i}.md") for i in range(99)]
        gh = github([page_one, [change(f"{OTHER_EP}/Design.md")]])
        with self.assertRaisesRegex(scope.ReviewSkipped, "multiple feature directories"):
            self.load(gh)
        self.assertEqual(gh.call_count, 3)

    def test_rejects_incomplete_listing(self):
        gh = github([[change(PLAN)]], before=pr(2))
        with self.assertRaisesRegex(scope.ReviewSkipped, "received 1 of 2 files"):
            self.load(gh)

    def test_rejects_listing_at_or_above_cap_before_pagination(self):
        for count in (3000, 3001):
            gh = github([[]], before=pr(count))
            with self.assertRaisesRegex(scope.ReviewSkipped, "listing cap"):
                self.load(gh)
            gh.assert_called_once()

    def test_rejects_malformed_listing(self):
        for pages in ([change(PLAN)], [[None]], [[change(PLAN), change(PLAN)]],
                      [[change(PLAN, "unknown")]], [[change(PLAN, "renamed")]],
                      [[change(PLAN, changes=True)]], [[change(PLAN, patch=[])]],
                      [[change(PLAN)], []]):
            with self.subTest(pages=pages):
                gh = mock.Mock(side_effect=[json.dumps(pr(sum(len(p) for p in pages))),
                                            json.dumps(pages)])
                with self.assertRaisesRegex(scope.ReviewSkipped, "malformed"):
                    self.load(gh)

    def test_rejects_invalid_authoritative_count(self):
        for count in (False, "1", None, -1):
            gh = github([[change(PLAN)]], before=pr(count))
            with self.assertRaisesRegex(scope.ReviewSkipped, "invalid.*changed_files"):
                self.load(gh)
            gh.assert_called_once()

    def test_stale_head_before_listing_and_stale_checkout_base(self):
        gh = github([[change(PLAN)]], before=pr(1, head=NEW_SHA))
        with self.assertRaisesRegex(scope.ReviewSkipped, "PR head moved"):
            self.load(gh)
        gh.assert_called_once()

        gh = github([[change(PRD)]])
        with self.assertRaisesRegex(scope.ReviewSkipped, "PR base moved"):
            self.load(gh, "ep", base=(NEW_SHA, "main"))
        gh.assert_called_once()

    def test_stale_snapshot_after_listing(self):
        for after, message in ((pr(1, head=NEW_SHA), "PR head moved"),
                               (pr(1, base=NEW_SHA), "PR base changed"),
                               (pr(1, base_ref="stable"), "retargeted"),
                               (pr(2), "count changed")):
            with self.subTest(after=after):
                gh = github([[change(PLAN)]], after=after)
                with self.assertRaisesRegex(scope.ReviewSkipped, message):
                    self.load(gh)
                self.assertEqual(gh.call_count, 3)

    def test_preflight_base_and_count_must_match_runner_before_listing(self):
        preflight = scope.PullSnapshot(HEAD, BASE, "main", 2)
        for latest in (pr(2, base=NEW_SHA), pr(2, base_ref="stable"), pr(1)):
            with self.subTest(latest=latest):
                gh = github([[change(PLAN), change(PRD)]], before=latest)
                with self.assertRaises(scope.ReviewSkipped):
                    self.load(gh, preflight=preflight)
                gh.assert_called_once()

    def test_failed_pagination_cannot_supply_a_partial_result(self):
        error = subprocess.CalledProcessError(1, "gh", output=json.dumps([[change(PLAN)]]))
        gh = mock.Mock(side_effect=[json.dumps(pr(1)), error])
        with self.assertRaisesRegex(scope.ReviewReadError, "GitHub command failed while reading changed-file pages"):
            self.load(gh)

    def test_successful_command_with_invalid_json_still_skips(self):
        with self.assertRaisesRegex(scope.ReviewSkipped, "could not read valid PR metadata"):
            self.load(mock.Mock(return_value="{"))


class EntryPointTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.summary = self.root / "summary"
        self.outputs = self.root / "outputs"

    def run_skipped(self, module, pages, reason, *, mode="score", after=None):
        output = io.StringIO()
        gh = github(pages, after=after)
        environment = {"PR_NUMBER": NUMBER, "PR_HEAD_SHA": HEAD, "MODE": mode,
                       "EP_REVIEW_SHADOW": "false", "TP_SHADOW": "false",
                       "EP_REVIEW_SKIP_LOGISTICS": "true", "REVIEW_COMMENT_ID": "123",
                       "GITHUB_STEP_SUMMARY": str(self.summary), "GITHUB_OUTPUT": str(self.outputs)}
        hook_class = "EPHooks" if module is ep_review else "TestPlanHooks"
        context_path = "build_ticket_base" if module is ep_review else "fetch_pr_documents"
        with mock.patch.dict(os.environ, environment, clear=True), \
                mock.patch.object(module, "REPO", REPO), \
                mock.patch.object(module, "gh", gh), \
                mock.patch.object(module, hook_class) as hooks, \
                mock.patch.object(module, context_path) as context, \
                mock.patch.object(module, "run_review") as review, \
                contextlib.redirect_stdout(output):
            module.main()
        hooks.assert_not_called()
        context.assert_not_called()
        review.assert_not_called()
        self.assertEqual(gh.call_count, 3)  # Two metadata reads and one list, no reaction.
        self.assertFalse(self.outputs.exists())
        self.assertIn(f"SKIPPED automated document review for head {HEAD}", output.getvalue())
        summary = self.summary.read_text()
        self.assertIn(reason, summary)
        self.assertIn("Request human review or split", summary)
        self.assertIn("Do not use earlier automated review comments", summary)
        return summary

    def test_eight_plan_batch_declines_score_and_respond(self):
        fixture = Path(__file__).with_name("testdata") / "synthetic_pr532_files.json"
        files = json.loads(fixture.read_text())
        self.assertEqual(len(files), 8)
        for mode in ("score", "respond"):
            with self.subTest(mode=mode):
                summary = self.run_skipped(tp_review, [files], "same kind", mode=mode)
                for file in files:
                    self.assertIn(file["filename"], summary)

    def test_ep_mixed_batch_skips_before_logistics_or_review(self):
        files = [change(DESIGN), change(f"{OTHER_EP}/TestPlan.md")]
        summary = self.run_skipped(ep_review, [files], "multiple feature directories")
        self.assertIn(DESIGN, summary)

    def test_ep_removed_only_does_not_create_skills_or_context(self):
        files = [change(PRD, "removed"), change(DESIGN, "removed"), change(PLAN)]
        self.run_skipped(ep_review, [files], "no changed PRD or design")

    def test_both_entry_points_skip_a_head_move_during_listing(self):
        for module in (ep_review, tp_review):
            with self.subTest(module=module):
                self.run_skipped(module, [[change(PRD), change(PLAN)]],
                                 f"PR head moved to {NEW_SHA}", after=pr(2, head=NEW_SHA))

    def test_testplan_companions_use_selected_paths_and_unchanged_head_context(self):
        response = {"content": "head content", "sha": "blob"}
        with mock.patch.object(tp_review, "fetch_pr_file", return_value=response) as fetch:
            documents = tp_review.fetch_pr_documents(
                pr(2), "OSAC-1-example", PLAN, HEAD,
                changed_documents={"test plan": PLAN, "design": f"{EP}/rEaDmE.mD"},
            )
        self.assertEqual(documents["design_content"], "head content")
        self.assertEqual(documents["prd_content"], "head content")
        self.assertEqual(fetch.call_args_list, [
            mock.call(REPO, HEAD, PLAN, required=True),
            mock.call(REPO, HEAD, f"{EP}/rEaDmE.mD", required=True),
            mock.call(REPO, HEAD, f"{EP}/prd.md", required=False),
        ])

    def test_testplan_score_accepts_a_same_feature_bundle(self):
        gh = github([[change(PLAN), change(PRD), change(DESIGN)]])
        environment = {"PR_NUMBER": NUMBER, "PR_HEAD_SHA": HEAD, "MODE": "score"}
        with mock.patch.dict(os.environ, environment, clear=True), \
                mock.patch.object(tp_review, "REPO", REPO), \
                mock.patch.object(tp_review, "gh", gh), \
                mock.patch.object(tp_review, "TestPlanHooks"), \
                mock.patch.object(tp_review, "fetch_pr_documents", return_value={}) as fetch, \
                mock.patch.object(tp_review, "run_review") as review:
            tp_review.main()
        self.assertEqual(fetch.call_args.args[1:], ("OSAC-1-example", PLAN, HEAD))
        self.assertEqual(fetch.call_args.kwargs["changed_documents"],
                         {"test plan": PLAN, "PRD": PRD, "design": DESIGN})
        self.assertEqual(review.call_args.args[1], "test-plan-score")

    def test_eligible_response_only_emits_artifact_handoff_for_fork(self):
        for head_repo in (REPO, "contributor/repo"):
            with self.subTest(head_repo=head_repo):
                metadata = pr(1, head_repo=head_repo)
                gh = github([[change(PLAN)]], before=metadata, after=metadata)
                snapshot = scope.PullSnapshot(HEAD, BASE, "main", 1)
                environment = {"PR_NUMBER": NUMBER, "PR_HEAD_SHA": HEAD, "MODE": "respond",
                               "TP_SHADOW": "false", "GITHUB_OUTPUT": str(self.outputs),
                               "REVIEW_SCOPE_SNAPSHOT": snapshot.serialize()}
                with mock.patch.dict(os.environ, environment, clear=True), \
                        mock.patch.object(tp_review, "REPO", REPO), \
                        mock.patch.object(tp_review, "gh", gh), \
                        mock.patch.object(tp_review, "fetch_pr_documents",
                                          return_value={"head_repo": head_repo}), \
                        mock.patch.object(tp_review, "run_review", side_effect=lambda *args, **kw:
                                          kw["after_review"]()) as review:
                    tp_review.main()
                self.assertEqual(review.call_args.args[1], "test-plan-review")
                if head_repo == REPO:
                    self.assertFalse(self.outputs.exists())
                else:
                    self.assertEqual(self.outputs.read_text(),
                                     f"response_snapshot={snapshot.serialize()}\n")

    def test_summary_escapes_pr_paths(self):
        paths = [change(DESIGN), change("enhancements/<img>/README.md")]
        summary = self.run_skipped(ep_review, [paths], "multiple feature directories")
        self.assertIn("&lt;img&gt;", summary)
        self.assertNotIn("<img>", summary)

    def test_required_read_failures_exit_nonzero_without_skip_or_outputs(self):
        env = {"PR_NUMBER": NUMBER, "PR_HEAD_SHA": HEAD, "GITHUB_REPOSITORY": REPO,
               "GITHUB_STEP_SUMMARY": str(self.summary), "GITHUB_OUTPUT": str(self.outputs),
               "REVIEW_COMMENT_ID": "123", "MODE": "respond",
               "REVIEW_RESPONSE_SNAPSHOT": scope.PullSnapshot(HEAD, BASE, "main", 1).serialize()}
        metadata = subprocess.CompletedProcess("gh", 0, json.dumps(pr(1)), "")
        pages = subprocess.CompletedProcess("gh", 0, json.dumps([[change(PLAN)]]), "")
        failed = subprocess.CalledProcessError(1, "gh", output=pages.stdout,
                                               stderr="raw upstream diagnostic")
        for module, mode in ((scope, "ep"), (scope, "tp"), (scope, "check-response"),
                             (ep_review, "ep"), (tp_review, "tp")):
            successful_reads = ([],) if mode == "check-response" else ([], [metadata], [metadata, pages])
            for responses in successful_reads:
                expected = "changed-file pages" if len(responses) == 1 else "PR metadata"
                with self.subTest(module=module.__name__, mode=mode, expected=expected), \
                        mock.patch.dict(os.environ, env, clear=True), \
                        mock.patch.object(sys, "argv", ["ep_review_scope.py", mode]), \
                        mock.patch.object(subprocess, "run", side_effect=[*responses, failed]) as run, \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    with self.assertRaises(SystemExit) as error:
                        module.main()
                    self.assertEqual(error.exception.code, f"GitHub command failed while reading {expected}")
                    self.assertNotIn("SKIPPED", output.getvalue())
                    self.assertEqual(run.call_count, len(responses) + 1)
                    self.assertFalse(self.summary.exists())
                    self.assertFalse(self.outputs.exists())


class PublicationTests(unittest.TestCase):
    SIZE_REFUSAL = (
        "could not find pull request diff: HTTP 406: Sorry, the diff exceeded the "
        "maximum number of lines (20000) (https://api.github.com/repos/test/repo/pulls/42)"
    )
    FILE_LIMIT_REFUSAL = (
        "could not find pull request diff: HTTP 406: Sorry, the diff exceeded the "
        "maximum number of files (300). (https://api.github.com/repos/test/repo/pulls/42)"
    )

    def test_ep_context_reads_content_from_the_actual_head_repository(self):
        hooks = EPHooks(REPO, "/tmp/skills", head_repo="contributor/repo")
        with mock.patch.object(hooks, "_gh", return_value="Y29udGVudA==") as gh:
            self.assertEqual(hooks._fetch_file_at_ref(PRD, HEAD), "content")
        self.assertIn(f"repos/contributor/repo/contents/{PRD}", gh.call_args.args[0])
        self.assertIn(f"ref={HEAD}", gh.call_args.args[0])

    def test_ep_context_discards_diff_if_base_changes_while_reading_it(self):
        expectation = scope.PullSnapshot(HEAD, BASE, "main", 1)
        gh = github([[change(PRD)]], after=pr(1, base=NEW_SHA))
        hooks = EPHooks(REPO, "/tmp/skills",
                        ensure_current=lambda: scope.require_current(gh, REPO, NUMBER, expectation))
        with tempfile.TemporaryDirectory() as temp, \
                mock.patch.object(hooks, "_gh", return_value="diff text"):
            with self.assertRaisesRegex(scope.ReviewSkipped, "PR base changed"):
                hooks.write_pr_context("EP-42", {}, "resolve", Path(temp))
            self.assertFalse((Path(temp) / ".context/pr-diff.txt").exists())

    def test_ep_size_refusal_uses_sha_pinned_full_content(self):
        full_text = subprocess.CompletedProcess("gh", 0, "Y29udGVudA==", "")
        ticket = {"_skill_name": "design-review", "design_doc_paths": [DESIGN], "headRefOid": HEAD}
        for message in (self.SIZE_REFUSAL, self.FILE_LIMIT_REFUSAL):
            refusal = subprocess.CompletedProcess("gh", 1, "partial diff", message)
            current = mock.Mock()
            hooks = EPHooks(REPO, "/tmp/skills", ensure_current=current)
            with self.subTest(message=message), tempfile.TemporaryDirectory() as temp, \
                    mock.patch.object(subprocess, "run", side_effect=[refusal, full_text]) as run:
                hooks.write_pr_context("EP-42", ticket, "resolve", Path(temp))
                diff = (Path(temp) / ".context/pr-diff.txt").read_text()
                self.assertIn("diff size limit", diff)
                self.assertIn("PR head SHA", diff)
                self.assertNotIn("partial diff", diff)
                self.assertIn("content", (Path(temp) / ".context/design-full.txt").read_text())
                self.assertEqual(current.call_count, 2)
                self.assertIn(f"ref={HEAD}", run.call_args.args[0])

    def test_ep_size_refusal_still_requires_full_content(self):
        refusal = subprocess.CompletedProcess("gh", 1, "", self.SIZE_REFUSAL)
        missing = subprocess.CompletedProcess("gh", 1, "", "HTTP 404: not found")
        hooks = EPHooks(REPO, "/tmp/skills")
        ticket = {"_skill_name": "prd-review", "prd_doc_paths": [PRD], "headRefOid": HEAD}
        with tempfile.TemporaryDirectory() as temp, \
                mock.patch.object(subprocess, "run", side_effect=[refusal, missing]) as run:
            with self.assertRaisesRegex(RuntimeError, "Could not fetch any PRD document"):
                hooks.write_pr_context("EP-42", ticket, "resolve", Path(temp))
            self.assertFalse((Path(temp) / ".context/prd-full.txt").exists())
            self.assertIn(f"ref={HEAD}", run.call_args.args[0])

    def test_ep_size_refusal_does_not_allow_a_stale_snapshot(self):
        refusal = subprocess.CompletedProcess("gh", 1, "", self.SIZE_REFUSAL)
        current = mock.Mock(side_effect=[None, scope.ReviewSkipped("PR head moved")])
        hooks = EPHooks(REPO, "/tmp/skills", ensure_current=current)
        with tempfile.TemporaryDirectory() as temp, \
                mock.patch.object(subprocess, "run", return_value=refusal) as run:
            with self.assertRaisesRegex(scope.ReviewSkipped, "PR head moved"):
                hooks.write_pr_context("EP-42", {}, "resolve", Path(temp))
            self.assertFalse((Path(temp) / ".context/pr-diff.txt").exists())
        run.assert_called_once()

    def test_ep_diff_rejects_other_refusals_and_command_failures(self):
        errors = [
            subprocess.CompletedProcess("gh", 1, "", "HTTP 406: unsupported media type"),
            subprocess.CompletedProcess("gh", 1, "", self.SIZE_REFUSAL.replace("HTTP 406", "HTTP 500")),
            subprocess.CompletedProcess("gh", 1, "partial diff", "HTTP 500: upstream error"),
            subprocess.TimeoutExpired("gh", 120),
        ]
        hooks = EPHooks(REPO, "/tmp/skills")
        for result in errors:
            with self.subTest(result=result), tempfile.TemporaryDirectory() as temp, \
                    mock.patch.object(subprocess, "run", side_effect=[result]) as run:
                with self.assertRaisesRegex(scope.ReviewReadError, "^GitHub command failed while reading the PR diff$"):
                    hooks.write_pr_context("EP-42", {}, "resolve", Path(temp))
                self.assertFalse((Path(temp) / ".context/pr-diff.txt").exists())
            run.assert_called_once()

    def test_ep_result_stops_after_a_head_move_during_comment_lookup(self):
        expectation = scope.PullSnapshot(HEAD, BASE, "main", 1)
        gh = github([[change(PRD)]], after=pr(1, head=NEW_SHA))
        hooks = EPHooks(REPO, "/tmp/skills",
                        ensure_current=lambda: scope.require_current(gh, REPO, NUMBER, expectation))
        with mock.patch.object(hooks, "_find_comment_id", return_value="1"), \
                mock.patch("ep_hooks.write_comment") as write, \
                mock.patch.object(hooks, "_gh") as gh_write:
            with self.assertRaisesRegex(scope.ReviewSkipped, "PR head moved"):
                hooks.apply_labels("EP-42", {"scores": {}}, "resolve", Path("."))
        write.assert_not_called()
        gh_write.assert_not_called()

    def test_ep_progress_currentness_error_is_not_a_cosmetic_failure(self):
        gh = mock.Mock(side_effect=subprocess.TimeoutExpired("gh", 120))
        snapshot = scope.PullSnapshot(HEAD, BASE, "main", 1)
        hooks = EPHooks(REPO, "/tmp/skills",
                        ensure_current=lambda: scope.require_current(gh, REPO, NUMBER, snapshot))
        with mock.patch.object(hooks, "_find_comment_id", return_value="1"), \
                mock.patch("ep_hooks.write_comment") as write:
            with self.assertRaisesRegex(scope.ReviewReadError, "PR metadata"):
                hooks.post_progress_placeholder("EP-42", "prd-review")
        write.assert_not_called()

    def test_ep_start_receipt_survives_stale_run_and_ineligible_revision(self):
        for next_head, next_base, stale_reason in (
            (NEW_SHA, BASE, "PR head moved"),
            (HEAD, NEW_SHA, "PR base changed"),
        ):
            with self.subTest(stale_reason=stale_reason), tempfile.TemporaryDirectory() as temp:
                summary = Path(temp) / "summary"
                environment = {"PR_NUMBER": NUMBER, "PR_HEAD_SHA": HEAD, "EP_REVIEW_SHADOW": "false",
                               "GITHUB_STEP_SUMMARY": str(summary)}
                published = []
                current = pr(1)

                def metadata_api(args):
                    if args == ["api", f"repos/{REPO}/pulls/{NUMBER}"]:
                        return json.dumps(current)
                    if args == ["api", f"repos/{REPO}/pulls/{NUMBER}/files?per_page=100",
                                "--paginate", "--slurp"]:
                        files = [change(PRD)]
                        if current["changed_files"] == 2:
                            files.append(change(f"{OTHER_EP}/design.md"))
                        return json.dumps([files])
                    self.fail(f"Unexpected metadata command: {args}")

                def hook_api(args, check=False):
                    nonlocal current
                    self.assertTrue(check)
                    if args[0] == "api" and "issues/42/comments?" in args[1]:
                        return ""
                    if args[:2] == ["pr", "comment"]:
                        published.append(Path(args[args.index("--body-file") + 1]).read_text())
                        return ""
                    if args[:2] == ["pr", "diff"]:
                        current = pr(2, head=next_head, base=next_base)
                        return "diff"
                    self.fail(f"Unexpected hook command: {args}")

                def read_review_context(hooks, skill_name, skill_path, ticket_key, ticket, work_dir):
                    hooks.write_pr_context(ticket_key, ticket, "resolve", work_dir)

                with mock.patch.dict(os.environ, environment, clear=True), \
                        mock.patch.object(ep_review, "REPO", REPO), \
                        mock.patch.object(ep_review, "gh", side_effect=metadata_api), \
                        mock.patch.object(ep_review, "Path", side_effect=lambda path: Path(temp) / path), \
                        mock.patch.object(ep_review.shutil, "copytree"), \
                        mock.patch.object(EPHooks, "_gh", side_effect=hook_api) as hook_calls, \
                        mock.patch.object(ep_review, "run_review", side_effect=read_review_context) as review, \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    ep_review.main()
                    os.environ["PR_HEAD_SHA"] = next_head
                    ep_review.main()

                self.assertEqual(review.call_count, 1)
                self.assertEqual([call.args[0][:2] for call in hook_calls.call_args_list], [
                    ["api", f"repos/{REPO}/issues/{NUMBER}/comments?per_page=100"],
                    ["pr", "comment"],
                    ["pr", "diff"],
                ])
                self.assertEqual(len(published), 1)
                body = published[0]
                self.assertIn("**Status:** Started", body)
                self.assertIn(f"PR head `{HEAD}`", body)
                self.assertIn(f"base commit `{BASE}`", body)
                self.assertIn("Actions", body)
                self.assertIn("<!-- ep-review-bot:prd-review -->", body)
                self.assertIn("<!-- ep-review-pending:", body)
                for absent in ("in progress", "will be replaced", "<!-- sha:", "**Verdict:**"):
                    self.assertNotIn(absent, body)
                for report in (output.getvalue(), summary.read_text()):
                    self.assertIn(f"SKIPPED automated document review for head {HEAD}", report)
                    self.assertIn(stale_reason, report)
                    self.assertIn(f"SKIPPED automated document review for head {next_head}", report)
                    self.assertIn("span multiple feature directories", report)

    def test_ep_read_failure_only_recovers_this_runs_pending_comment(self):
        timeout = subprocess.TimeoutExpired("gh", 120)
        current = json.dumps(pr(1))
        for progress, state, recheck in (
            ("acknowledged", "pending", current),
            ("lost acknowledgement", "pending", current),
            ("lost acknowledgement", "pending", timeout),
            ("lost acknowledgement", "pending", json.dumps(pr(1, head=NEW_SHA))),
            ("lost acknowledgement", "pending", json.dumps(pr(1, base=NEW_SHA))),
            ("lost acknowledgement", "final", current),
            ("lost acknowledgement", "another run", current),
            ("lost acknowledgement", "missing", current),
            ("lost acknowledgement", "different author", current),
            ("lost acknowledgement", "invalid ID", current),
            ("rejected", "missing", current),
            ("acknowledged", "review succeeds", current),
            ("acknowledged", "legitimate skip", current),
            ("acknowledged", "shadow", current),
            ("lost acknowledgement", "patch failure", current),
        ):
            gh = github([[change(PRD)]])
            env = {"PR_NUMBER": NUMBER, "PR_HEAD_SHA": HEAD,
                   "EP_REVIEW_SHADOW": "true" if state == "shadow" else "false"}
            with self.subTest(progress=progress, state=state, recheck=recheck), \
                    mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(ep_review, "REPO", REPO), \
                    mock.patch.object(ep_review, "gh", gh), \
                    mock.patch.object(ep_review, "Path") as path, \
                    mock.patch.object(ep_review.shutil, "copytree"), \
                    mock.patch.object(ep_review, "exclude_own_slug_from_reference_library"), \
                    mock.patch.object(ep_review, "run_review") as review:
                path.return_value.exists.return_value = False

                def lose_connection(hook, *args):
                    if state == "review succeeds":
                        return
                    if state == "legitimate skip":
                        raise scope.ReviewSkipped("PR head moved")
                    gh.reset_mock()
                    gh.side_effect = [timeout, recheck]
                    hook.ensure_current()

                review.side_effect = lose_connection
                published = {}
                patches = []
                owner = {"login": "github-actions[bot]"}
                comment = {"id": 17, "user": owner, "created_at": "2026-09-14T00:00:00Z"}

                def comment_api(args, check=False):
                    self.assertTrue(check)
                    if args[0] == "api" and "issues/42/comments?" in args[1]:
                        if not published or state == "missing":
                            return ""
                        return json.dumps({**comment, "candidate_kind": "preferred"})
                    if args[:2] == ["api", f"repos/{REPO}/issues/comments/17"]:
                        body = published["body"]
                        if state == "final":
                            body = "## AI EP Review: complete\n<!-- ep-review-bot:prd-review -->"
                        elif state == "another run":
                            body = body.replace("ep-review-pending:", "ep-review-pending:other-")
                        detail = {**comment, "body": body}
                        if state == "different author":
                            detail["user"] = {"login": "another-bot[bot]"}
                        if state == "invalid ID":
                            detail["id"] = 0
                        return json.dumps(detail)
                    if args[:2] == ["pr", "comment"]:
                        self.assertEqual(published, {})
                        if progress == "rejected":
                            raise RuntimeError("Progress comment rejected")
                        published["body"] = Path(args[args.index("--body-file") + 1]).read_text()
                        if progress == "lost acknowledgement":
                            raise subprocess.TimeoutExpired("gh", 120)
                        return ""
                    if args[:4] == ["api", "--method", "PATCH", f"repos/{REPO}/issues/comments/17"]:
                        self.assertEqual(gh.call_count, 2)  # Original failure and fresh recheck.
                        bodyfile = args[args.index("-F") + 1].removeprefix("body=@")
                        patches.append(Path(bodyfile).read_text())
                        if state == "patch failure":
                            raise RuntimeError("API write failed")
                        return ""
                    self.fail(f"Unexpected offline command: {args}")

                with mock.patch.object(EPHooks, "_gh", side_effect=comment_api) as comment_calls, \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    if state in {"review succeeds", "legitimate skip"}:
                        ep_review.main()
                    else:
                        with self.assertRaisesRegex(SystemExit, "^GitHub command failed while reading PR metadata$"):
                            ep_review.main()

                self.assertEqual("Posted review start receipt" in output.getvalue(),
                                 progress == "acknowledged" and state != "shadow")
                if state in {"pending", "patch failure"} and recheck == current:
                    self.assertEqual(len(patches), 1)
                    failure_body = patches[0]
                    self.assertIn("**Status:** Failed", failure_body)
                    self.assertNotIn("ep-review-pending:", failure_body)
                    self.assertNotIn("<!-- sha:", failure_body)
                else:
                    self.assertEqual(patches, [])
                commands = [call.args[0][:2] for call in comment_calls.call_args_list]
                self.assertEqual(commands.count(["pr", "comment"]), 0 if state == "shadow" else 1)
                self.assertEqual(commands.count(["api", "--method"]), len(patches))
                if state == "shadow":
                    comment_calls.assert_not_called()

    def test_tp_stale_model_result_never_reaches_score_or_response_hooks(self):
        for skill in ("test-plan-score", "test-plan-review"):
            with self.subTest(skill=skill), tempfile.TemporaryDirectory() as temp:
                work_dir = Path(temp) / "review"
                snapshot = scope.PullSnapshot(HEAD, BASE, "main", 1)
                gh = github([[change(PLAN)]], before=pr(1, head=NEW_SHA))
                hooks = TestPlanHooks(
                    REPO, "/tmp/skills",
                    ensure_current=lambda: scope.require_current(gh, REPO, NUMBER, snapshot),
                )
                with mock.patch.object(hooks, "check_already_scored", return_value=None), \
                        mock.patch.object(hooks, "write_context"), \
                        mock.patch.object(hooks, "build_prompt", return_value="prompt"), \
                        mock.patch.object(tp_review, "render_prompt", return_value="prompt"), \
                        mock.patch.object(hooks, "apply_labels") as publish, \
                        mock.patch.object(tp_review, "request_verdict", return_value=({}, {})), \
                        mock.patch.object(tp_review, "complete", return_value=("plan", {})):
                    with self.assertRaisesRegex(scope.ReviewSkipped, "PR head moved"):
                        tp_review.run_review(hooks, skill, "TP-42", {}, work_dir, model="test")
                publish.assert_not_called()
                self.assertEqual([path for path in work_dir.iterdir() if path.name != "_run"], [])
                self.assertTrue((work_dir / "_run" / "claude-otel.jsonl").is_file())

    def test_tp_read_failure_at_publication_stops_score_and_response_writes(self):
        snapshot = scope.PullSnapshot(HEAD, BASE, "main", 1)
        for skill in ("test-plan-score", "test-plan-review"):
            with self.subTest(skill=skill), tempfile.TemporaryDirectory() as temp:
                work_dir = Path(temp)
                (work_dir / "testplan-output.md").write_text("revised plan")
                gh = mock.Mock(side_effect=subprocess.TimeoutExpired("gh", 120))
                hooks = TestPlanHooks(
                    REPO, "/tmp/skills",
                    pr_data={"head_repo": REPO, "head_branch": "proposal",
                             "testplan_path": PLAN, "testplan_sha": "blob"},
                    ensure_current=lambda: scope.require_current(gh, REPO, NUMBER, snapshot),
                )
                with mock.patch.object(hooks, "_find_score_comment", return_value=None), \
                        mock.patch.object(hooks, "_gh") as gh_write, \
                        mock.patch("tp_hooks.write_comment") as comment:
                    with self.assertRaisesRegex(scope.ReviewReadError, "PR metadata"):
                        hooks.apply_labels("TP-42", {"scores": {}, "verdict": "Revise"}, "resolve", work_dir,
                                           ticket={"_skill_name": skill})
                gh_write.assert_not_called()
                comment.assert_not_called()

    def test_fork_response_cli_suppresses_link_when_head_changes(self):
        snapshot = scope.PullSnapshot(HEAD, BASE, "main", 1)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "output"
            env = {"PR_HEAD_SHA": HEAD, "PR_NUMBER": NUMBER, "GITHUB_REPOSITORY": REPO,
                   "GITHUB_OUTPUT": str(output),
                   "REVIEW_RESPONSE_SNAPSHOT": json.dumps(asdict(snapshot))}
            for live_head in (NEW_SHA, HEAD):
                with self.subTest(live_head=live_head), mock.patch.dict(os.environ, env, clear=True), \
                        mock.patch.object(sys, "argv", ["ep_review_scope.py", "check-response"]), \
                        mock.patch.object(subprocess, "run") as run:
                    run.return_value.stdout = json.dumps(pr(1, head=live_head))
                    scope.main()
                if live_head == HEAD:
                    self.assertEqual(output.read_text(), "eligible=true\n")
                else:
                    self.assertFalse(output.exists())


class WorkflowTests(unittest.TestCase):
    def test_preflight_gates_review_setup_and_runner_in_both_workflows(self):
        directory = Path(__file__).resolve().parents[1] / "workflows"
        setups = {
            "ep-review.yml": ("ep", ("Stage canonical OSAC context for skill lookups",
                                     "Stage enhancement-proposals content for skill lookups",
                                     "Set up GCP credentials", "Run EP review")),
            "test-plan-review.yml": ("tp", ("Authenticate to GCP with Workload Identity Federation",
                                          "Set up GCP service account key fallback",
                                          "Run test plan review")),
        }
        for filename, (mode, steps) in setups.items():
            with self.subTest(filename=filename):
                workflow = yaml.safe_load((directory / filename).read_text())
                resolve = workflow["jobs"]["resolve-pr"]
                self.assertNotIn("issues", resolve["permissions"])
                self.assertFalse(any("/reactions" in step.get("run", "") for step in resolve["steps"]))
                review = {step.get("name"): step for step in workflow["jobs"]["review"]["steps"]}
                self.assertEqual(review["Check document review eligibility"]["run"],
                                 f"python .github/scripts/ep_review_scope.py {mode}")
                for name in (*steps, "Checkout OSAC AI skills", "Install dependencies"):
                    self.assertIn("steps.review-scope.outputs.eligible == 'true'", review[name]["if"])
                self.assertEqual(review[steps[-1]]["env"]["REVIEW_SCOPE_SNAPSHOT"],
                                 "${{ steps.review-scope.outputs.snapshot }}")
                if mode == "tp":
                    self.assertIn("steps.run-review.outputs.response_snapshot != ''",
                                  review["Upload TestPlan response for fork PR"]["if"])
                    self.assertEqual(review["Link fork response on the PR"]["if"],
                                     "steps.response-scope.outputs.eligible == 'true'")


if __name__ == "__main__":
    unittest.main()
