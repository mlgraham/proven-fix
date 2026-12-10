"""Verify the restricted demo surface and the live Kani results it returns."""

import asyncio

import pytest

from proven_fix.kani import FailedCheck, HarnessResult, KaniRun, kani_available
from proven_fix.server import DEMO_URI, demo_mcp, run_demo


def test_demo_server_exposes_only_the_bundled_examples() -> None:
    tools = asyncio.run(demo_mcp.list_tools())
    assert [tool.name for tool in tools] == ["run_demo"]
    tool = tools[0]
    assert tool.input_schema["properties"]["case"]["enum"] == ["read_record", "heartbeat", "frame_length"]
    assert tool.meta["ui"]["resourceUri"] == DEMO_URI
    assert tool.output_schema is not None
    resources = asyncio.run(demo_mcp.list_resources())
    assert len(resources) == 1
    assert str(resources[0].uri) == DEMO_URI
    assert resources[0].mime_type == "text/html;profile=mcp-app"


def test_demo_requires_a_concrete_input_before_verifying(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def failed_run(source: str, harness: str, timeout: int) -> KaniRun:
        calls.append((source, harness, timeout))
        return KaniRun(ok=True, harnesses=[
            HarnessResult(harness, verified=False, failed_checks=[FailedCheck("assertion failed")]),
        ])

    monkeypatch.setattr("proven_fix.server.run_kani_on_source", failed_run)
    result = run_demo("read_record")

    assert result["status"] == "missing_counterexample"
    assert result["after"] is None
    assert len(calls) == 1


@pytest.mark.skipif(kani_available() is not None, reason="Kani not installed")
@pytest.mark.parametrize("case", ["read_record", "heartbeat", "frame_length"])
def test_demo_verifies_the_patch_with_the_same_harness(case: str) -> None:
    note = "Example review comment"
    result = run_demo(case, note)
    assert result["status"] == "verified", result
    assert result["review_note"] == note
    assert result["before"]["status"] == "reproduced"
    assert result["after"]["status"] == "verified"
    assert result["before"]["harnesses"][0]["harness"] == result["after"]["harnesses"][0]["harness"]
    assert result["counterexample"]["value"]
    assert "--- before.rs" in result["patch"]
    assert "kani::proof" in result["harness"]
