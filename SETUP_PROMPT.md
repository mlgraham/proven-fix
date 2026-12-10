# New-user setup prompt

Paste this into Codex, Claude Code or another coding agent, from inside a clone of this repository.

---

Set up Proven Fix on this machine. Work step by step and tell me before installing anything.

1. Run `./scripts/setup.sh` and read every `TODO` line it prints.
2. For each TODO, show me the exact install command and wait for my OK before running it.
   Kani needs rustup: if my Rust came from a package manager without rustup, install rustup the
   way that manager recommends (macOS Homebrew: `brew install rustup`) rather than replacing my Rust.
3. Make sure `~/.cargo/bin` is on my PATH by APPENDING `export PATH="$PATH:$HOME/.cargo/bin"` to my
   shell profile (ask first), so my existing cargo stays the default.
4. Rerun `./scripts/setup.sh` until it prints "Self-test passed."
5. Register the MCP server with this agent using the "Connect it" command the script prints.
6. Prove it works: call `reproduce_finding` with the contents of `examples/read_record/src/lib.rs`
   and harness `buggy_never_panics` (expect "reproduced"), then `verify_patch` with harness
   `fixed_never_panics` (expect "verified"). Show me both results.

Do not put API keys, tokens or personal details in any file in this repository.
