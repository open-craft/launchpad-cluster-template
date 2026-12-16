#!/usr/bin/env python3
"""Pin the Open edX permissions image for nightly Tutor git refs.

Release refs keep the config expression, which strips a leading ``v`` from
``TUTOR_VERSION`` when Tutor renders it. ``main``, ``master``, and ``nightly``
are not Docker Hub tags. For those refs this script sets::

    docker.io/overhangio/openedx-permissions:<installed-tutor-version>-main

An explicit image whose tag is not the git ref is left unchanged.

Usage:
    python permissions_image.py \\
        --config-file <path-to-config.yml> \\
        --tutor-package-version <installed-tutor-version>
"""

from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import yaml

PERMISSIONS_IMAGE_KEY = "DOCKER_IMAGE_PERMISSIONS"
PERMISSIONS_REPOSITORY = "docker.io/overhangio/openedx-permissions"
NIGHTLY_REFS = frozenset({"main", "master", "nightly"})


def permissions_image(package_version: str) -> str:
    """Return the Docker Hub nightly permissions image for a Tutor version."""

    cleaned = package_version.strip()
    if cleaned.startswith("v") and len(cleaned) > 1 and cleaned[1].isdigit():
        cleaned = cleaned[1:]

    if not cleaned:
        raise ValueError("Tutor package version is empty")

    return f"{PERMISSIONS_REPOSITORY}:{cleaned}-main"


def image_tag(image: str) -> str:
    """Return the tag portion of an image reference."""

    text = image.strip().strip("'\"")
    if ":" not in text:
        return ""

    return text.rsplit(":", 1)[1].strip()


def should_pin_nightly(tutor_ref: str, current: str | None) -> bool:
    """Return whether a nightly ref still needs a concrete permissions image."""

    ref = tutor_ref.strip().strip("'\"")
    if ref not in NIGHTLY_REFS:
        return False

    if current is None or str(current).strip() == "":
        return True

    text = str(current).strip()
    if "{{" in text and "TUTOR_VERSION" in text:
        return True

    return image_tag(text) == ref


def render_permissions_pin(config_text: str, image: str) -> str:
    """Insert or replace ``DOCKER_IMAGE_PERMISSIONS`` without reformatting."""

    lines = config_text.splitlines()
    pinned = f'{PERMISSIONS_IMAGE_KEY}: "{image}"'
    for index, line in enumerate(lines):
        if line.startswith(f"{PERMISSIONS_IMAGE_KEY}:"):
            lines[index] = pinned
            return _join_lines(lines, config_text)

    for index, line in enumerate(lines):
        if line.startswith("DOCKER_REGISTRY:"):
            lines.insert(index + 1, pinned)
            return _join_lines(lines, config_text)

    lines.append(pinned)
    return _join_lines(lines, config_text)


def update_config(config_path: Path, package_version: str) -> bool:
    """Pin the permissions image when the Tutor ref is a nightly git ref.

    Returns:
        True when ``config_path`` was modified.
    """

    config_text = config_path.read_text(encoding="utf-8")
    data = yaml.safe_load(config_text) or {}
    if not isinstance(data, dict):
        raise SystemExit(f"Root of {config_path} must be a mapping")

    tutor_ref = str(data.get("TUTOR_VERSION") or "")
    current = data.get(PERMISSIONS_IMAGE_KEY)
    current_image = None if current is None else str(current)
    if not should_pin_nightly(tutor_ref, current_image):
        return False

    updated = render_permissions_pin(config_text, permissions_image(package_version))
    config_path.write_text(updated, encoding="utf-8")
    return True


def installed_tutor_version() -> str:
    """Return the installed Tutor distribution version."""

    try:
        return version("tutor")
    except PackageNotFoundError as exc:
        raise SystemExit(
            "Tutor is not installed. Pass --tutor-package-version."
        ) from exc


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(
        description=(
            "Pin DOCKER_IMAGE_PERMISSIONS to the Docker Hub nightly tag "
            "when TUTOR_VERSION is main, master, or nightly."
        )
    )
    parser.add_argument(
        "--config-file",
        required=True,
        type=Path,
        help="Path to the instance config.yml",
    )
    parser.add_argument(
        "--tutor-package-version",
        default="",
        help=(
            "Installed Tutor version, such as 23.0.0. "
            "Defaults to the version of the installed tutor package."
        ),
    )
    return parser.parse_args()


def main() -> None:
    """Update config.yml when the Tutor git ref is nightly."""

    args = parse_args()
    package_version = args.tutor_package_version or installed_tutor_version()
    changed = update_config(args.config_file, package_version)

    if changed:
        print(f"Pinned {PERMISSIONS_IMAGE_KEY} in {args.config_file}")
    else:
        print(f"Left {PERMISSIONS_IMAGE_KEY} unchanged in {args.config_file}")


def _join_lines(lines: list[str], original: str) -> str:
    body = "\n".join(lines)
    if original.endswith("\n") or original == "":
        return body + "\n"
    return body


if __name__ == "__main__":
    main()
