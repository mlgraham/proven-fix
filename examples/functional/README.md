# Proven Fix demo

The security example is the primary demo. It models a record-reader bounds check that can be bypassed when `offset + len` overflows.

> Run the bundled `read_record` security case. Show the failing input, the `checked_add` patch and the proof bounds.

The tool calls Kani on the original function, then calls it again on the patch with the same harness. The expected witness on a 64-bit target is `offset = 18446744073709551615, len = 7`. The harness checks that any returned slice fits the fixed 8-byte buffer.

Open **Candidate patch** to inspect the diff and **Shared Kani harness** to see the assertion.
Describe the result as verified only within this function, harness and target model. The demo does
not establish that the full application is secure.

| Case | Source | Patch | Harness |
|---|---|---|---|
| Record bounds check | [Before](../../server/proven_fix/demos/read_record/before.rs) | [After](../../server/proven_fix/demos/read_record/after.rs) | [Proof](../../server/proven_fix/demos/read_record/harness.rs) |
| Heartbeat over-read | [Before](../../server/proven_fix/demos/heartbeat/before.rs) | [After](../../server/proven_fix/demos/heartbeat/after.rs) | [Proof](../../server/proven_fix/demos/heartbeat/harness.rs) |
| Frame-length underflow | [Before](../../server/proven_fix/demos/frame_length/before.rs) | [After](../../server/proven_fix/demos/frame_length/after.rs) | [Proof](../../server/proven_fix/demos/frame_length/harness.rs) |

## Bring a review comment to a proof

Take a security finding from [OpenAI Code Review](https://learn.chatgpt.com/docs/code-review) or
Codex `/review` and copy its observation and expected behavior into the Proven Fix conversation.
The integration does not automatically fetch Code Review findings. If you use a ChatGPT
plugin, refresh it after server changes so its `run_demo` schema lists `heartbeat`, `read_record` and
`frame_length`.

For a separate correctness check on trusted code, paste the comment and the relevant Rust
function into the local Codex session. Ask Codex to state the expected property and its input
bounds, then write a Kani harness and call `reproduce_finding`. After a concrete failure, have it
patch the function and call `verify_patch` with the same harness. Keep the harness with the diff
when preparing a PR for review.

## Prepare a draft pull request

Commit the patch and the harness that returned `verified` on a local topic branch. Write a PR
body with the original observation, the concrete failing input, the verification result and its
bounds. Preview the exact draft with the local helper from the affected repository:

```bash
uv run --project /path/to/proven-fix/server python -m proven_fix.pull_request \
  --repo OWNER/REPO --base main --head fix/example \
  --harness src/proofs.rs --title 'Fix the observed behavior' --body-file /path/to/pr-body.md
```

The preview names the two commits, shows their diff summary and prints an approval code for that
exact draft. Inspect the diff and body before approving. The approved operation requires both
branches to already exist on GitHub at the displayed commits. After explicit confirmation, repeat
the command with `--approve` and the displayed code to open a draft through your `gh` login. The
helper checks both remote commits before it opens the draft.
