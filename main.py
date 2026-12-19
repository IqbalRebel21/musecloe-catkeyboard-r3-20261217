#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

One-frame picture entry: a chubby orange tabby caught sitting on a
computer keyboard, one paw still planted on the keys and the other
raised in an innocent "not me" denial, while the glowing monitor
behind it shows the gibberish it just typed. The striped tail curling
onto the big red key is the extra gag that betrays the denial.

The artwork ships as assets/entry.png (1024x1024, under the 1 MiB
gate). This program uses only the Python standard library: it copies
that PNG to /output/entry.png and makes it world-readable (0644),
creating the output directory first when needed.
"""

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "assets", "entry.png")
DESTINATION = "/output/entry.png"


def main() -> int:
    if not os.path.isfile(SOURCE):
        print(f"missing artwork: {SOURCE}", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(DESTINATION), exist_ok=True)
    shutil.copyfile(SOURCE, DESTINATION)
    os.chmod(DESTINATION, 0o644)
    size = os.path.getsize(DESTINATION)
    print(f"wrote {DESTINATION} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
