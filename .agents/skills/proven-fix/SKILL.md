---
name: proven-fix
description: Turn a Rust security finding or pasted code review comment into a candidate patch backed by a bounded Kani proof. Use for the Proven Fix demo or to check trusted local Rust code against an explicit property.
---

# Proven Fix

For the bundled demo, call `run_demo` with `heartbeat`, `read_record` or `frame_length`. Pass any
user-supplied comment about that case as `review_note`. This runs the bundled source, candidate
patch and harness. The note supplies context for the user.

For a review finding about other trusted code, use the local tools:

1. Use the review comment as evidence. Identify the affected Rust function, the expected property
   and the input domain. Ask for the relevant code and observation if a link alone provides too
   little context.
2. Write a named Kani harness with symbolic inputs and assertions that express the property. Call
   `reproduce_finding` on the original code and require a concrete counterexample. Explain a
   skipped run, a build error or a missing counterexample as such.
3. Apply the candidate patch and call `verify_patch` using the unchanged harness. On a new
   counterexample, revise the patch and retry at most twice. Report `verified` only when the tool
   returns that status. Treat `inconclusive` as no result and act on its reason. State the input
   bounds and any unwinding limits.
4. Keep the checked harness with the proposed patch. For a requested PR, follow the [local draft
   PR procedure](../../../examples/functional/README.md#prepare-a-draft-pull-request) after
   capturing the successful verification result.
