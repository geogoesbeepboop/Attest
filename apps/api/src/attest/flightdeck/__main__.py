"""Entry point for `python -m attest.flightdeck` (what evals.sh invokes).

This exists so the runner module is never itself `__main__`. Running
`python -m attest.flightdeck.evalrunner` loaded that module twice — once as
`__main__`, once when a grader imported it back — producing two distinct copies
of every enum, so `status is Status.PASS` silently returned False while the
report still printed "pass". Moving the shared vocabulary into `evalschema`
fixed the instance; this closes the class, so a future grader importing
`CaseResult` or `GRADERS` from the runner cannot resurrect it.
"""

from attest.flightdeck.evalrunner import main

if __name__ == "__main__":
    raise SystemExit(main())
