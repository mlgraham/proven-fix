"""MCP server: reproduce a bug as a concrete failing input, then prove a patch removes it.

Runs locally. Transports: stdio (Codex, Claude Code, MCP Inspector) or streamable HTTP
(`--http`, for ChatGPT through a tunnel).
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass
from difflib import unified_diff
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.apps import Apps, ResourceCsp
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from proven_fix.kani import KaniRun, run_kani, run_kani_on_source

logger = logging.getLogger(__name__)

INSTRUCTIONS = """Proven Fix checks Rust code with the Kani model checker.
Loop: write a Kani harness (#[cfg(kani)] #[kani::proof], inputs from kani::any()) that states the
property the finding violates; call reproduce_finding on the unpatched code; only when it is
reproduced, patch the code and call verify_patch with the SAME harness. Never call a patch fixed
unless verify_patch returns status "verified". Proofs are bounded: report the bounds honestly."""

mcp = MCPServer("proven-fix", instructions=INSTRUCTIONS)

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
DEMO_URI = "ui://proven-fix/proof-v1.html"
DEMO_ROOT = Path(__file__).with_name("demos")
DEMO_TIMEOUT_SECONDS = 15
DemoName = Literal["read_record", "heartbeat", "frame_length"]
demo_apps = Apps()


@dataclass(frozen=True)
class DemoCase:
    title: str
    weakness: str
    property: str
    bounds: str
    harness_name: str
    input_labels: tuple[str, ...]


DEMO_CASES: dict[DemoName, DemoCase] = {
    "read_record": DemoCase(
        "Bounds-check bypass by integer overflow",
        "CWE-190 leading to CWE-125: attacker-controlled offset + length wraps past the bounds check.",
        "A record range must reject offset-plus-length overflow and must never return a slice outside the buffer.",
        "Every usize offset and length (full 64-bit range) over an 8-byte buffer.",
        "record_range_is_in_bounds",
        ("offset", "length"),
    ),
    "heartbeat": DemoCase(
        "Heartbeat over-read (Heartbleed class)",
        "CWE-125 in unsafe code: the reply trusts the length the client claims, not the bytes it sent.",
        "The reply must never read past the request or echo more bytes than the client sent.",
        "Every u16 claimed length, with actual payloads of 0 to 4 bytes.",
        "reply_never_reads_past_the_request",
        ("claimed length", "actual payload bytes"),
    ),
    "frame_length": DemoCase(
        "Frame-length underflow (remote crash)",
        "CWE-191: a declared frame length smaller than the header underflows and panics the parser.",
        "The parser must never panic and must return a body that matches the declared length.",
        "Every u16 declared length, with received frames of 4 to 8 bytes.",
        "frame_parser_never_panics",
        ("declared length", "bytes received"),
    ),
}


def _summarize(run: KaniRun, harness: str | None, expect_failure: bool) -> dict[str, Any]:
    if not run.ok:
        return {"status": "error", "error": run.error, "log_tail": run.log_tail}
    selected = [h for h in run.harnesses if harness is None or h.harness.split("::")[-1] == harness]
    if not selected:
        return {"status": "error", "error": f"harness {harness!r} not found", "harnesses": [h.harness for h in run.harnesses]}
    reason = None
    if any(not h.verified and h.violated for h in selected):
        status = "reproduced" if expect_failure else "still_failing"
    elif any(not h.verified for h in selected):
        status = "inconclusive"
        reason = "Kani hit a limit (such as too low a loop unwind) without finding a violation. Raise the unwind or simplify the harness."
    elif any(h.vacuous for h in selected):
        status = "inconclusive"
        reason = "The harness passed with no reachable checks, so it proves nothing. Check its assumptions and assertions."
    else:
        status = "not_reproduced" if expect_failure else "verified"
    return {
        "status": status,
        "reason": reason,
        "harnesses": [
            {
                "harness": h.harness,
                "verified": h.verified,
                "seconds": h.seconds,
                "checks_total": h.checks_total,
                "checks_unreachable": h.checks_unreachable,
                "failed_checks": [vars(check) for check in h.failed_checks],
                "counterexample_values": h.counterexample,
            }
            for h in selected
        ],
        "note": "Kani proofs hold within the harness's input bounds and unwinding limits.",
    }


@mcp.tool(annotations=READ_ONLY, structured_output=True)
def reproduce_finding(source: str, harness: str, finding: str = "") -> dict[str, Any]:
    """Reproduce a bug before fixing it.

    `source` is the complete src/lib.rs of a single-file Rust crate, including the Kani harness
    named `harness`. Returns status "reproduced" with the violated check and concrete input values
    when Kani finds a violation, "not_reproduced" when the harness passes, or "inconclusive" with a
    reason when Kani hit a limit or the harness checked nothing. `finding` is a free-text description
    of the reported issue, echoed back for the record.
    """
    result = _summarize(run_kani_on_source(source, harness), harness, expect_failure=True)
    result["finding"] = finding
    return result


@mcp.tool(annotations=READ_ONLY, structured_output=True)
def verify_patch(source: str, harness: str) -> dict[str, Any]:
    """Prove a patch removes the failure.

    `source` is the patched src/lib.rs with the SAME harness used in reproduce_finding. Returns
    status "verified" when Kani proves every check, "still_failing" with a new counterexample, or
    "inconclusive" with a reason. This tool cannot tell whether the harness was changed, so compare it
    with the one used in reproduce_finding.
    """
    return _summarize(run_kani_on_source(source, harness), harness, expect_failure=False)


@mcp.tool(annotations=READ_ONLY, structured_output=True)
def check_crate(crate_path: str, harness: str = "") -> dict[str, Any]:
    """Run Kani on a Rust crate already on this machine (for Codex and local agents).

    `crate_path` is the directory holding Cargo.toml. Returns each harness's verdict, failed
    checks and counterexample values.
    """
    crate_dir = Path(crate_path).expanduser().resolve()
    if not (crate_dir / "Cargo.toml").is_file():
        return {"status": "error", "error": f"no Cargo.toml in {crate_dir}"}
    run = run_kani(crate_dir, harness or None)
    summary = _summarize(run, harness or None, expect_failure=False)
    if summary["status"] in ("verified", "still_failing"):
        summary["status"] = "all_verified" if summary["status"] == "verified" else "some_failing"
    return summary


@demo_apps.tool(
    resource_uri=DEMO_URI,
    title="Run a Proven Fix example",
    annotations=READ_ONLY,
    structured_output=True,
    meta={
        "openai/toolInvocation/invoking": "Checking the same property before and after…",
        "openai/toolInvocation/invoked": "Proof results ready",
    },
)
def run_demo(
    case: DemoName,
    review_note: Annotated[str, Field(max_length=1500)] = "",
) -> dict[str, Any]:
    """Run Kani on a bundled Rust example before and after its candidate patch.

    Cases are real vulnerability classes: read_record (offset + length overflow bypasses a bounds
    check), heartbeat (Heartbleed-class over-read in unsafe code) and frame_length (length underflow
    that crashes a parser). If the user supplies a review comment about that example, pass it as review_note for context. The note is displayed
    as text and never changes the bundled source, patch or proof harness.
    """
    example = DEMO_CASES[case]
    folder = DEMO_ROOT / case
    before_source = (folder / "before.rs").read_text(encoding="utf-8")
    after_source = (folder / "after.rs").read_text(encoding="utf-8")
    harness = (folder / "harness.rs").read_text(encoding="utf-8")

    before = _summarize(
        run_kani_on_source(before_source + "\n" + harness, example.harness_name, DEMO_TIMEOUT_SECONDS),
        example.harness_name,
        expect_failure=True,
    )
    failed_harness = next(iter(before.get("harnesses", [])), {})
    values = failed_harness.get("counterexample_values", [])
    after = None
    counterexample = None
    status = before["status"]
    if status == "reproduced":
        status = "missing_counterexample"
        if values and failed_harness.get("failed_checks"):
            counterexample = {
                "input": " and ".join(example.input_labels),
                "value": ", ".join(values),
                "display": "; ".join(
                    f"{label} = {value}" for label, value in zip(example.input_labels, values)
                ),
            }
            after = _summarize(
                run_kani_on_source(after_source + "\n" + harness, example.harness_name, DEMO_TIMEOUT_SECONDS),
                example.harness_name,
                expect_failure=False,
            )
            status = after["status"]

    return {
        "status": status,
        "case": case,
        "title": example.title,
        "weakness": example.weakness,
        "property": example.property,
        "bounds": example.bounds,
        "review_note": review_note,
        "counterexample": counterexample,
        "before": before,
        "after": after,
        "patch": "".join(unified_diff(
            before_source.splitlines(keepends=True),
            after_source.splitlines(keepends=True),
            fromfile="before.rs",
            tofile="after.rs",
        )),
        "harness": harness,
    }


demo_apps.add_html_resource(
    DEMO_URI,
    (DEMO_ROOT / "proof.html").read_text(encoding="utf-8"),
    title="Proven Fix proof results",
    prefers_border=True,
    csp=ResourceCsp(connect_domains=[], resource_domains=[]),
)
demo_mcp = MCPServer(
    "proven-fix",
    instructions=(
        "Run the requested bundled security case with run_demo: read_record, heartbeat or frame_length. "
        "Pass a review comment only "
        "when the user supplies one about that case. "
        "Report the tool's actual status, witness and input bounds. Only claim verification when "
        "the tool returns verified."
    ),
    extensions=[demo_apps],
)


def main() -> None:
    parser = argparse.ArgumentParser(prog="proven-fix")
    parser.add_argument("--demo-only", action="store_true", help="serve only the bundled proof examples")
    parser.add_argument("--http", action="store_true", help="serve streamable HTTP at /mcp instead of stdio")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    server = demo_mcp if args.demo_only else mcp
    if args.http:
        server.run(transport="streamable-http", host="127.0.0.1", port=args.port)
    else:
        server.run()


if __name__ == "__main__":
    main()
