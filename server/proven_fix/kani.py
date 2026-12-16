"""Run Kani on a Rust crate and turn its output into structured results.

The verifier only ever compiles and model-checks the code it is given; it never runs the
target program. Each run is bounded by a timeout.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import signal
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = int(os.environ.get("PROVEN_FIX_TIMEOUT", "120"))

CARGO_TOML = """[package]
name = "proven_fix_check"
version = "0.1.0"
edition = "2021"

[lints.rust]
unexpected_cfgs = { level = "warn", check-cfg = ['cfg(kani)'] }
"""

HARNESS_HEADER = re.compile(r"^Checking harness (?P<name>\S+)\.\.\.$")
VERDICT = re.compile(r"^VERIFICATION:- (?P<verdict>SUCCESSFUL|FAILED)$")
TIME = re.compile(r"^Verification Time: (?P<seconds>[0-9.]+)s$")
FAILED_CHECK = re.compile(r"^Failed Checks: (?P<description>.+)$")
FAILED_AT = re.compile(r'^ File: "(?P<file>[^"]+)", line (?P<line>\d+), in (?P<function>\S+)$')
SUMMARY = re.compile(r"^ \*\* \d+ of (?P<total>\d+) failed(?P<detail>.*)$")
UNREACHABLE = re.compile(r"(\d+) unreachable")
# Failures that mean "Kani could not finish", not "the code is wrong".
INCOMPLETE_CHECK = re.compile(r"^unwinding assertion|is not currently supported by Kani")
PLAYBACK_VALUE = re.compile(r"^\s*// (?P<value>-?[0-9]+)(?P<suffix>[a-z0-9]*)$")


@dataclass
class FailedCheck:
    """One property Kani found violated."""

    description: str
    file: str | None = None
    line: int | None = None
    function: str | None = None

    @property
    def is_violation(self) -> bool:
        """False when the check failed only because of an unwinding or tool limit."""
        return not INCOMPLETE_CHECK.search(self.description)


@dataclass
class HarnessResult:
    """Kani's verdict for one harness."""

    harness: str
    verified: bool
    seconds: float | None = None
    failed_checks: list[FailedCheck] = field(default_factory=list)
    counterexample: list[str] = field(default_factory=list)
    checks_total: int | None = None
    checks_unreachable: int = 0

    @property
    def vacuous(self) -> bool:
        """True when Kani reached no checks, so a pass says nothing about the code."""
        return self.checks_total is None or self.checks_total <= self.checks_unreachable

    @property
    def violated(self) -> bool:
        return any(check.is_violation for check in self.failed_checks)


@dataclass
class KaniRun:
    """Everything one `cargo kani` invocation produced."""

    ok: bool
    harnesses: list[HarnessResult]
    error: str | None = None
    log_tail: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def kani_available() -> str | None:
    """Return None when cargo-kani can run, otherwise a setup hint."""
    if shutil.which("cargo-kani") is None:
        return (
            "cargo-kani not found on PATH. Install with "
            "`cargo install --locked kani-verifier && cargo kani setup` "
            "and make sure ~/.cargo/bin is on PATH."
        )
    if shutil.which("rustup") is None:
        return "rustup not found on PATH; Kani needs it to manage its pinned toolchain."
    return None


def parse_kani_output(text: str) -> list[HarnessResult]:
    """Parse `cargo kani` output into one result per harness, in run order."""
    results: list[HarnessResult] = []
    current: HarnessResult | None = None
    pending_check: FailedCheck | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if match := HARNESS_HEADER.match(line):
            current = HarnessResult(harness=match["name"], verified=False)
            results.append(current)
            continue
        if current is None:
            continue
        if match := SUMMARY.match(line):
            current.checks_total = int(match["total"])
            unreachable = UNREACHABLE.search(match["detail"])
            current.checks_unreachable = int(unreachable[1]) if unreachable else 0
        elif match := FAILED_CHECK.match(line):
            pending_check = FailedCheck(description=match["description"])
            current.failed_checks.append(pending_check)
        elif (match := FAILED_AT.match(line)) and pending_check is not None:
            pending_check.file = match["file"]
            pending_check.line = int(match["line"])
            pending_check.function = match["function"]
            pending_check = None
        elif match := VERDICT.match(line):
            current.verified = match["verdict"] == "SUCCESSFUL"
        elif match := TIME.match(line):
            current.seconds = float(match["seconds"])
    return results


