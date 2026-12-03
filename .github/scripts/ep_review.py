#!/usr/bin/env python3
"""
EP Review — GitHub Action entry point.

Detects which file type changed in the PR (prd.md or design.md),
runs the appropriate review skill via agentic-ci, and posts a
structured review comment on the PR.
"""

import json
import os
import re
import shutil
import sys
from pathlib import Path

import ep_classify
import ep_paths
import ep_review_scope as scope
from ep_hooks import EPHooks
from ep_review_scope import run_gh as gh
from ep_skill_config import build_skill_config


REPO = os.environ.get("GITHUB_REPOSITORY", "osac-project/enhancement-proposals")
SKILLS_PATH = os.environ.get("EP_REVIEW_SKILLS_PATH", "/opt/skills")
IN_CI = os.environ.get("GITHUB_ACTIONS") == "true"


def design_doc_filenames(files):
    return [path for path in files if scope.document_kind(path) == "design"]


def prd_doc_filenames(files):
    return [path for path in files if scope.document_kind(path) == "PRD"]


def detect_skills(files):
    skills = []
    has_prd = bool(prd_doc_filenames(files))
    has_design = bool(design_doc_filenames(files))

    if has_prd:
        skills.append(("prd-review", "skills/prd-review/SKILL.md"))
    if has_design:
        skills.append(("design-review", "skills/design-review/SKILL.md"))
    return skills


def pr_enhancement_slugs(files):
    """Extract enhancements/<slug>/ directories touched by this PR."""
    slugs = set()
    for f in files:
        m = re.match(r"enhancements/([^/]+)/", f)
        if m:
            slugs.add(m.group(1))
    return slugs


def exclude_own_slug_from_reference_library(work_dir, files):
    """Remove this PR's own enhancement directory from the staged
    enhancement-proposals/enhancements/ reference library.

    design-review's "Comparison with Similar Designs" step treats
    enhancements/ as a library of *merged* designs to calibrate against.
    If this PR updates an existing enhancement, the pre-PR version of that
    same document would otherwise sit in the reference library right
    alongside .context/pr-diff.txt's new version, and could get cited as a
    "similar past design" — a stale ghost of the very document under
    review, not a real precedent.
    """
    ref_root = Path(work_dir) / "enhancement-proposals" / "enhancements"
    if not ref_root.exists():
        return
    for slug in pr_enhancement_slugs(files):
        slug_dir = ref_root / slug
        if slug_dir.exists():
            shutil.rmtree(slug_dir)


def build_ticket_base(pr, head_sha, pr_number, files):
    """Build the base ticket dict shared by every skill run for this PR.

    jira_key/jira_key_ambiguous/structure_violations are derived only from
    the changed-file paths (ep_paths), never from pr title/body — see
    OSAC-3416 design decision on Jira-key derivation.
    """
    feature_key_result = ep_paths.derive_feature_key(files)

    return {
        "number": int(pr_number),
        "title": pr.get("title", ""),
        "body": pr.get("body", ""),
        "author": (pr.get("user") or {}).get("login", "unknown"),
        "authorAssociation": "MEMBER",
        "headRefOid": head_sha,
        "labels": [l.get("name", "") for l in pr.get("labels", [])],
        "jira_key": feature_key_result if feature_key_result != "ambiguous" else None,
        "jira_key_ambiguous": feature_key_result == "ambiguous",
        "structure_violations": ep_paths.validate_ep_structure(files),
        "design_doc_paths": design_doc_filenames(files),
        "prd_doc_paths": prd_doc_filenames(files),
    }


def run_review(hooks, skill_name, skill_path, ticket_key, ticket, work_dir):
    ticket = {**ticket, "_skill_name": skill_name, "_skill_path": skill_path}

    try:
        from agentic_ci.skill import run_skill

        config = build_skill_config(
            hooks=hooks,
            skill_name=skill_name,
            skills_path=SKILLS_PATH,
        )

        rc = run_skill(
            config,
            ticket_key=ticket_key,
            work_dir=work_dir,
            config_dir=Path("."),
            mode="resolve",
            ticket=ticket,
            # agentic_ci.skill.run_skill only forwards its `ticket=` kwarg to
            # pre_gates/context_writer/extension_config_writer — prompt_builder
            # and label_applier only ever see **extra_kwargs. Pass ticket a
            # second time under a plain kwarg name so it reaches those two
            # hooks as well (see ep_hooks.build_prompt/apply_labels).
            osac_ticket=ticket,
        )

        verdict_path = work_dir / "verdict.json"
        if verdict_path.exists():
            with open(verdict_path) as f:
                v = json.load(f)
            total = v.get("total", 0)
            verdict_str = v.get("verdict", "unknown")
            print(f"  [{skill_name}] score={total}, verdict={verdict_str} (rc={rc})")
        else:
            print(f"  [{skill_name}] no verdict.json (rc={rc})")

    except ImportError:
        if IN_CI:
            print("agentic-ci not installed in CI — this is a fatal error",
                  file=sys.stderr)
            sys.exit(1)
        print(f"  [{skill_name}] dry-run (agentic-ci not available)")
        hooks.write_pr_context(
            ticket_key=ticket_key, ticket=ticket,
            mode="resolve", work_dir=work_dir,
        )


