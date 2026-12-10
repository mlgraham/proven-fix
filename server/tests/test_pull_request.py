import json

import pytest

from proven_fix.pull_request import Draft, publish_draft


def sample_draft() -> Draft:
    return Draft(
        repo="example/proof-demo",
        base="main",
        head="fix/record-overflow",
        base_sha="a" * 40,
        head_sha="b" * 40,
        harness="src/proofs.rs",
        title="Reject offset overflow in read_record",
        body="The same harness reproduced the failure and verified the patch.\n",
    )


def test_approval_matches_the_exact_draft() -> None:
    draft = sample_draft()
    changed = Draft(**{**draft.__dict__, "body": draft.body + "Different content.\n"})
    assert draft.approval_code != changed.approval_code

    def forbidden(*args, **kwargs):
        pytest.fail("The GitHub CLI must not run without matching approval")

    with pytest.raises(ValueError, match="approval"):
        publish_draft(changed, draft.approval_code, run=forbidden)


def test_publish_checks_both_remote_refs_before_opening_draft() -> None:
    draft = sample_draft()
    calls = []

    def run(command, *, body=None):
        calls.append((command, body))
        if command[1] == "api":
            ref = command[-1]
            return json.dumps({"object": {"sha": draft.base_sha if ref.endswith("/main") else draft.head_sha}})
        return "https://github.com/example/proof-demo/pull/1\n"

    url = publish_draft(draft, draft.approval_code, run=run)
    assert url == "https://github.com/example/proof-demo/pull/1"
    assert [entry[0][1] for entry in calls] == ["api", "api", "pr"]
    command, body = calls[-1]
    assert command[:4] == ["gh", "pr", "create", "--draft"]
    assert command[command.index("--head") + 1] == draft.head
    assert command[command.index("--body-file") + 1] == "-"
    assert body == draft.body


def test_publish_stops_if_the_remote_branch_changed() -> None:
    draft = sample_draft()

    def run(command, *, body=None):
        assert command[1] == "api"
        return json.dumps({"object": {"sha": "c" * 40}})

    with pytest.raises(ValueError, match="changed"):
        publish_draft(draft, draft.approval_code, run=run)
