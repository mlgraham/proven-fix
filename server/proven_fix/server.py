"""MCP server: reproduce a bug as a concrete failing input, then prove a patch removes it.

Runs locally. Transports: stdio (Codex, Claude Code, MCP Inspector) or streamable HTTP
(`--http`, for ChatGPT through a tunnel).
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from proven_fix.kani import KaniRun, run_kani, run_kani_on_source

logger = logging.getLogger(__name__)

INSTRUCTIONS = """Proven Fix checks Rust code with the Kani model checker.
Loop: write a Kani harness (#[cfg(kani)] #[kani::proof], inputs from kani::any()) that states the
property the finding violates; call reproduce_finding on the unpatched code; only when it is
reproduced, patch the code and call verify_patch with the SAME harness. Never call a patch fixed
unless verify_patch returns status "verified". Proofs are bounded: report the bounds honestly."""

mcp = MCPServer("proven-fix", instructions=INSTRUCTIONS)

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)


def _summarize(run: KaniRun, harness: str | None, expect_failure: bool) -> dict[str, Any]:
    if not run.ok:
        return {"status": "error", "error": run.error, "log_tail": run.log_tail}
    selected = [h for h in run.harnesses if harness is None or h.harness.split("::")[-1] == harness]
    if not selected:
        return {"status": "error", "error": f"harness {harness!r} not found", "harnesses": [h.harness for h in run.harnesses]}
    failing = [h for h in selected if not h.verified]
    if expect_failure:
        status = "reproduced" if failing else "not_reproduced"
    else:
        status = "still_failing" if failing else "verified"
    return {
        "status": status,
        "harnesses": [
            {
                "harness": h.harness,
                "verified": h.verified,
                "seconds": h.seconds,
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
    when Kani finds a failure, or "not_reproduced" when the harness passes. `finding` is a free-text
    description of the reported issue, echoed back for the record.
    """
    result = _summarize(run_kani_on_source(source, harness), harness, expect_failure=True)
    result["finding"] = finding
    return result


@mcp.tool(annotations=READ_ONLY, structured_output=True)
def verify_patch(source: str, harness: str) -> dict[str, Any]:
    """Prove a patch removes the failure.

    `source` is the patched src/lib.rs with the SAME harness used in reproduce_finding. Returns
    status "verified" when Kani proves every check, or "still_failing" with a new counterexample.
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


def main() -> None:
    parser = argparse.ArgumentParser(prog="proven-fix")
    parser.add_argument("--http", action="store_true", help="serve streamable HTTP at /mcp instead of stdio")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if args.http:
        mcp.run(transport="streamable-http", host="127.0.0.1", port=args.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
