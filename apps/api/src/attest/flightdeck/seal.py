"""Seal an eval suite into holdouts/ (age-encrypted via pyrage).

Maintainer tool: `uv run python -m attest.flightdeck.seal cases.yaml out.age`.
Encrypts to the recipients listed in holdouts/recipients.txt — the private key
never exists in this repo (CI secret only). After sealing, the plaintext MUST
NOT be committed; sealing and then committing the plaintext defeats the point.
"""

import argparse
import sys
from pathlib import Path

from pyrage import encrypt as age_encrypt
from pyrage import x25519


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plaintext", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--recipients", type=Path, default=Path("../../holdouts/recipients.txt"))
    args = ap.parse_args(argv)

    recipients = [
        x25519.Recipient.from_str(line.strip())
        for line in args.recipients.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]
    if not recipients:
        print("no recipients found", file=sys.stderr)
        return 1
    args.out.write_bytes(age_encrypt(args.plaintext.read_bytes(), recipients))
    print(f"sealed {args.plaintext} -> {args.out} ({len(recipients)} recipient(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
