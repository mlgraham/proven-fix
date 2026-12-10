"""Preview and open a draft PR from a local Codex session."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import quote


@dataclass(frozen=True)
class Draft:
    repo: str
    base: str
    head: str
    base_sha: str
    head_sha: str
    harness: str
    title: str
    body: str

    @property
    def approval_code(self) -> str:
        content = json.dumps(asdict(self), sort_keys=True).encode("utf-8")
        return hashlib.sha256(content).hexdigest()


def _run(command: list[str], *, body: str | None = None) -> str:
    return subprocess.run(
        command,
        input=body,
        env={**os.environ, "GH_PROMPT_DISABLED": "1"},
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def publish_draft(draft: Draft, approval: str, *, run=_run) -> str:
    """Open a draft only after approval of the preview and a check of both remote refs."""
    if approval != draft.approval_code:
        raise ValueError("The approval code does not match this draft. Review a fresh preview.")

    for branch, sha in ((draft.base, draft.base_sha), (draft.head, draft.head_sha)):
        ref = f"repos/{draft.repo}/git/ref/heads/{quote(branch, safe='/')}"
        remote = run(["gh", "api", "--hostname", "github.com", ref])
        if json.loads(remote)["object"]["sha"] != sha:
            raise ValueError(f"Remote branch {branch} differs from the preview or has changed.")

    return run([
        "gh", "pr", "create", "--draft",
        "--repo", f"github.com/{draft.repo}",
        "--base", draft.base,
        "--head", draft.head,
        "--title", draft.title,
        "--body-file", "-",
    ], body=draft.body).strip()


def _load_draft(args: argparse.Namespace) -> Draft:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        raise ValueError("Use a GitHub repository in OWNER/REPO format.")
    if args.base == args.head:
        raise ValueError("Choose different base and head branches.")
    for branch in (args.base, args.head):
        _run(["git", "check-ref-format", f"refs/heads/{branch}"])

    base_sha = _run(["git", "rev-parse", "--verify", f"refs/heads/{args.base}^{{commit}}"]).strip()
    head_sha = _run(["git", "rev-parse", "--verify", f"refs/heads/{args.head}^{{commit}}"]).strip()
    if base_sha == head_sha:
        raise ValueError("The base and head point to the same commit.")
    harness = PurePosixPath(args.harness)
    if harness.is_absolute() or ".." in harness.parts or harness.suffix != ".rs":
        raise ValueError("Use a repository relative path to the committed Rust proof harness.")
    kind = _run(["git", "cat-file", "-t", f"{head_sha}:{harness.as_posix()}"]).strip()
    if kind != "blob":
        raise ValueError("The selected head does not contain a Rust proof harness at that path.")
    body = args.body_file.read_text(encoding="utf-8")
    if not args.title.strip() or not body.strip():
        raise ValueError("A title and proof summary are required.")

    return Draft(args.repo, args.base, args.head, base_sha, head_sha, harness.as_posix(), args.title, body)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="GitHub OWNER/REPO")
    parser.add_argument("--base", required=True, help="local branch matching the remote base")
    parser.add_argument("--head", required=True, help="local branch matching the remote head")
    parser.add_argument("--harness", required=True, help="repository relative harness path in the head commit")
    parser.add_argument("--title", required=True)
    parser.add_argument("--body-file", required=True, type=Path)
    parser.add_argument("--approve", help="exact approval code from a reviewed preview")
    args = parser.parse_args()

    try:
        draft = _load_draft(args)
        if args.approve:
            print(publish_draft(draft, args.approve))
            return
        stat = _run(["git", "diff", "--stat", f"{draft.base_sha}...{draft.head_sha}", "--"])
        if not stat.strip():
            raise ValueError("The selected head has no changes to review against the base.")
        print(f"Draft PR for {draft.repo}\n{draft.head} ({draft.head_sha}) → {draft.base} ({draft.base_sha})")
        print(f"Harness: {draft.harness}\n\n{stat}\n{draft.title}\n\n{draft.body}")
        print(f"Approval code: {draft.approval_code}")
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"{error.stderr.strip() or f'{error.cmd[0]} returned {error.returncode}'}\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
