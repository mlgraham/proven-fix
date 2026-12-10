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

The inline tools model-check source in a temporary crate. `check_crate` builds in the supplied
crate directory. Use trusted crates because Cargo can run build scripts and procedural macros as
part of compilation. Each Kani invocation has a time limit (`PROVEN_FIX_TIMEOUT`, default 120 s).

## Connecting

- **Codex:** `codex mcp add proven-fix --env PATH="$PATH" -- uv run --directory "$PWD/server" proven-fix`
- **Claude Code:** `claude mcp add proven-fix -- uv run --directory "$PWD/server" proven-fix`
- **ChatGPT:** configure [OpenAI's Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
  with `uv run --directory /absolute/path/to/server proven-fix --demo-only` as the stdio command. Keep the
  tunnel client running. In ChatGPT go to Plugins → + → **Add custom MCP server**, choose
  **Tunnel**, select your tunnel and create a private plugin. Install it and start a new chat
  with `@Proven Fix` to try a tool call.

## Demo cases

Three bundled cases, each a real vulnerability class, run through `run_demo` (the only tool in
`--demo-only` mode). Each runs Kani on the original code, requires a concrete attacker input, then
runs the same harness on the patch.

| Case | Weakness | Kani's attacker input | Patch |
|---|---|---|---|
| `heartbeat` | CWE-125 over-read in `unsafe` code (Heartbleed class) | claimed length 16, payload 0 bytes | discard a message whose claimed length exceeds its payload |
| `read_record` | CWE-190 overflow bypasses a bounds check | `offset = usize::MAX, len = 7` | `checked_add` |
| `frame_length` | CWE-191 underflow crashes a parser | declared length 0 | `checked_sub` |

Each check takes under a second on a laptop. See [the rehearsal prompts](examples/functional/README.md)
for the local MCP workflow. Demo mode uses bundled, reviewed cases. The normal local server accepts
trusted Rust source and crates for separate checks in Codex.

The [Proven Fix skill](.agents/skills/proven-fix/SKILL.md) guides the local proof workflow and
links to the draft pull request preview.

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

Run only code you trust. The private tunnel controls access to the server. The inline source filter
and temporary directory do not provide OS isolation for the compiler. Before accepting untrusted
inputs, run the verifier in an isolated worker with no credentials, no access to private files and
no network access.
