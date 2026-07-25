# Sealed eval holdouts

Encrypted (age format, via `pyrage`) eval suites. The decrypt key exists ONLY as
the GitHub Actions secret `ATTEST_HOLDOUT_KEY`; `evals.sh` runs the sealed band
in CI and prints "holdout sealed — skipped" everywhere else.

**Binding invariant (CLAUDE.md): coding sessions never read, decrypt, or
reconstruct these files.** The seal exists so agents cannot overfit to the
holdout; respecting it is what makes holdout scores mean anything.

## The holdout axis (locked 2026-07-25)

**A held-out FISCAL YEAR.** A random split is not a holdout when cases are
near-duplicates of each other; disjointness has to run along an axis that
matches the real deployment condition, which is meeting a period the system has
never seen.

- **Golden set:** FY2024, FY2025 — plus **FY2026 for agencies 846 (Parks) and
  056 (NYPD) only**.
- **Sealed holdout:** FY2026, every other agency (~100 remain).
- **Why the 846/056 carve-out:** their FY2026 figures were published in
  `phase0/kill_test_report.md` before this seal existed and are already in every
  coding session's context. Sealing them would be theatre. Carving them out
  explicitly keeps the rest of FY2026 honest and keeps the exception auditable
  rather than implicit.
- **Why FY2026 and not FY2027:** FY2026 closed 2026-06-30, so it is a complete
  year. An in-progress year is year-to-date only and meaningless for close and
  variance semantics.
- **Rotation:** when a fiscal year closes, the previous holdout year joins the
  golden set and the newly-closed year is sealed from a fresh snapshot. FY2027
  seals on 2027-06-30. Without rotation a holdout burns out silently as the
  suite is iterated against it.

This is enforced, not merely documented: `evals/cases/manifest.yaml` declares
`holdout_fiscal_years` plus the exception list, and the runner blocks any golden
suite that claims a reserved year for an agency outside it. Straying a golden
case into the sealed year is the one leak an honest agent commits by accident.

**What a session may infer from any of this: nothing about the cases
themselves.** The axis is public; the contents are not.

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
