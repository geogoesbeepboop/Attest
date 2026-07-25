"""L0 tests for the sealing CLI.

`seal.py` had no tests at all, which is how it shipped a broken default
recipients path twice in a row: first CWD-relative (silently resolving against
wherever the command ran from), then anchored to `__file__` with an off-by-one
that pointed at `apps/holdouts/` instead of `<repo>/holdouts/`. Both failures
surface only when a human runs the command by hand — the one code path no
automated gate exercised.

These tests never decrypt anything under `holdouts/`. They read the PUBLIC
recipients file and encrypt synthetic content to a tmp path, which is the
direction the seal is designed to allow.
"""

from pathlib import Path

from attest.flightdeck.seal import DEFAULT_RECIPIENTS, main

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_default_recipients_path_resolves_to_the_real_file() -> None:
    """REGRESSION: the default must point at <repo>/holdouts/recipients.txt from
    any working directory. An off-by-one in the parents[] index sent it to
    apps/holdouts/ and broke re-sealing for the one person allowed to do it."""
    assert DEFAULT_RECIPIENTS == REPO_ROOT / "holdouts" / "recipients.txt"
    assert DEFAULT_RECIPIENTS.is_file(), f"default recipients path missing: {DEFAULT_RECIPIENTS}"


def test_seal_roundtrips_with_the_repo_recipients(tmp_path: Path) -> None:
    """Seal a synthetic suite to the repo's real public recipients. Proves the
    CLI works end to end without touching any existing holdout."""
    plaintext = tmp_path / "suite.yaml"
    plaintext.write_text("suite: t\nband: guarantee\ncases: []\n")
    out = tmp_path / "suite.age"

    assert main([str(plaintext), str(out)]) == 0
    assert out.is_file() and out.stat().st_size > 0
    # age files start with the format's version line.
    assert out.read_bytes().startswith(b"age-encryption.org/v1")


def test_missing_recipients_file_is_loud(tmp_path: Path) -> None:
    plaintext = tmp_path / "suite.yaml"
    plaintext.write_text("suite: t\n")
    code = main(
        [str(plaintext), str(tmp_path / "o.age"), "--recipients", str(tmp_path / "nope.txt")]
    )
    assert code == 1
