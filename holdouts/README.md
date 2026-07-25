# Sealed eval holdouts

Encrypted (age format, via `pyrage`) eval suites. The decrypt key exists ONLY as
the GitHub Actions secret `ATTEST_HOLDOUT_KEY`; `evals.sh` runs the sealed band
in CI and prints "holdout sealed — skipped" everywhere else.

**Binding invariant (CLAUDE.md): coding sessions never read, decrypt, or
reconstruct these files.** The seal exists so agents cannot overfit to the
holdout; respecting it is what makes holdout scores mean anything.

Mechanics:
- `recipients.txt` — the age public key(s) suites are sealed to. Public, safe
  in-repo.
- Seal a new suite: author plaintext OUTSIDE the repo, then
  `uv run python -m attest.flightdeck.seal <plaintext> holdouts/<name>.age`
  (from `apps/api/`), and delete the plaintext. Never commit plaintext.
- Rotate the key: generate a new identity, update `recipients.txt`, re-seal all
  suites, update the CI secret.

Honesty note (2026-07-24): the initial sealed suite was authored in the same
session that built this mechanism — the seal therefore protects against
*future* sessions, which is its actual job. Sealed suites grow from real
failures over time (bugs become eval cases before fixes).
