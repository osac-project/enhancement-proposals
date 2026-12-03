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
        legacy = f"{EP}/nested/ReAdMe.mD"
        gh = github([[change(legacy), change("README.md"), change("docs/enhancements/design.md")]])
        _, _, _, documents = self.load(gh, "ep")
        self.assertEqual(documents, {"design": legacy})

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
        with self.assertRaisesRegex(scope.ReviewSkipped, "could not read valid changed-file pages"):
            self.load(gh)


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
                        mock.patch.object(tp_review, "run_review") as review:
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


class PublicationTests(unittest.TestCase):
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
                self.assertEqual(list(work_dir.iterdir()), [])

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
