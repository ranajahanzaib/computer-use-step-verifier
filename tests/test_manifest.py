from __future__ import annotations

import json
import unittest
from pathlib import Path


class BenchmarkManifestTests(unittest.TestCase):
    def test_osworld_writer_manifest_is_pinned_and_deterministic(self) -> None:
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / "benchmarks/slices/osworld-writer-20.json").read_text())
        ids = [task["task_id"] for task in manifest["tasks"]]
        self.assertEqual(manifest["slice_name"], "osworld-writer-20")
        self.assertEqual(manifest["task_count"], 20)
        self.assertEqual(len(ids), 20)
        self.assertEqual(ids, sorted(set(ids)))
        self.assertRegex(manifest["upstream_commit"], r"^[0-9a-f]{40}$")
        self.assertRegex(manifest["task_catalog_sha256"], r"^[0-9a-f]{64}$")
        for task in manifest["tasks"]:
            self.assertEqual(task["application"], "LibreOffice Writer")
            self.assertRegex(task["task_definition_sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(len(task["task_instruction"]), 0)


if __name__ == "__main__":
    unittest.main()
