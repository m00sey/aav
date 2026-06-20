#!/usr/bin/env python3
"""SAIDify the local JSON Schemas in place (Phase 0 build step).

Thin wrapper around :func:`aav.schemas.saidify_file` so it can run from `make`
without the click entrypoint. Idempotent.
"""

from aav.schemas import saidify_all


def main() -> None:
    for name, said in saidify_all().items():
        print(f"{name}: {said}")


if __name__ == "__main__":
    main()
