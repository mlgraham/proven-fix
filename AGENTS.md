# AGENTS.md — working on Proven Fix

Instructions for coding agents (Codex, Claude Code). Read this first, then `HANDOFF.local.md` if it
exists (private, gitignored: current status and machine-specific setup).

## What this is

A local MCP server that reproduces a bug as a concrete failing input and proves a patch removes it,
using the Kani model checker for Rust. Product loop: **finding → reproduce (red) → patch → verify
(green) → PR with the harness included.** Free and local-first; this repository will be open-sourced.

## Layout

| Path | What |
|---|---|
| `server/proven_fix/kani.py` | Runs `cargo kani`, parses verdicts, failed checks and concrete-playback values; inline-source filter |
| `server/proven_fix/server.py` | MCP tools: `reproduce_finding`, `verify_patch`, `check_crate` (stdio, or `--http` on 127.0.0.1:8787/mcp) |
| `server/tests/` | pytest; includes a real Kani red/green run (skipped when Kani is absent) |
| `examples/read_record/` | Overflowing length check (`off + len`) and its `checked_add` fix, with two harnesses |
| `scripts/setup.sh` | Dependency check, PATH hint, self-test, connect commands |
| `scripts/check-secrets.sh`, `.githooks/pre-commit` | Blocks likely secrets and `.env` files (gitleaks when installed) |
| `site/index.html` | Static landing page (deployed separately as a Cloudflare Pages project) |
| `SETUP_PROMPT.md` | Paste-in prompt for new users' agents |

## Commands

```bash
export PATH="$PATH:$HOME/.cargo/bin"          # cargo-kani lives here; append, don't prepend
cd server && uv sync --extra dev && uv run pytest -q   # expect all tests to pass (~20 s, real Kani)
uv run proven-fix                              # stdio MCP server
uv run proven-fix --http --port 8787           # streamable HTTP at /mcp (local only)
```

The MCP SDK is `mcp` 2.x: the server class is `MCPServer` (`mcp.server.mcpserver`), not FastMCP.
Tools must return a typed value (`dict[str, Any]`) with `structured_output=True` so clients get
`structuredContent`.

## Rules (non-negotiable)

1. **No secrets or personal details in commits or Markdown.** No API keys, tunnel credentials,
   account IDs, emails or names. Secrets live in the OS keychain or a gitignored `.env`.
   Private notes go in `*.local.md` (gitignored). Keep the pre-commit hook enabled
   (`git config core.hooksPath .githooks`).
2. **Never call a patch fixed unless `verify_patch` returns `verified`.** Proofs are bounded; say so.
3. **Tools stay read-only and sandboxed.** They model-check code in a throwaway directory, never run
   the target program, and enforce a timeout. Inline sources that read files, the environment or
   other modules at compile time are refused (`FORBIDDEN_SOURCE` in `kani.py`); keep that filter and
   its tests when changing anything near it.
4. **Never expose the server on a public URL.** Reach ChatGPT through OpenAI's Secure MCP Tunnel
   (`tunnel-client`, outbound-only), not ngrok or a public quick tunnel.
5. **Core before bells:** widget UI, MCP Events and polish only after the core loop works end to end
   in ChatGPT and Codex.
6. Commit messages: `[Proven Fix]: summary` plus bullets. No AI attribution lines. Do not push or
   publish without the maintainer's explicit go-ahead.
7. Test-first for new behavior; keep `uv run pytest -q` green.

## Next work (in order)

1. Confirm a ChatGPT tool call through the tunnel (`check_crate` on `examples/read_record`).
2. Codex Security handoff: can a Codex Security finding be passed to `reproduce_finding` in one
   conversation? If not, accept pasted findings and GitHub code-scanning alerts.
3. Generality: 2–3 more seeded bugs (parser off-by-one, unchecked index) where the agent writes the
   harness itself; each red → green in ≤3 tries, each Kani run under 60 s.
4. `open_pull_request` tool using the user's own `gh` login, with explicit confirmation.
5. Then: skill file (`SKILL.md`) with the loop and honesty rules; red/green widget.
