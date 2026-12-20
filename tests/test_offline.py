import ast
import csv
import json
import unittest
from pathlib import Path

from riayati_integration.rules import active, normalize


class Offline(unittest.TestCase):
    def test_format(self):
        self.assertEqual(normalize("Emirates ID", "784-2000-0000000-0"), "784200000000000")

    def test_invalid(self):
        for value in ("", "123", "785200000000000", "78420000000000X"):
            with self.assertRaises(ValueError):
                normalize("Emirates ID", value)

    def test_alternative(self):
        self.assertEqual(normalize("Passport", " ab123 "), "AB123")
        self.assertEqual(normalize("Exception", "discard"), "")

    def test_dates(self):
        self.assertTrue(active("2026-01-01", "2026-01-31", "2026-01-31"))
        self.assertFalse(active("2026-01-01", "2026-01-31", "2026-02-01"))

    def test_metadata(self):
        docs = [json.loads(p.read_text()) for p in Path("riayati_integration").rglob("*.json")]
        self.assertEqual(sum(d["doctype"] == "DocType" for d in docs), 18)
        for doc in docs:
            if doc["doctype"] == "DocType":
                self.assertEqual(doc["field_order"], [x["fieldname"] for x in doc["fields"]])
                self.assertFalse(any(p.get("delete") or p.get("export") for p in doc["permissions"]))
                if doc["name"] == "Riayati Demo Run":
                    self.assertEqual(doc["permissions"], [{"role": "Riayati Administrator", "read": 1}])

    def test_local_digits(self):
        self.assertEqual(normalize("Emirates ID", "٧٨٤-٢٠٠٠-٠٠٠٠٠٠٠-٠"), "784200000000000")
        self.assertEqual(normalize("GCC", " aa-۱۲ "), "AA-12")

    def test_invalid_alternatives(self):
        for kind, text in [("Passport", "--"), ("Passport", "@x"), ("GCC", "ab/12"), ("Other", "ab")]:
            with self.assertRaises(ValueError):
                normalize(kind, text)

    def test_arabic_coverage(self):
        root = Path("riayati_integration")
        with (root / "translations/ar.csv").open() as stream:
            translations = dict(csv.reader(stream))
        labels = {"Riayati", "Riayati Integration", "Riayati Manager", "Riayati Reviewer"}
        for path in root.rglob("*.json"):
            doc = json.loads(path.read_text())
            labels.add(doc.get("title") or doc["name"])
            for field in doc.get("fields", []) + doc.get("items", []) + doc.get("shortcuts", []):
                labels.add(field["label"])
                if field.get("fieldtype") == "Select":
                    labels.update(filter(None, field["options"].splitlines()))
        for path in root.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "_":
                    if isinstance(node.args[0], ast.Constant):
                        labels.add(ast.literal_eval(node.args[0]))
        self.assertFalse(labels - translations.keys())
        for key in labels:
            self.assertTrue(translations[key] and translations[key] != key)