def parse_playback_values(text: str) -> list[str]:
    """Pull the concrete input values Kani prints as comments in its playback test."""
    values: list[str] = []
    in_test = False
    for line in text.splitlines():
        if "Concrete playback unit test" in line:
            in_test = True
            continue
        if in_test and (match := PLAYBACK_VALUE.match(line)):
            values.append(match["value"])
        if in_test and line.strip().startswith("kani::concrete_playback_run"):
            break
    return values


def _run(command: list[str], crate_dir: Path, timeout: int) -> tuple[int, str]:
    logger.info("running %s in %s", " ".join(command), crate_dir)
    # A new session lets a timeout stop the whole process tree: cargo starts the solver as a
    # grandchild, which would otherwise keep running and hold the output pipes open.
    with subprocess.Popen(
        command,
        cwd=crate_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    ) as process:
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            raise
        return process.returncode, stdout + stderr


def run_kani(crate_dir: Path, harness: str | None = None, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> KaniRun:
    """Run Kani on a crate. On a failed harness, also fetch the concrete counterexample."""
    if hint := kani_available():
        return KaniRun(ok=False, harnesses=[], error=hint)
    command = ["cargo", "kani"]
    if harness:
        command += ["--harness", harness]
    try:
        _, output = _run(command, crate_dir, timeout)
    except subprocess.TimeoutExpired:
        return KaniRun(ok=False, harnesses=[], error=f"Kani timed out after {timeout}s")
    harnesses = parse_kani_output(output)
    if not harnesses:
        return KaniRun(ok=False, harnesses=[], error="Kani ran no harnesses (build error?)", log_tail=output[-3000:])
    for result in harnesses:
        if result.verified:
            continue
        name = result.harness.split("::")[-1]
        try:
            _, playback = _run(
                ["cargo", "kani", "--harness", name, "-Z", "concrete-playback", "--concrete-playback=print"],
                crate_dir,
                timeout,
            )
            result.counterexample = parse_playback_values(playback)
        except subprocess.TimeoutExpired:
            logger.warning("concrete playback timed out for %s", name)
    return KaniRun(ok=True, harnesses=harnesses, log_tail=output[-1500:])


# Source that could read the host machine at compile time, or pull in other files, is refused:
# a counterexample would otherwise leak file contents or environment values to the caller.
# This is best effort, not a security boundary: run the server in an isolated worker before
# accepting source from anyone you don't trust.
FORBIDDEN_SOURCE = re.compile(
    r"\b(include|env|asm)\s*!"
    r"|\b(include_str|include_bytes|option_env|global_asm)\b"
    r"|#\s*!?\s*\[\s*path\b"
    r"|#\s*!?\s*\[[^\]]*\bpath\s*="
    r"|\bmod\s+[$\w#]+\s*;"
    r"|\bextern\s+crate\b"
    r"|\bstd::(fs|env|process|net)\b",
)
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


def source_problem(source: str) -> str | None:
    """Return why `source` is refused, or None when it is acceptable."""
    # Check with comments removed too, so `include_str/**/!` can't hide from the pattern.
    match = FORBIDDEN_SOURCE.search(source) or FORBIDDEN_SOURCE.search(BLOCK_COMMENT.sub(" ", source))
    if match:
        return (
            f"refused: source uses `{match.group(0).strip()}`. Inline sources must be self-contained "
            "and must not read files, the environment or the network."
        )
    return None


def run_kani_on_source(source: str, harness: str | None = None, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> KaniRun:
    """Write `source` as src/lib.rs of a throwaway crate and run Kani on it."""
    if problem := source_problem(source):
        return KaniRun(ok=False, harnesses=[], error=problem)
    base = os.environ.get("PROVEN_FIX_WORKDIR") or None
    with tempfile.TemporaryDirectory(prefix="proven-fix-", dir=base) as workdir:
        crate_dir = Path(workdir)
        (crate_dir / "src").mkdir()
        (crate_dir / "Cargo.toml").write_text(CARGO_TOML)
        (crate_dir / "src" / "lib.rs").write_text(source)
        return run_kani(crate_dir, harness, timeout)
