"""Check the inventory against the approved consumer snapshots, offline."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

import yaml


SKILLS = Path(__file__).resolve().parents[1] / "skills"
VALIDATOR = "github-actions-validator"
STATIC = "plainfin-read-only"


class UniqueKeys(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("Duplicate key in skill inventory")
        return result


class TestSkillMap(unittest.TestCase):
    def test_inventory(self):
        path = SKILLS / "repositories.yml"
        self.assertFalse(path.is_symlink())
        doc = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeys)
        self.assertEqual(set(doc), {"groups", "repositories"})
        groups = doc["groups"]
        self.assertIsInstance(groups, dict)
        for group, members in groups.items():
            self.assertRegex(group, r"^[a-z][a-z0-9-]*\Z")
            self.assertIsInstance(members, list)
            self.assertTrue(members)

        selections = {}
        used = set()
        for repo, entry in doc["repositories"].items():
            with self.subTest(repository=repo):
                self.assertRegex(repo, r"^[1-9][0-9]*\Z")
                self.assertLessEqual(set(entry), {"groups", "include", "variants"})
                self.assertIsInstance(entry["groups"], list)
                self.assertIsInstance(entry["include"], list)
                used.update(entry["groups"])
                names = [name for group in entry["groups"] for name in groups[group]]
                names.extend(entry["include"])
                self.assertTrue(names)
                self.assertEqual(len(names), len(set(names)))
                for name in names:
                    self.assertRegex(name, r"^[a-z][a-z0-9-]*\Z")
                overrides = entry.get("variants", {})
                expected = {VALIDATOR: STATIC} if repo == "1475521493" else {}
                self.assertEqual(overrides, expected)
                self.assertLessEqual(set(overrides), set(names))
                selections[repo] = {name: overrides.get(name, "default") for name in names}

        # Every assignment must resolve in this same checked-in snapshot.
        skills = json.loads((SKILLS / "snapshot.json").read_text(encoding="utf-8"))["skills"]
        self.assertEqual(set(skills), set().union(*selections.values()))
        expected_variants = {(name, variant) for selected in selections.values()
                             for name, variant in selected.items() if variant != "default"}
        self.assertEqual(expected_variants, {(name, variant) for name, item in skills.items()
                                             for variant in item.get("variants", {})})
        self.assertEqual(used, set(groups))
        self.assertEqual(len(selections), 23)
        self.assertEqual(sum(map(len, selections.values())), 386)
        self.assertEqual(len(set().union(*selections.values())), 40)
        # Derived independently from the per-repository snapshots, including variants.
        digest = sha256(json.dumps(selections, sort_keys=True).encode()).hexdigest()
        self.assertEqual(digest, "2eab96f5c871c8e72d85b9a08a3238e72c2171b8244c4a27cbd2b1866ff9b24d")

    def test_static_review_override(self):
        folder = SKILLS / "variants"
        path = folder / f"{STATIC}.md"
        self.assertFalse(folder.is_symlink() or path.is_symlink())
        self.assertEqual(
            sha256(path.read_bytes()).hexdigest(),
            "7d21164b239eb2ff3f7aea84508309713f7f43d6aaebffd37ece94a0ec112437",
        )

    def test_duplicate_keys_are_rejected(self):
        with self.assertRaises(ValueError):
            yaml.load("nested: {groups: [], groups: []}", Loader=UniqueKeys)
