"""Tests for Kani output parsing and an end-to-end red/green run (skipped without Kani)."""

from pathlib import Path

import pytest

from proven_fix.kani import kani_available, source_problem, parse_kani_output, parse_playback_values, run_kani_on_source
from proven_fix.server import reproduce_finding, verify_patch

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "read_record" / "src" / "lib.rs"

KANI_OUTPUT = """Checking harness proofs::fixed_never_panics...
VERIFICATION:- SUCCESSFUL
Verification Time: 0.4847551s
Checking harness proofs::buggy_never_panics...
SUMMARY:
 ** 1 of 18 failed
Failed Checks: attempt to add with overflow
 File: "src/lib.rs", line 3, in read_record_buggy

VERIFICATION:- FAILED
Verification Time: 0.441874s
"""

PLAYBACK = """Concrete playback unit test for `proofs::buggy_never_panics`:
    let concrete_vals: Vec<Vec<u8>> = vec![
        // 255
        vec![255],
        // 18446744073709551615ul
        vec![255, 255, 255, 255, 255, 255, 255, 255],
        // 7ul
        vec![7, 0, 0, 0, 0, 0, 0, 0],
    ];
    kani::concrete_playback_run(concrete_vals, buggy_never_panics);
"""


def test_parse_kani_output_reads_each_harness() -> None:
    fixed, buggy = parse_kani_output(KANI_OUTPUT)
    assert fixed.harness == "proofs::fixed_never_panics" and fixed.verified and fixed.seconds == pytest.approx(0.4847551)
    assert not buggy.verified
    assert buggy.failed_checks[0].description == "attempt to add with overflow"
    assert (buggy.failed_checks[0].file, buggy.failed_checks[0].line) == ("src/lib.rs", 3)


def test_parse_playback_values() -> None:
    assert parse_playback_values(PLAYBACK) == ["255", "18446744073709551615", "7"]


needs_kani = pytest.mark.skipif(kani_available() is not None, reason="Kani not installed")


@needs_kani
def test_red_then_green_on_example() -> None:
    source = EXAMPLE.read_text()
    red = reproduce_finding(source, "buggy_never_panics", "length check can overflow")
    assert red["status"] == "reproduced"
    assert "18446744073709551615" in red["harnesses"][0]["counterexample_values"]
    green = verify_patch(source, "fixed_never_panics")
    assert green["status"] == "verified"


@needs_kani
def test_build_error_is_reported() -> None:
    run = run_kani_on_source("this is not rust")
    assert not run.ok and run.error


@pytest.mark.parametrize(
    "source",
    [
        'const K: &[u8] = include_bytes!("/etc/hosts");',
        'const S: &str = include_str! ("x");',
        'const H: &str = env!("HOME");',
        "#[path = \"/tmp/x.rs\"] mod x;",
        "mod secrets;",
        "pub(crate) mod other;",
        "fn f() { let _ = std::fs::read(\"/etc/hosts\"); }",
        "fn f() { std::process::Command::new(\"sh\"); }",
    ],
)
def test_unsafe_sources_are_refused(source: str) -> None:
    assert source_problem(source)
    assert not run_kani_on_source(source).ok


def test_example_source_is_accepted() -> None:
    assert source_problem(EXAMPLE.read_text()) is None
    assert source_problem("mod proofs { use super::*; }") is None
