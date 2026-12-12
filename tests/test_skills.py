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
        directories = {p.name for p in (SKILLS / "vendor").iterdir() if p.is_dir()}
        self.assertEqual(set(manifest["skills"]), directories)
        licenses = set()
        for name, metadata in manifest["skills"].items():
            with self.subTest(skill=name):
                self.assertTrue(metadata["licenses"])
                licenses.update(metadata["licenses"])
                prefix = f"vendor/{name}/"
                self.assertCountEqual(metadata["materials"], [p for p in files if p.startswith(prefix)])
                self.assertIn(prefix + "SKILL.md", metadata["materials"])
        self.assertEqual(licenses, {p for p in files if p.startswith("licenses/")})

    def test_engineering_suite_notice_matches_its_source(self):
        manifest = json.loads((SKILLS / "snapshot.json").read_text(encoding="utf-8"))
        skill = manifest["skills"]["code-review-and-quality"]
        intermediary = skill["intermediary"]
        notice = "licenses/engineering-suite-MIT.txt"
        self.assertEqual(intermediary["licenses"], [notice])
        self.assertIn(notice, skill["licenses"])
        self.assertEqual(sha256((SKILLS / notice).read_bytes()).hexdigest(),
                         intermediary["notice_source"]["sha256"])
