# Proven Fix

Turn a security finding into a fix you can trust. Proven Fix reproduces the bug as a concrete
failing input, then proves the patched code can't fail that way, using the
[Kani](https://model-checking.github.io/kani/) model checker. It runs as a local MCP server, so it
works from ChatGPT, Codex, Claude Code or any MCP client. Free, and everything runs on your machine.

```
finding ──▶ reproduce_finding ──▶ red: counterexample (e.g. off = usize::MAX, len = 7)
patch   ──▶ verify_patch      ──▶ green: verified, within the harness's bounds
```

## Quick start

```bash
./scripts/setup.sh        # checks Rust, rustup, Kani, uv; runs a real red/green self-test
```

Or paste [SETUP_PROMPT.md](SETUP_PROMPT.md) into your coding agent and let it do the setup.

## Tools

| Tool | What it does |
|---|---|
| `reproduce_finding(source, harness, finding)` | Runs the harness on the unpatched code. `reproduced` comes back with the violated check and the concrete input values. |
| `verify_patch(source, harness)` | Runs the same harness on the patched code. `verified`, or `still_failing` with a new counterexample. |
| `check_crate(crate_path, harness)` | Runs Kani on a crate already on your machine. |

All three are read-only: they compile and model-check code in a throwaway directory and never run
the program itself. Each run has a time limit (`PROVEN_FIX_TIMEOUT`, default 120 s).

## Connecting

- **Codex:** `codex mcp add proven-fix --env PATH="$PATH" -- uv run --directory "$PWD/server" proven-fix`
- **Claude Code:** `claude mcp add proven-fix -- uv run --directory "$PWD/server" proven-fix`
- **ChatGPT:** run `uv run --directory server proven-fix --http` (serves `http://127.0.0.1:8787/mcp`),
  expose it with OpenAI's Secure MCP Tunnel or a free tunnel such as `cloudflared tunnel --url
  http://127.0.0.1:8787`, then in ChatGPT go to Plugins → + → **Add custom MCP server** and use the
  HTTPS URL ending in `/mcp`.

## Example

`examples/read_record` holds a length check that can overflow (`off + len`) and its fix
(`checked_add`). Kani finds the overflow with `off = 18446744073709551615, len = 7` and proves the
fixed version in about half a second.

## Honest limits

Kani proofs are **bounded**: they hold for the input sizes and loop unwinding the harness sets. A
`verified` result means "no counterexample exists within these bounds", and the tools say so.

## Security and contributing

No API keys are needed for the core loop. Never commit secrets: `.env` is gitignored and a
pre-commit hook (`scripts/check-secrets.sh`, using gitleaks when installed) blocks likely keys.
