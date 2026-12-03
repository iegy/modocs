#!/usr/bin/env python3
"""Check where an ARM64 Android Collabora build looks for its Linux tools."""

import argparse
import os
from pathlib import Path
import sys


TOOLS = ("concat-deps", "svidl", "unoidl-write")


def read_config(path):
    settings = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.removeprefix("export ").partition("=")
        if separator:
            settings[key.strip()] = value.strip()
    return settings


def check(engine, config_only):
    host = read_config(engine / "config_host.mk")
    build = read_config(engine / "config_build.mk")
    if (host["OS"], host["CPUNAME"], host["CROSS_COMPILING"], build["OS"],
            build["CROSS_COMPILING"]) != ("ANDROID", "AARCH64", "TRUE", "LINUX", ""):
        raise ValueError("Expected Android ARM64 target and native Linux build configurations")

    problems = []
    for name in ("WORKDIR", "INSTDIR"):
        target = Path(host[name])
        lookup = Path(host[f"{name}_FOR_BUILD"])
        native = Path(build[name])
        print(f"{name}: target={target}, lookup={lookup}, native={native}")
        if not all(path.is_absolute() for path in (target, lookup, native)):
            raise ValueError(f"{name} entries must be absolute paths")
        if lookup.resolve() != native.resolve() or native.resolve() == target.resolve():
            problems.append(f"{name}: target configuration must point to a separate native directory")

    tool_dir = Path(build["WORKDIR"]) / "LinkTarget" / "Executable"
    if not config_only:
        for tool in TOOLS:
            path = tool_dir / tool
            if path.is_file() and os.access(path, os.X_OK):
                print(f"Executable: {path}")
            else:
                problems.append(f"Missing or non-executable native tool: {path}")

    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path, help="Configured Collabora engine directory")
    parser.add_argument(
        "--config-only", action="store_true",
        help="Check directory bindings before running make cross-toolset",
    )
    args = parser.parse_args()
    try:
        return check(args.engine, args.config_only)
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
