#!/usr/bin/env bash
# One-time setup check for Proven Fix. Safe to rerun. Changes nothing without telling you.
set -uo pipefail
ok() { printf '  ok   %s\n' "$1"; }
todo() { printf '  TODO %s\n' "$1"; missing=1; }
missing=0
here="$(cd "$(dirname "$0")/.." && pwd)"

# Kani installs into ~/.cargo/bin. Append (not prepend) so an existing cargo/rustc stays the default.
case ":$PATH:" in *":$HOME/.cargo/bin:"*) ;; *) export PATH="$PATH:$HOME/.cargo/bin";; esac

echo "Proven Fix setup check"
command -v cargo >/dev/null && ok "cargo: $(cargo --version)" || todo "Install Rust: https://rustup.rs"
command -v rustup >/dev/null && ok "rustup: $(rustup --version 2>/dev/null | head -1)" \
  || todo "Install rustup (Kani needs it): https://rustup.rs  (macOS Homebrew: brew install rustup)"
if command -v cargo-kani >/dev/null; then
  ok "cargo-kani: $(cargo kani --version 2>/dev/null | head -1)"
else
  todo "Install Kani: cargo install --locked kani-verifier && cargo kani setup"
fi
command -v uv >/dev/null && ok "uv: $(uv --version)" || todo "Install uv: https://docs.astral.sh/uv/"
command -v gh >/dev/null && ok "gh: $(gh --version | head -1)" || todo "Optional, for opening PRs: https://cli.github.com"

if ! grep -qs 'cargo/bin' "$HOME/.zprofile" "$HOME/.bash_profile" "$HOME/.profile" "$HOME/.zshrc" "$HOME/.bashrc"; then
  echo
  echo "  Add Kani to your PATH permanently (append to your shell profile):"
  echo '    export PATH="$PATH:$HOME/.cargo/bin"'
fi

git -C "$here" config core.hooksPath .githooks && ok "secret-scan pre-commit hook enabled"

if [ "$missing" -eq 0 ]; then
  echo
  echo "Running the self-test (a real Kani red/green run, about 20 seconds)..."
  (cd "$here/server" && uv sync -q --extra dev && uv run pytest -q) && echo "Self-test passed."
  echo
  echo "Connect it:"
  echo "  Codex:       codex mcp add proven-fix --env PATH=\"\$PATH\" -- uv run --directory \"$here/server\" proven-fix"
  echo "  Claude Code: claude mcp add proven-fix -- uv run --directory \"$here/server\" proven-fix"
  echo "  ChatGPT:     Use OpenAI's Secure MCP Tunnel with the stdio command above plus --demo-only (see README)."
fi
