# Security

Please report vulnerabilities privately through **Security → Report a vulnerability** on this
repository, not in a public issue.

## What to expect from the tool

- **It is for code you trust.** Kani compiles what it is given, and `check_crate` can run a crate's
  build scripts and procedural macros.
- **The inline source filter is best effort.** It refuses common ways to read files or the
  environment at compile time. It is not a sandbox, so a bypass is worth reporting but does not
  break a promised boundary.
- **Do not put the server on a public URL.** It has no authentication.

A wrong verdict is the most serious bug this project can have. If you find buggy code reported as
`verified`, please open an issue with the source and harness.
