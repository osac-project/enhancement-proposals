"""Select review documents from a complete, current GitHub PR file list."""

import argparse
import html
import json
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass

from ep_paths import is_legacy_design, top_level_enhancement_dir


FILE_LIMIT = 3000  # GitHub exposes at most this many files in a PR.
PAGE_SIZE = 100
FILE_STATUSES = {"added", "removed", "modified", "renamed", "copied",
                 "changed", "unchanged"}


class ReviewSkipped(Exception):
    """The PR cannot be safely reviewed at the requested revision."""

    def __init__(self, reason, paths=()):
        super().__init__(reason)
        self.paths = paths


class ReviewReadError(RuntimeError):
    """A required GitHub read failed, leaving review eligibility unknown."""


@dataclass(frozen=True)
class PullSnapshot:
    head: str
    base: str
    base_ref: str
    changed_files: int

    def serialize(self):
        return json.dumps(asdict(self), separators=(",", ":"))


def run_gh(args):
    return subprocess.run(["gh", *args], check=True, capture_output=True,
                          text=True, timeout=120).stdout


def _read_json(gh, args, description):
    try:
        raw = gh(args)
    except (OSError, RuntimeError, subprocess.SubprocessError, UnicodeError):
        # A failed pagination command can still have emitted earlier pages.
        # Discard its output and keep raw GitHub diagnostics out of the log.
        raise ReviewReadError(f"GitHub command failed while reading {description}") from None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        raise ReviewSkipped(f"could not read valid {description} from GitHub") from None


def read_snapshot(gh, repo, pr_number):
    pr = _read_json(gh, ["api", f"repos/{repo}/pulls/{pr_number}"], "PR metadata")
    try:
        snapshot = PullSnapshot(pr["head"]["sha"], pr["base"]["sha"],
                                pr["base"]["ref"], pr["changed_files"])
    except (KeyError, TypeError):
        raise ReviewSkipped("GitHub PR metadata is missing head, base or changed_files") from None
    if (not all(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha)
                for sha in (snapshot.head, snapshot.base))
            or not isinstance(snapshot.base_ref, str) or not snapshot.base_ref
            or type(snapshot.changed_files) is not int or snapshot.changed_files < 0):
        raise ReviewSkipped("GitHub PR metadata contains an invalid head, base or changed_files")
    return pr, snapshot


def require_current(gh, repo, pr_number, expected):
    pr, live = read_snapshot(gh, repo, pr_number)
    _check_snapshot(live, expected)
    return pr


def _check_snapshot(live, expected):
    if live.head != expected.head:
        raise ReviewSkipped(f"PR head moved to {live.head}")
    if (live.base, live.base_ref) != (expected.base, expected.base_ref):
        raise ReviewSkipped(f"PR base changed from {expected.base} to {live.base} or was retargeted")
    if live.changed_files != expected.changed_files:
        raise ReviewSkipped("GitHub changed_files count changed during review")


def _valid_path(path):
    return (isinstance(path, str) and "\x00" not in path
            and all(part not in {"", ".", ".."} for part in path.split("/")))


def read_files(gh, repo, pr_number, count):
    if count >= FILE_LIMIT:
        raise ReviewSkipped(f"GitHub reports {count} changed files, at or above its {FILE_LIMIT}-file listing cap")
    pages = _read_json(
        gh, ["api", f"repos/{repo}/pulls/{pr_number}/files?per_page={PAGE_SIZE}",
             "--paginate", "--slurp"], "changed-file pages",
    )
    if not isinstance(pages, list) or not pages or any(
        not isinstance(page, list) or len(page) > PAGE_SIZE or (count and not page)
        for page in pages
    ):
        raise ReviewSkipped("GitHub returned malformed changed-file pages")
    files = [file for page in pages for file in page]
    if len(files) != count:
        raise ReviewSkipped(f"incomplete changed-file listing: received {len(files)} of {count} files")

    paths = set()
    for file in files:
        if not isinstance(file, dict):
            raise ReviewSkipped("GitHub returned malformed changed-file metadata")
        path = file.get("filename")
        status = file.get("status")
        if (not _valid_path(path) or path in paths
                or not isinstance(status, str) or status not in FILE_STATUSES
                or type(file.get("changes")) is not int or file["changes"] < 0
                or (file.get("patch") is not None and not isinstance(file["patch"], str))
                or (status == "renamed" and (
                    not _valid_path(file.get("previous_filename"))
                    or file["previous_filename"] == path
                ))):
            raise ReviewSkipped("GitHub returned a duplicate path or malformed changed-file metadata")
        paths.add(path)
    return files


