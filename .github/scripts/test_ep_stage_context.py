"""Exercise the workflow's staging loop and both skills' actual lookup paths."""

import json
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import ep_review


SHA = "a" * 40
WORKFLOW = Path(__file__).resolve().parents[1] / "workflows/ep-review.yml"
CONTEXT_NAMES = (
    "enclave-wizard-pipeline", "networking-decisions", "osac-dimensions", "review-patterns",
)


class StageContextTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.skills = self.root / "skills"
        forwarding = self.skills / ".design/context/osac-dimensions.md"
        forwarding.parent.mkdir(parents=True)
        forwarding.write_text("Shared skill context entry point\n")
        content = WORKFLOW.read_text()
        step = content.split("- name: Stage canonical OSAC context", 1)[1]
        step = step.split("- name: Stage enhancement-proposals content", 1)[0]
        self.script = textwrap.dedent(step.split("run: |\n", 1)[1])
        reference_step = content.split("- name: Stage enhancement-proposals content", 1)[1]
        reference_step = reference_step.split("- name: Set up GCP credentials", 1)[0]
        self.reference_script = textwrap.dedent(reference_step.split("run: |\n", 1)[1])
        gh = self.root / "gh"
        gh.write_text('''#!/usr/bin/env python3
import os, sys
endpoint = sys.argv[2]
sha = "a" * 40
if endpoint == "repos/osac-project/osac/commits/main":
    print(sha)
    sys.exit(0)
assert endpoint.endswith("?ref=" + sha), endpoint
assert sys.argv[3:] == ["-H", "Accept: application/vnd.github.raw+json"]
path = endpoint.split("/contents/", 1)[1].split("?", 1)[0]
if path == os.environ.get("FAIL_DOC"):
    sys.exit(1)
if path != os.environ.get("EMPTY_DOC"):
    print("Full canonical context: " + path)
''')
        gh.chmod(0o755)

    def stage(self, **env):
        return subprocess.run(
            ["bash", "-c", self.script], capture_output=True, text=True,
            env={**os.environ, "PATH": f"{self.root}:{os.environ['PATH']}",
                 "GITHUB_STEP_SUMMARY": str(self.root / "summary.md"),
                 "EP_REVIEW_SKILLS_PATH": str(self.skills), **env},
        )

    def assert_lookup_paths(self, root):
        for name in CONTEXT_NAMES:
            source = f"docs/agent-context/{name}.md"
            self.assertEqual((root / f"reference/agent-context/{name}.md").read_text(),
                             f"Full canonical context: {source}\n")
        for name in ("ARCHITECTURE", "CONVENTIONS", "personas", "INTEGRATION-TESTING"):
            source = f"docs/{name}.md"
            self.assertEqual((root / f"reference/{name}.md").read_text(),
                             f"Full canonical context: {source}\n")
        self.assertEqual((root / "reference/osac-context-sha.txt").read_text(), SHA + "\n")
        self.assertFalse((root / "docs").exists())
        self.assertFalse((root / "osac-docs").exists())
        self.assertEqual((root / ".design/context/osac-dimensions.md").read_text(),
                         "Shared skill context entry point\n")

    def test_full_documents_reach_both_review_workspaces_at_skill_lookup_paths(self):
        staged = self.stage()
        self.assertEqual(staged.returncode, 0, staged.stderr)
        self.assert_lookup_paths(self.skills)
        self.assertIn(SHA, (self.root / "summary.md").read_text())
        files = [{"filename": f"enhancements/OSAC-1-example/{name}",
                  "status": "added", "changes": 1}
                 for name in ("prd.md", "design.md")]
        pr = {"head": {"sha": SHA}, "base": {"sha": "b" * 40, "ref": "main"},
              "changed_files": len(files)}

        def gh(args):
            return json.dumps([files] if "--paginate" in args else pr)

        previous = Path.cwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.root)
        with mock.patch.dict(os.environ, {"PR_NUMBER": "1", "PR_HEAD_SHA": SHA,
                                          "EP_REVIEW_SKIP_LOGISTICS": "false"}), \
                mock.patch.object(ep_review, "SKILLS_PATH", str(self.skills)), \
                mock.patch.object(ep_review, "gh", side_effect=gh), \
                mock.patch.object(ep_review, "EPHooks") as hooks, \
                mock.patch.object(ep_review, "run_review") as review:
            hooks.return_value.check_pr_state.return_value = None
            ep_review.main()
        self.assertEqual([call.args[1] for call in review.call_args_list],
                         ["prd-review", "design-review"])
        for call in review.call_args_list:
            self.assert_lookup_paths(call.args[-1])

    def test_failed_or_empty_required_download_stops_staging(self):
        for variable in ("FAIL_DOC", "EMPTY_DOC"):
            with self.subTest(variable=variable):
                staged = self.stage(**{variable: "docs/INTEGRATION-TESTING.md"})
                self.assertNotEqual(staged.returncode, 0)
                self.assertFalse((self.skills / "reference/osac-context-sha.txt").exists())

    def test_reference_archive_uses_upstream_tip_without_moving_checkout(self):
        repo = self.root / "proposal-repo"
        repo.mkdir()

        def git(*args):
            return subprocess.run(
                ["git", "-c", "user.name=Test Fixture", "-c", "user.email=fixture@example.org",
                 "-c", "commit.gpgsign=false", *args],
                cwd=repo, capture_output=True, text=True, check=True,
            ).stdout.strip()

        git("init", "--initial-branch=main")
        for path, content in (("guidelines/design_guide.md", "Guide"),
                              ("enhancements/older/design.md", "Existing design"),
                              (".github/workflow-code", "Workflow code")):
            file = repo / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(content)
        git("add", ".")
        base = git("commit-tree", git("write-tree"), "-m", "Recorded PR base")
        newer_design = "enhancements/newer/design.md"
        (repo / newer_design).parent.mkdir()
        (repo / newer_design).write_text("Newly merged design")
        (repo / ".github/workflow-code").write_text("Newer workflow code")
        git("add", ".")
        tip = git("commit-tree", git("write-tree"), "-p", base, "-m", "Upstream branch tip")
        git("update-ref", "refs/heads/main", tip)
        git("fetch", ".", "+refs/heads/*:refs/remotes/origin/*")
        git("checkout", "--detach", base)
        self.assertNotIn(newer_design, git("ls-tree", "-r", "--name-only", base).splitlines())

        summary = self.root / "summary.md"
        staged = subprocess.run(
            ["bash", "-c", self.reference_script], cwd=repo, capture_output=True, text=True,
            env={**os.environ, "PR_BASE_SHA": base, "PR_BASE_REF": "main",
                 "GITHUB_STEP_SUMMARY": str(summary), "EP_REVIEW_SKILLS_PATH": str(self.skills)},
        )
        self.assertEqual(staged.returncode, 0, staged.stderr)
        data = self.skills / "enhancement-proposals"
        self.assertEqual((data / newer_design).read_text(), "Newly merged design")
        self.assertEqual({path.name for path in data.iterdir()}, {"guidelines", "enhancements"})
        self.assertEqual(summary.read_text(), f"Enhancement proposals reference commit: {tip}\n")
        self.assertEqual(git("rev-parse", "HEAD"), base)
        self.assertEqual((repo / ".github/workflow-code").read_text(), "Workflow code")


if __name__ == "__main__":
    unittest.main()
