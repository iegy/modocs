#!/usr/bin/env python3
"""Check where a 64-bit Android Collabora build looks for its Linux tools."""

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


def check(engine, config_only, repair_known_paths=False):
    host = read_config(engine / "config_host.mk")
    build = read_config(engine / "config_build.mk")
    if host["CPUNAME"] not in ("AARCH64", "X86_64") or (host["OS"], host["CROSS_COMPILING"], build["OS"],
            build["CROSS_COMPILING"]) != ("ANDROID", "TRUE", "LINUX", ""):
        raise ValueError("Expected 64-bit Android target and native Linux build configurations")

    problems = []
    replacements = {}
    names = ("WORKDIR", "INSTDIR", "INSTROOT") if repair_known_paths else ("WORKDIR", "INSTDIR")
    for name in names:
        target = Path(host[name])
        lookup = Path(host[f"{name}_FOR_BUILD"])
        native = Path(build[name])
        print(f"{name}: target={target}, lookup={lookup}, native={native}")
        if not all(path.is_absolute() for path in (target, lookup, native)):
            raise ValueError(f"{name} entries must be absolute paths")
        if repair_known_paths:
            # Limit the experiment to the pinned engine's in-tree Linux/Android layout.
            leaf = "workdir" if name == "WORKDIR" else "instdir"
            if (target != engine.resolve() / leaf or native != engine.resolve() / (leaf + "_for_build")
                    or lookup not in (native, target)):
                raise ValueError(f"Unexpected {name} layout; refusing to edit config_host.mk")
            if lookup != native:
                replacements[f"export {name}_FOR_BUILD={lookup}"] = f"export {name}_FOR_BUILD={native}"
        elif lookup.resolve() != native.resolve() or native.resolve() == target.resolve():
            problems.append(f"{name}: target configuration must point to a separate native directory")

    if replacements:
        config = engine / "config_host.mk"
        lines = config.read_text(encoding="utf-8").splitlines(keepends=True)
        for old, new in replacements.items():
            if lines.count(old + "\n") != 1:
                raise ValueError(f"Expected one literal generated setting: {old}")
            lines[lines.index(old + "\n")] = new + "\n"
        config.write_text("".join(lines), encoding="utf-8")
        print("Corrected generated Android build-host lookup settings:", *replacements.values(), sep="\n")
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
    parser.add_argument(
        "--repair-known-paths", action="store_true",
        help="Correct only the known in-tree lookup mismatch in a disposable config_host.mk",
    )
    args = parser.parse_args()
    try:
        return check(args.engine, args.config_only, args.repair_known_paths)
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
