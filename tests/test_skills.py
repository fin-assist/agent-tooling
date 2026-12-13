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
        go = self.manifest["go"]
        self.assertCountEqual(go["licenses"], ["licenses/go-Apache-2.0.txt", "licenses/go-THIRD_PARTY_NOTICES.md"])
        self.assertEqual(
            {path: self.manifest["files_sha256"][path] for path in go["licenses"]},
            {
                "licenses/go-Apache-2.0.txt": "cfcbcc1445506ef418c51e5c5a412deee7c088ce3d878a380c8a289393392b5e",
                "licenses/go-THIRD_PARTY_NOTICES.md": "b623569fa1faab204b26f003fa3895945fd6da06018d12ae420dae5248106cda",
            },
        )
        # Pin the original guides and references independently of the manifest.
        files = {p: h for p, h in self.manifest["files_sha256"].items()
                 if p.startswith(("vendor/go-", "vendor/review-go-")) and p.endswith(".md")}
        digest = sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        self.assertEqual(digest, "8689b0542320d4826cba5b6e8cdab0d9b88c527c7c35a6bac23b47047a158f57")
        self.assertEqual(sum(s.get("source") == "go" for s in self.manifest["skills"].values()), 6)
        for name, skill in self.manifest["skills"].items():
            if name.startswith(("go-", "review-go-")):
                self.assertEqual(skill["source"], "go")
                self.assertFalse(skill.keys() & go.keys())
                skill.update(go)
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
        self.assert_notice_blob(data, source)

    def assert_notice_blob(self, data, source):
        # Git hashes the object type and byte length with the original content.
        blob = f"blob {len(data)}\0".encode("ascii") + data
        self.assertEqual(sha1(blob, usedforsecurity=False).hexdigest(), source["git_blob_sha"])

    def test_review_skill_carries_both_mit_notices(self):
        name = "code-review-and-quality"
        skill = self.manifest["skills"][name]
        self.assertEqual(skill["license"], "MIT")
        self.assertEqual(skill["intermediary"]["license"], "MIT")
        notices = {
            "licenses/addyosmani-MIT.txt": "LICENSE",
            "licenses/engineering-suite-MIT.txt": "ENGINEERING-SUITE-LICENSE.txt",
        }
        self.assertCountEqual(skill["licenses"], notices.keys())
        for notice, filename in notices.items():
            with self.subTest(notice=notice):
                path = f"vendor/{name}/{filename}"
                self.assertIn(path, skill["materials"])
                self.assertEqual(self.files[path], self.files[notice])

    def test_addy_notice_matches_comparison_revision(self):
        skill = self.manifest["skills"]["code-review-and-quality"]
        source = skill["notice_source"]
        self.assertEqual(source["url"], f'{skill["url"]}/blob/{skill["comparison_revision"]}/LICENSE')
        data = self.files["licenses/addyosmani-MIT.txt"]
        self.assert_notice_blob(data, source)

    def test_engineering_profiles_keep_both_original_notices(self):
        names = ("observability-and-instrumentation", "security-and-hardening")
        prefixes = tuple(f"vendor/{n}/" for n in names)
        files = {path: sha256(data).hexdigest() for path, data in self.files.items()
                 if path.startswith(prefixes) and path.endswith(".md")}
        digest = sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        self.assertEqual(digest, "689b7b511ad40a546460325e59aad13f13ab664272a46473c35fc4e929debe4e")
        for name in names:
            with self.subTest(skill=name):
                skill = self.manifest["skills"][name]
                self.assertEqual(skill["license"], "MIT")
                self.assertEqual(skill["intermediary_ref"], "#/skills/code-review-and-quality/intermediary")
                source = self.manifest
                for field in skill["intermediary_ref"][2:].split("/"):
                    source = source[field]
                self.assertEqual(source["package"], "engineering-suite@openai-curated-remote")
                self.assertEqual(source["version"], "1.1.1")
                base = self.manifest["skills"]["code-review-and-quality"]
                self.assertCountEqual(skill["licenses"], base["licenses"])
                for file in ("LICENSE", "ENGINEERING-SUITE-LICENSE.txt"):
                    self.assertEqual(self.files[f"vendor/{name}/{file}"], self.files[f"vendor/code-review-and-quality/{file}"])
                source = skill["notice_source"]
                self.assertEqual(source["url"], f'{skill["url"]}/blob/{skill["comparison_revision"]}/LICENSE')
                self.assert_notice_blob(self.files["licenses/addyosmani-MIT.txt"], source)
