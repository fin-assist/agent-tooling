"""Verify the reviewed snapshot without executing or importing vendor files."""

from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import unittest


SKILLS = Path(__file__).resolve().parents[1] / "skills"


class TestSnapshot(unittest.TestCase):
    def setUp(self):
        manifest = SKILLS / "snapshot.json"
        self.assertTrue(not SKILLS.is_symlink() and SKILLS.is_dir())
        self.assertTrue(not manifest.is_symlink() and manifest.is_file())
        self.manifest = json.loads(manifest.read_text(encoding="utf-8"))
        self.files = {}
        for folder in ("vendor", "licenses"):
            root = SKILLS / folder
            self.assertTrue(not root.is_symlink() and root.is_dir())
            for path in root.rglob("*"):
                self.assertFalse(path.is_symlink(), path)
                if not path.is_dir():
                    self.assertTrue(path.is_file(), path)
                    self.files[path.relative_to(SKILLS).as_posix()] = path.read_bytes()

    def test_exact_files_and_digests(self):
        digests = {name: sha256(data).hexdigest() for name, data in self.files.items()}
        self.assertTrue(digests)
        self.assertEqual(digests, self.manifest["files_sha256"])

    def test_licenses_and_references_are_present(self):
        skills = self.manifest["skills"]
        directories = {p.name for p in (SKILLS / "vendor").iterdir() if p.is_dir()}
        self.assertTrue(skills)
        self.assertEqual(set(skills), directories)
        licenses = set()
        materials = set()
        for name, metadata in skills.items():
            with self.subTest(skill=name):
                self.assertRegex(metadata["url"], r"\Ahttps://github[.]com/[\w.-]+/[\w.-]+\Z")
                self.assertRegex(metadata["comparison_revision"], r"\A[0-9a-f]{40}\Z")
                self.assertEqual(metadata["path"], f"skills/{name}")
                self.assertRegex(metadata["license"], r"\S")
                self.assertTrue(metadata["licenses"])
                licenses.update(metadata["licenses"])
                prefix = f"vendor/{name}/"
                self.assertCountEqual(metadata["materials"], [p for p in self.files if p.startswith(prefix)])
                materials.update(metadata["materials"])
                guide = self.files[prefix + "SKILL.md"].decode("utf-8")
                for reference in re.findall(r'(?<![\w/.-])(references/[\w./-]+)', guide):
                    self.assertIn(prefix + reference, metadata["materials"])
        self.assertEqual(materials, {p for p in self.files if p.startswith("vendor/")})
        self.assertEqual(licenses, {p for p in self.files if p.startswith("licenses/")})

    def test_engineering_suite_notice_matches_its_source(self):
        skill = self.manifest["skills"]["code-review-and-quality"]
        intermediary = skill["intermediary"]
        notice = "licenses/engineering-suite-MIT.txt"
        self.assertEqual(intermediary["licenses"], [notice])
        self.assertIn(notice, skill["licenses"])
        data = self.files[notice]
        source = intermediary["notice_source"]
        self.assertEqual(sha256(data).hexdigest(), source["sha256"])
        # Git hashes the object type and byte length with the original content.
        blob = f"blob {len(data)}\0".encode("ascii") + data
        self.assertEqual(sha1(blob, usedforsecurity=False).hexdigest(), source["git_blob_sha"])
