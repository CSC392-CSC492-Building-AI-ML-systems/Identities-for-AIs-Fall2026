"""Fallback card lookup (cards/card_lookup.py): version -> family -> developer -> none."""
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "cards"))
import card_lookup  # noqa: E402

MODELS = card_lookup.load_catalog()
# Models the identifiers were trained on: never-seen test models must not feed any card.
KNOWN = json.loads((REPO / "system/models/harness/v3/manifest.json").read_text())["supported_models"]
NEVER_SEEN = ["claude-haiku-5.5", "gpt-6-luna", "gpt-6.1-terra", "gemma3-1b", "llama3.2-1b", "qwen2.5-3b"]


def lookup(**kw):
    return card_lookup.lookup_card(MODELS, known=KNOWN, **kw)


class CardLookupTests(unittest.TestCase):
    def test_catalog_lines_match_harness_families(self):
        expected = {"llama3.1-8b": "Llama", "qwen3-8b": "Qwen", "gemma3-4b": "Gemma", "gpt-5.6-luna": "GPT Luna",
                    "gpt-5.6-terra": "GPT Terra", "claude-sonnet-5.5": "Claude Sonnet",
                    "claude-haiku-4.5": "Claude Haiku", "gemini-3.8-flash": "Gemini Flash"}
        for key, line in expected.items():
            self.assertEqual(MODELS[key]["line"], line)

    def test_known_version_gets_exact_card(self):
        for key in KNOWN:
            card = lookup(version_key=key)
            self.assertEqual(card["level"], "version")
            self.assertEqual(card["model_key"], key)
            self.assertEqual(len(card["domains"]), 4)

    def test_line_with_two_known_versions_gets_family_card(self):
        card = lookup(line="Llama")
        self.assertEqual(card["level"], "family")
        self.assertEqual(sorted(card["known_models"]), ["llama3.1-8b", "llama3.2-3b"])

    def test_line_with_one_known_version_falls_back_to_developer(self):
        card = lookup(line="GPT Luna")
        self.assertEqual((card["level"], card["label"]), ("developer", "OpenAI"))
        self.assertIn("only one GPT Luna version is known", card["note"])

    def test_never_seen_gpt_gets_openai_developer_card(self):
        card = lookup(version_key="gpt-6-luna", line="GPT Luna", developer="OpenAI")
        self.assertEqual((card["level"], card["label"]), ("developer", "OpenAI"))
        self.assertEqual(sorted(card["known_models"]), ["gpt-5.6-luna", "gpt-5.6-terra"])

    def test_never_seen_haiku_judged_sonnet_gets_anthropic_card(self):
        card = lookup(version_key="claude-haiku-5.5", line="Claude Sonnet")
        self.assertEqual((card["level"], card["label"]), ("developer", "Anthropic"))

    def test_never_seen_models_never_feed_a_card(self):
        for developer in ("OpenAI", "Anthropic", "Google", "Meta", "Alibaba"):
            card = lookup(developer=developer)
            self.assertFalse(set(card["known_models"]) & set(NEVER_SEEN), developer)
        for key in NEVER_SEEN:
            self.assertNotEqual(lookup(version_key=key)["level"], "version", key)

    def test_nothing_identified_gets_no_card(self):
        for kw in ({}, {"line": "Unknown", "developer": "Unknown"}, {"developer": "DeepSeek"}):
            card = lookup(**kw)
            self.assertEqual(card["level"], "none")
            self.assertEqual(card["domains"], [])

    def test_group_card_values_come_only_from_its_members(self):
        card = lookup(developer="Google")
        self.assertEqual(card["level"], "developer")
        for domain in card["domains"]:
            for field in domain["fields"]:
                for value in field["values"]:
                    self.assertTrue(set(value["from_models"]) <= set(card["known_models"]))
                self.assertEqual(field["same_for_all"], len(field["values"]) == 1
                                 and len(field["values"][0]["from_models"]) == len(card["known_models"]))

    def test_group_card_is_never_confirmed(self):
        for kw in ({"line": "Llama"}, {"developer": "OpenAI"}):
            card = lookup(**kw)
            self.assertFalse(card["confirmed"])
            self.assertIsNone(card["model_key"])


if __name__ == "__main__":
    unittest.main()