def main():
    pr_number = os.environ.get("PR_NUMBER")
    head_sha = os.environ.get("PR_HEAD_SHA", "")
    shadow = os.environ.get("EP_REVIEW_SHADOW", "true").lower() == "true"
    skip_logistics = os.environ.get("EP_REVIEW_SKIP_LOGISTICS", "false").lower() == "true"

    if not pr_number:
        print("PR_NUMBER not set", file=sys.stderr)
        sys.exit(1)

    print(f"EP Review Action — PR #{pr_number} (sha: {head_sha[:8]})")
    if shadow:
        print("SHADOW MODE: review will run but no comment will be posted")

    try:
        review_pr(pr_number, head_sha, shadow, skip_logistics)
    except scope.ReviewSkipped as skip:
        scope.report_skip(head_sha, skip)
    except scope.ReviewReadError as error:
        sys.exit(str(error))


def review_pr(pr_number, head_sha, shadow, skip_logistics):
    pr, snapshot, files, documents = scope.load_review_scope(
        gh, REPO, pr_number, head_sha, "ep", base=scope.expected_base(),
        preflight=scope.expected_preflight(),
    )
    head_repo = (pr["head"].get("repo") or {}).get("full_name")
    if head_repo is not None and (not isinstance(head_repo, str)
                                  or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", head_repo)):
        raise scope.ReviewSkipped("GitHub returned an invalid PR head repository")
    filenames = [file["filename"] for file in files
                 if file["status"] not in {"removed", "unchanged"}]
    skills = detect_skills(documents.values())
    print(f"Detected: {', '.join(name for name, _ in skills)} "
          f"(from {json.dumps(list(documents.values()))})")

    def ensure_current():
        scope.require_current(gh, REPO, pr_number, snapshot)

    if os.environ.get("REVIEW_COMMENT_ID"):
        ensure_current()
        scope.acknowledge_comment(gh, REPO)

    logistics_verdict = ep_classify.classify_logistics_only(files)
    if skip_logistics:
        print(f"Logistics classification: {logistics_verdict}")
    else:
        print(f"Logistics classification: {logistics_verdict} "
              "(EP_REVIEW_SKIP_LOGISTICS is off — full review still runs)")

    hooks = EPHooks(
        repo=REPO,
        skills_path=SKILLS_PATH,
        shadow=shadow,
        bot_login="github-actions[bot]",
        reviewed_label="rfe-creator-auto-reviewed",
        ensure_current=ensure_current,
        head_repo=head_repo,
    )

    ticket_base = build_ticket_base(pr, head_sha, pr_number, filenames)

    for skill_name, skill_path in skills:
        ensure_current()
        ticket_key = f"EP-{pr_number}"

        # Same-SHA dedup for both paths. The full-review path runs this again as
        # a run_skill pre_gate, but checking here first keeps the logistics
        # branch (which bypasses pre_gates) from posting a duplicate and stops
        # us overwriting a valid final comment with a placeholder then bailing.
        # A placeholder carries the stable tag but no SHA marker, so this check
        # still lets the review run against a new SHA.
        already_reviewed = hooks.check_pr_state(
            ticket_key, ticket_base, mode="resolve", work_dir=Path("."),
            skill_name=skill_name,
        )
        if already_reviewed:
            print(f"\n[{skill_name}] {already_reviewed} — skipping")
            continue

        if skip_logistics and logistics_verdict == ep_classify.LOGISTICS_ONLY:
            print(f"\n[{skill_name}] LOGISTICS_ONLY — skipping full review")
            hooks.apply_logistics_comment(ticket_key, ticket_base, skill_name)
            continue

        work_dir = Path(f"workdir-{skill_name}")
        if work_dir.exists():
            shutil.rmtree(work_dir)
        # Tolerate cross-repo symlinks whose targets are absent in CI rather
        # than aborting the whole copy.
        shutil.copytree(SKILLS_PATH, work_dir,
                        ignore=shutil.ignore_patterns('.git'),
                        ignore_dangling_symlinks=True)
        exclude_own_slug_from_reference_library(work_dir, filenames)

        # Show immediate feedback on the PR while the (slow) review runs; the
        # final apply_labels upsert updates this same comment in place.
        pending = hooks.post_progress_placeholder(ticket_key, skill_name)

        print(f"\nRunning {skill_name}...")
        try:
            run_review(hooks, skill_name, skill_path, ticket_key, ticket_base, work_dir)
        except scope.ReviewSkipped:
            raise
        except Exception as e:
            if pending:
                try:
                    if not hooks.post_failure_note(ticket_key, skill_name, pending):
                        print(f"  [{skill_name}] No matching pending review comment", file=sys.stderr)
                except Exception:
                    print(f"  [{skill_name}] Could not safely update the pending review comment",
                          file=sys.stderr)
            if isinstance(e, scope.ReviewReadError):
                raise
            print(f"  [{skill_name}] failed: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()
            if IN_CI:
                sys.exit(1)


if __name__ == "__main__":
    main()
