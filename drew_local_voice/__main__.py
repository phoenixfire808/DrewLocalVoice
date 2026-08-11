from __future__ import annotations

import sys
from typing import Optional, Sequence


_DOCTOR_ENTRYPOINT_TOKENS = {"doctor", "selftest", "--doctor", "--selftest"}


def _doctor_requested(argv: Sequence[str]) -> bool:
    if not argv:
        return False
    tokens = [str(arg).strip().casefold() for arg in argv]
    if tokens[0] in _DOCTOR_ENTRYPOINT_TOKENS:
        return True
    return any(token in {"--doctor", "--selftest"} for token in tokens[1:])


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if _doctor_requested(args):
        from .doctor import doctor_cli_main

        return int(doctor_cli_main(args))

    from local_voice import main as app_main

    return int(app_main(args))


if __name__ == "__main__":
    raise SystemExit(main())