def document_kind(path):
    slug = top_level_enhancement_dir(path)
    if not slug:
        return None
    name = path.rsplit("/", 1)[-1].lower()
    if name == "design.md" or is_legacy_design(path):
        return "design"
    if name == "prd.md":
        return "PRD"
    if (name == "testplan.md" and path.count("/") == 2
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", slug)):
        return "test plan"
    return None


def select_documents(files):
    candidates = [(document_kind(file["filename"]), file["filename"])
                  for file in files if file["status"] not in {"removed", "unchanged"}]
    documents = [(kind, path) for kind, path in candidates if kind]
    duplicates = [kind for kind, count in Counter(kind for kind, _ in documents).items()
                  if count > 1]
    features = {top_level_enhancement_dir(path) for _, path in documents}
    reasons = []
    if duplicates:
        reasons.append(f"multiple changed documents of the same kind ({', '.join(sorted(duplicates))})")
    if len(features) > 1:
        reasons.append("changed review documents span multiple feature directories")
    if reasons:
        raise ReviewSkipped("; ".join(reasons), sorted(path for _, path in documents))
    return dict(documents)


def load_review_scope(gh, repo, pr_number, head, runner, *, base=None, preflight=None):
    if not re.fullmatch(r"[1-9][0-9]*", str(pr_number)):
        raise ReviewSkipped("invalid PR number")
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ReviewSkipped("missing or invalid requested PR head")
    pr, snapshot = read_snapshot(gh, repo, pr_number)
    if snapshot.head != head:
        raise ReviewSkipped(f"PR head moved to {snapshot.head}")
    if base is not None and base != (snapshot.base, snapshot.base_ref):
        raise ReviewSkipped(f"PR base moved to {snapshot.base} or was retargeted")
    if preflight is not None:
        _check_snapshot(snapshot, preflight)
    files = read_files(gh, repo, pr_number, snapshot.changed_files)
    require_current(gh, repo, pr_number, snapshot)
    documents = select_documents(files)
    kinds = {"PRD", "design"} if runner == "ep" else {"test plan"}
    if kinds.isdisjoint(documents):
        raise ReviewSkipped(f"no changed {'PRD or design' if runner == 'ep' else 'test plan'} at this head")
    return pr, snapshot, files, documents


def report_skip(head, skip):
    safe_head = head if re.fullmatch(r"[0-9a-f]{40}", head) else "(unresolved)"
    heading = f"SKIPPED automated document review for head {safe_head}"
    # JSON quotes control characters so filenames stay data in both surfaces.
    files = "\n".join(json.dumps(path) for path in skip.paths)
    hint = ("Do not use earlier automated review comments as a review of this head. "
            "Request human review or split the changes into PRs with one feature "
            "and at most one document of each kind. Rerun review on the current head.")
    print(f"{heading}: {skip}\n{files}\n{hint}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(f"\n### {heading}\n\n{html.escape(str(skip))}\n\n")
            if files:
                out.write(f"<pre>{html.escape(files)}</pre>\n\n")
            out.write(f"{hint}\n")


def expected_base():
    sha = os.environ.get("PR_BASE_SHA")
    ref = os.environ.get("PR_BASE_REF")
    return (sha, ref) if sha is not None or ref is not None else None


def expected_preflight():
    raw = os.environ.get("REVIEW_SCOPE_SNAPSHOT")
    if raw is None:
        return None
    try:
        return PullSnapshot(**json.loads(raw))
    except (TypeError, ValueError):
        raise ReviewSkipped("the workflow preflight snapshot is missing or malformed") from None


def acknowledge_comment(gh, repo):
    comment_id = os.environ.get("REVIEW_COMMENT_ID", "")
    if comment_id and re.fullmatch(r"[1-9][0-9]*", comment_id):
        gh(["api", f"repos/{repo}/issues/comments/{comment_id}/reactions",
            "-f", "content=eyes", "--silent"])


def set_output(name, value):
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as out:
            out.write(f"{name}={value}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("ep", "tp", "check-response"))
    mode = parser.parse_args().mode
    repo = os.environ["GITHUB_REPOSITORY"]
    pr_number = os.environ["PR_NUMBER"]
    head = os.environ["PR_HEAD_SHA"]

    try:
        if mode == "check-response":
            snapshot = PullSnapshot(**json.loads(os.environ["REVIEW_RESPONSE_SNAPSHOT"]))
            require_current(run_gh, repo, pr_number, snapshot)
        else:
            _, snapshot, _, _ = load_review_scope(
                run_gh, repo, pr_number, head, mode, base=expected_base(),
            )
            set_output("snapshot", snapshot.serialize())
    except ReviewSkipped as skip:
        report_skip(head, skip)
        return
    except ReviewReadError as error:
        sys.exit(str(error))
    set_output("eligible", "true")


if __name__ == "__main__":
    main()
