#!/usr/bin/env python3
"""Keep the Open edX permissions image in step with the instance Tutor ref.

``main``, ``master``, and ``nightly`` are not Docker Hub tags. For those refs
this script sets::

    docker.io/overhangio/openedx-permissions:<installed-tutor-version>-main

Release refs start from a config expression that strips a leading ``v`` from
``TUTOR_VERSION``. ``tutor config save`` may replace it with the rendered value,
so this script updates that value when ``TUTOR_VERSION`` changes.

Version tags on the standard repository are treated as generated. To override
the image, use another repository, a non-version tag, or a digest.

Usage:
    python permissions_image.py \\
        --config-file <path-to-config.yml> \\
        --tutor-package-version <installed-tutor-version>
"""

from __future__ import annotations

import argparse
import re
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import yaml

PERMISSIONS_IMAGE_KEY = "DOCKER_IMAGE_PERMISSIONS"
STOCK_IMAGE_NAME = "overhangio/openedx-permissions"
PERMISSIONS_REPOSITORY = f"docker.io/{STOCK_IMAGE_NAME}"
NIGHTLY_REFS = frozenset({"main", "master", "nightly"})
RELEASE_REF = re.compile(r"v?\d+\.\d+\.\d+")
GENERATED_PIN = re.compile(
    rf"{re.escape(PERMISSIONS_REPOSITORY)}:v?\d+\.\d+\.\d+(-main)?"
)


def permissions_image(package_version: str) -> str:
    """Return the Docker Hub nightly permissions image for a Tutor version."""

    cleaned = strip_version_prefix(package_version)
    if not cleaned:
        raise ValueError("Tutor package version is empty")

    return f"{PERMISSIONS_REPOSITORY}:{cleaned}-main"


def strip_version_prefix(value: str) -> str:
    """Drop the leading ``v`` of a version such as ``v22.0.1``."""

    cleaned = value.strip()
    if cleaned.startswith("v") and cleaned[1:2].isdigit():
        return cleaned[1:]

    return cleaned


def image_tag(image: str) -> str:
    """Return the tag portion of an image reference."""

    text = image.strip().strip("'\"")
    if ":" not in text:
        return ""

    return text.rsplit(":", 1)[1].strip()


def is_generated_pin(image: str) -> bool:
    """Return whether an image looks like a pin written by Tutor or this script.

    ``tutor config save`` replaces the config expression with its rendered
    value, so a version tag on the standard repository is treated as generated
    and follows ``TUTOR_VERSION``. Other repositories, other tags, and digests
    are manual overrides.
    """

    return GENERATED_PIN.fullmatch(image.strip()) is not None


def resolve_image(
    tutor_ref: str, current: str | None, package_version: str
) -> str | None:
    """Return the image to write, or None when the current value should stay."""

    ref = tutor_ref.strip().strip("'\"")
    text = (current or "").strip()

    if ref in NIGHTLY_REFS:
        # Match on the image name alone, because Tutor may have joined it to a
        # registry hostname without a slash.
        unresolved = STOCK_IMAGE_NAME in text and (
            ("{{" in text and "TUTOR_VERSION" in text) or image_tag(text) == ref
        )
        if not text or unresolved or is_generated_pin(text):
            return permissions_image(package_version)
        return None

    if RELEASE_REF.fullmatch(ref) and is_generated_pin(text):
        return f"{PERMISSIONS_REPOSITORY}:{strip_version_prefix(ref)}"

    return None


def render_permissions_pin(config_text: str, image: str) -> str:
    """Insert or replace ``DOCKER_IMAGE_PERMISSIONS`` without reformatting."""

    lines = config_text.splitlines()
    pinned = f'{PERMISSIONS_IMAGE_KEY}: "{image}"'
    for index, line in enumerate(lines):
        if line.startswith(f"{PERMISSIONS_IMAGE_KEY}:"):
            # YAML dumpers fold long values onto indented continuation lines.
            end = index + 1
            while end < len(lines) and lines[end].startswith((" ", "\t")):
                end += 1
            lines[index:end] = [pinned]
            return _join_lines(lines, config_text)

    for index, line in enumerate(lines):
        if line.startswith("DOCKER_REGISTRY:"):
            lines.insert(index + 1, pinned)
            return _join_lines(lines, config_text)

    lines.append(pinned)
    return _join_lines(lines, config_text)


def update_config(config_path: Path, package_version: str) -> bool:
    """Update the permissions image when it no longer matches the Tutor ref.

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
    image = resolve_image(tutor_ref, current_image, package_version)
    if image is None or image == current_image:
        return False

    updated = render_permissions_pin(config_text, image)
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
            "Keep DOCKER_IMAGE_PERMISSIONS on the Docker Hub tag that "
            "matches TUTOR_VERSION."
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
    """Update config.yml when the permissions image is out of date."""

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
