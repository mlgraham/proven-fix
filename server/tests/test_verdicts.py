"""A verdict must mean what it says: no false "verified", no false "reproduced"."""

import os
import stat
import time
from pathlib import Path

import pytest

from proven_fix.kani import kani_available, parse_kani_output, run_kani, source_problem
from proven_fix.server import check_crate, reproduce_finding, verify_patch

needs_kani = pytest.mark.skipif(kani_available() is not None, reason="Kani not installed")

BUGGY = "pub fn next(value: u8) -> u8 { value + 1 }\n"
ASSUMES_FALSE = BUGGY + """
#[cfg(kani)]
#[kani::proof]
fn check() { let value: u8 = kani::any(); kani::assume(false); next(value); }
"""
CHECKS_NOTHING = BUGGY + """
#[cfg(kani)]
#[kani::proof]
fn check() {}
"""
CORRECT_LOOP_LOW_UNWIND = """
pub fn count(limit: u8) -> u32 {
    let mut total = 0u32;
    let mut index = 0;
    while index < limit { total += 1; index += 1; }
    total
}
#[cfg(kani)]
#[kani::proof]
#[kani::unwind(3)]
fn check() { let limit: u8 = kani::any(); kani::assume(limit < 10); assert!(count(limit) == limit as u32); }
"""


def test_parser_counts_reachable_checks() -> None:
    (result,) = parse_kani_output(
        "Checking harness check...\nSUMMARY:\n ** 0 of 5 failed (2 unreachable)\n\nVERIFICATION:- SUCCESSFUL\n"
    )
    assert (result.checks_total, result.checks_unreachable) == (5, 2)
    assert not result.vacuous


@needs_kani
@pytest.mark.parametrize("source", [ASSUMES_FALSE, CHECKS_NOTHING])
def test_harness_that_tests_nothing_is_never_verified(source: str) -> None:
    result = verify_patch(source, "check")
    assert result["status"] == "inconclusive"
    assert "no reachable checks" in result["reason"]


@needs_kani
@pytest.mark.parametrize("tool", [reproduce_finding, verify_patch])
def test_unwinding_limit_is_not_a_bug(tool) -> None:
    result = tool(CORRECT_LOOP_LOW_UNWIND, "check")
    assert result["status"] == "inconclusive"
    assert "unwind" in result["reason"]


@needs_kani
def test_check_crate_does_not_pass_a_vacuous_harness(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "Cargo.toml").write_text('[package]\nname = "sample"\nversion = "0.1.0"\nedition = "2021"\n')
    (tmp_path / "src" / "lib.rs").write_text(ASSUMES_FALSE)
    assert check_crate(str(tmp_path))["status"] == "inconclusive"


@pytest.mark.parametrize(
    "source",
    [
        '#[cfg_attr(all(), path = "/tmp/x.rs")] mod x;',
        '#[cfg_attr(all(), path = "/tmp/x.rs")]\nmod x { }',
        "fn a() {} mod x;",
        "mod /* hidden */ x;",
        "mod r#x;",
        'const S: &str = include_str/* hidden */!("/etc/hosts");',
        'macro_rules! call { ($name:ident) => { $name!("/etc/hosts") } } const S: &str = call!(include_str);',
    ],
)
def test_filter_refuses_known_bypasses(source: str) -> None:
    assert source_problem(source)


def test_timeout_stops_child_processes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """cargo starts cbmc as a grandchild; the limit has to apply to the whole tree."""
    marker = tmp_path / "survived"
    for name in ("cargo", "cargo-kani", "rustup"):
        script = tmp_path / name
        script.write_text(f"#!/bin/sh\n(sleep 4; touch '{marker}') &\nwait\n")
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    started = time.monotonic()
    run = run_kani(tmp_path, timeout=1)
    assert not run.ok and "timed out" in (run.error or "")
    assert time.monotonic() - started < 3
    time.sleep(4)
    assert not marker.exists()
