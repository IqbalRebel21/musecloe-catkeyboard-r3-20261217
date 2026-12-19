#!/usr/bin/env python3
"""Copy the prepared entry image into the grader output directory.

This program intentionally uses only the Python standard library.  The
source image is expected at ``assets/entry.png`` relative to the directory
containing this script (the repository root for this entry), and the
destination is ``/output/entry.png``.

Before and after copying, the program verifies that the image:

* exists and is a regular file;
* is not empty;
* is strictly smaller than 1 MiB; and
* starts with the eight-byte PNG file signature.

The output directory is created when necessary.  After the copy succeeds,
the destination permissions are set explicitly to ``0644`` so the result
does not depend on the process umask or on permissions inherited from the
source file.  A short summary is printed on success, while failures are
reported on stderr with a non-zero exit status.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
from pathlib import Path


# The first eight bytes of every valid PNG file, as defined by the PNG
# specification.  Checking this signature catches accidental copies of an
# HTML error page, a text placeholder, or a file in some other format.
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# The entry must be smaller than one mebibyte.  This is a strict upper
# bound: a file whose size is exactly 1 MiB is rejected.
MAX_SIZE_BYTES = 1024 * 1024

# Paths are kept as constants so the behaviour of the program is obvious
# and there is exactly one place to change if the layout ever moves.
SOURCE_RELATIVE_PATH = Path("assets") / "entry.png"
OUTPUT_DIRECTORY = Path("/output")
OUTPUT_PATH = OUTPUT_DIRECTORY / "entry.png"

# Readable by everyone, writable only by the owner.
OUTPUT_MODE = 0o644


class EntryError(RuntimeError):
    """Raised when the entry image cannot be prepared safely."""


def script_directory() -> Path:
    """Return the directory containing this script.

    ``Path(__file__).resolve()`` is used instead of the current working
    directory because a grader may launch the program from anywhere.  The
    source asset must always be found relative to the repository/script
    directory, never relative to wherever the caller happens to be.
    """

    return Path(__file__).resolve().parent


def source_path() -> Path:
    """Return the absolute path of the bundled entry image."""

    return script_directory() / SOURCE_RELATIVE_PATH


def verify_png(path: Path, label: str) -> int:
    """Verify that ``path`` is a plausible PNG file and return its size.

    ``label`` is a human-readable description (for example ``"source"`` or
    ``"output"``) used in error messages so a failure immediately shows
    which side of the copy was at fault.

    The checks are deliberately ordered from cheapest and most basic to
    most specific: existence, regular-file status, size limits, and only
    then reading the signature bytes from disk.
    """

    try:
        info = path.stat()
    except FileNotFoundError as exc:
        raise EntryError(f"{label} image does not exist: {path}") from exc
    except OSError as exc:
        raise EntryError(f"cannot inspect {label} image {path}: {exc}") from exc

    if not stat.S_ISREG(info.st_mode):
        raise EntryError(f"{label} image is not a regular file: {path}")

    size = info.st_size
    if size <= 0:
        raise EntryError(f"{label} image is empty: {path}")
    if size >= MAX_SIZE_BYTES:
        raise EntryError(
            f"{label} image is {size} bytes, which is not smaller than "
            f"the {MAX_SIZE_BYTES}-byte (1 MiB) limit: {path}"
        )
    if size < len(PNG_SIGNATURE):
        raise EntryError(
            f"{label} image is only {size} bytes, too small to contain "
            f"a PNG signature: {path}"
        )

    try:
        with path.open("rb") as handle:
            signature = handle.read(len(PNG_SIGNATURE))
    except OSError as exc:
        raise EntryError(f"cannot read {label} image {path}: {exc}") from exc

    if signature != PNG_SIGNATURE:
        raise EntryError(
            f"{label} image does not start with the PNG signature: {path}"
        )

    return size


def ensure_output_directory(directory: Path) -> None:
    """Create ``directory`` (and parents) if it does not already exist."""

    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise EntryError(
            f"cannot create output directory {directory}: {exc}"
        ) from exc

    if not directory.is_dir():
        raise EntryError(f"output path is not a directory: {directory}")


def copy_entry(source: Path, destination: Path) -> int:
    """Copy ``source`` to ``destination`` and return the copied size.

    The source is verified before anything is written, so a missing or
    invalid asset never leaves a misleading output file behind.  The copy
    itself uses :func:`shutil.copyfile`, which copies only the file data:
    metadata such as timestamps and permissions is deliberately not carried
    over, because the destination mode is set explicitly to ``0644``
    afterwards regardless of how the source was stored.

    After copying, the destination is verified again (signature and size),
    its size is compared with the source size, and its permission bits are
    checked, so success is only reported for a complete, readable result.
    """

    source_size = verify_png(source, "source")

    ensure_output_directory(destination.parent)

    # Refuse to copy a file onto itself; that would truncate the source
    # before it could be read.  This cannot happen with the configured
    # paths, but the guard keeps the helper safe if paths ever change.
    try:
        same_file = destination.exists() and os.path.samefile(
            source, destination
        )
    except OSError:
        same_file = False
    if same_file:
        raise EntryError(
            f"source and destination are the same file: {source}"
        )

    try:
        shutil.copyfile(source, destination)
    except OSError as exc:
        raise EntryError(
            f"cannot copy {source} to {destination}: {exc}"
        ) from exc

    try:
        os.chmod(destination, OUTPUT_MODE)
    except OSError as exc:
        raise EntryError(
            f"cannot set permissions {OUTPUT_MODE:04o} on "
            f"{destination}: {exc}"
        ) from exc

    output_size = verify_png(destination, "output")
    if output_size != source_size:
        raise EntryError(
            f"copied size mismatch: source is {source_size} bytes but "
            f"output is {output_size} bytes"
        )

    actual_mode = stat.S_IMODE(destination.stat().st_mode)
    if actual_mode != OUTPUT_MODE:
        raise EntryError(
            f"output permissions are {actual_mode:04o}, expected "
            f"{OUTPUT_MODE:04o}: {destination}"
        )

    return output_size


def format_size(size: int) -> str:
    """Format a byte count with a friendly KiB approximation."""

    return f"{size} bytes ({size / 1024:.1f} KiB)"


def print_summary(source: Path, destination: Path, size: int) -> None:
    """Print a short, unambiguous summary of a successful run."""

    print("Entry image copied successfully.")
    print(f"  source:      {source}")
    print(f"  destination: {destination}")
    print(f"  size:        {format_size(size)} (limit: < 1 MiB)")
    print(f"  permissions: {OUTPUT_MODE:04o}")
    print("  format:      PNG signature verified")


def main(argv: list[str] | None = None) -> int:
    """Run the copy and return a process exit status.

    No command-line arguments are defined; any that are supplied are
    ignored so an unexpected invocation style cannot break the copy.
    Expected problems (missing asset, oversized image, unwritable output)
    are reported as one clear line on stderr instead of a traceback.
    """

    del argv  # Accepted for a conventional entry point, but unused.

    source = source_path()
    destination = OUTPUT_PATH

    try:
        size = copy_entry(source, destination)
    except EntryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:  # Defensive: unexpected filesystem failure.
        print(f"error: unexpected filesystem failure: {exc}", file=sys.stderr)
        return 1

    print_summary(source, destination, size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
