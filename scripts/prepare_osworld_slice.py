"""Build the pinned, minimal OSWorld Writer task manifest without downloading assets."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

REPOSITORY = "https://github.com/xlang-ai/OSWorld"
COMMIT = "98c0c7082d428ab7c713446b7e740b9c502374d9"
CATALOG_PATH = "evaluation_examples/test_all.json"
COUNT = 20
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "benchmarks" / "slices" / "osworld-writer-20.json"


def fetch(commit: str, path: str) -> bytes:
    url = f"https://raw.githubusercontent.com/xlang-ai/OSWorld/{commit}/{path}"
    request = urllib.request.Request(url, headers={"User-Agent": "StepGuard-benchmark-prepare/1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def task_assets(task: dict[str, Any]) -> list[dict[str, str]]:
    assets: list[dict[str, str]] = []
    for operation in task.get("config", []):
        if operation.get("type") != "download":
            continue
        for item in operation.get("parameters", {}).get("files", []):
            assets.append({"url": item["url"], "destination": item["path"]})
    return assets


def build_manifest(commit: str) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("upstream commit must be a full 40-character Git SHA")
    catalog_raw = fetch(commit, CATALOG_PATH)
    catalog = json.loads(catalog_raw)
    eligible = sorted(set(catalog["libreoffice_writer"]))
    selected = eligible[:COUNT]
    if len(selected) != COUNT:
        raise ValueError(f"upstream Writer catalog contains only {len(selected)} tasks")

    tasks: list[dict[str, Any]] = []
    for task_id in selected:
        definition_path = f"evaluation_examples/examples/libreoffice_writer/{task_id}.json"
        raw = fetch(commit, definition_path)
        definition = json.loads(raw)
        if definition.get("id") != task_id:
            raise ValueError(f"task file ID mismatch for {task_id}")
        assets = task_assets(definition)
        tasks.append(
            {
                "task_id": task_id,
                "task_definition_path": definition_path,
                "task_definition_sha256": hashlib.sha256(raw).hexdigest(),
                "task_instruction": definition["instruction"],
                "application": "LibreOffice Writer",
                "environment_requirements": {
                    "snapshot": definition.get("snapshot"),
                    "related_apps": definition.get("related_apps", []),
                    "external_assets": assets,
                },
            }
        )
    return {
        "slice_name": "osworld-writer-20",
        "upstream_repository": REPOSITORY,
        "upstream_commit": commit,
        "task_catalog_path": CATALOG_PATH,
        "task_catalog_sha256": hashlib.sha256(catalog_raw).hexdigest(),
        "selection_method": (
            "Sort unique IDs from libreoffice_writer lexicographically and select the first 20."
        ),
        "task_count": COUNT,
        "asset_provenance": {
            "task_definitions": (
                "Fetched from the OSWorld repository at the pinned commit; "
                "see per-file SHA-256."
            ),
            "external_assets": (
                "URLs and destinations are recorded only; this script downloads no task assets."
            ),
            "license_note": (
                "Repository code and task definitions are covered by OSWorld's Apache-2.0 license. "
                "Review each referenced asset's terms separately before use or redistribution; "
                "this manifest does not certify third-party asset rights."
            ),
            "vm_images": (
                "Not downloaded or redistributed by this manifest generator. Obtain through "
                "official OSWorld setup and verify their applicable terms."
            ),
        },
        "tasks": tasks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", default=COMMIT, help="Pinned upstream OSWorld Git SHA")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    manifest = build_manifest(args.commit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {len(manifest['tasks'])} task definitions to {args.output}")
    print(f"Upstream commit: {args.commit}; task assets were not downloaded.")


if __name__ == "__main__":
    main()
