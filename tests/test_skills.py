"""Verify the reviewed snapshot without executing or importing vendor files."""

from hashlib import sha256
import json
from pathlib import Path
import unittest


SKILLS = Path(__file__).resolve().parents[1] / "skills"


class TestSnapshot(unittest.TestCase):
    def test_exact_files_and_digests(self):
        manifest = json.loads((SKILLS / "snapshot.json").read_text(encoding="utf-8"))
        files = {}
        for folder in ("vendor", "licenses"):
            root = SKILLS / folder
            self.assertTrue(root.is_dir() and not root.is_symlink())
            for path in root.rglob("*"):
                self.assertFalse(path.is_symlink(), path)
                if path.is_file():
                    files[path.relative_to(SKILLS).as_posix()] = sha256(path.read_bytes()).hexdigest()
        self.assertTrue(files)
        self.assertEqual(files, manifest["files_sha256"])

    def test_licenses_and_references_are_present(self):
        manifest = json.loads((SKILLS / "snapshot.json").read_text(encoding="utf-8"))
        files = manifest["files_sha256"]
        self.assertTrue(manifest["skills"])
        for name, metadata in manifest["skills"].items():
            with self.subTest(skill=name):
                self.assertTrue(metadata["licenses"])
                for path in metadata["licenses"]:
                    self.assertIn(path, files)
                for path in metadata["materials"]:
                    self.assertIn(path, files)
                self.assertIn(f"vendor/{name}/SKILL.md", metadata["materials"])
