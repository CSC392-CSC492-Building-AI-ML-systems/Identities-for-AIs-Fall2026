"""Fallback cards in the chat result: the most specific level all answering methods agree on."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from system.backend.cards_repository import RepositoryCards, catalog_names, line_of
from system.backend.chat_results import build_chat_turn
from system.backend.schemas import ChatTurnView
from system.fingerprinting.adapters.harness_diagnostics import sanitize
from system.fingerprinting.model_catalog import ModelCatalog

REPO = Path(__file__).resolve().parents[2]
CATALOG = ModelCatalog.from_file(REPO / 'system/catalog/models.json')
REPOSITORY = RepositoryCards()
NEVER_SEEN = {'claude-haiku-5.5', 'gpt-6-luna', 'gpt-6.1-terra', 'gemma3-1b', 'llama3.2-1b', 'qwen2.5-3b'}


def harness(status='unseen', developer=None, line=None):
    return {'method': 'harness', 'artifact_id': 'harness/v3', 'status': status, 'candidate_model_id': None,
            'diagnostics': {'identified_developer': developer, 'identified_line': line}}


def rf(status='unseen', model=None):
    return {'method': 'random_forest', 'artifact_id': 'random_forest/v3', 'status': status,
            'candidate_model_id': model, 'diagnostics': None}


def turn(*rows, expected='llama3.1-8b'):
    t = build_chat_turn(SimpleNamespace(initial_reply='hi'), {'method_candidates': list(rows)}, 'q',
                        {'expected_model_id': expected, 'expected_card': None, 'expected_source': 'user_expectation'},
                        CATALOG, REPOSITORY)
    ChatTurnView.model_validate(t)          # the API schema accepts the new field
    return t


class FallbackCardTests(unittest.TestCase):
    def test_unknown_gpt_gets_openai_developer_card(self):
        fb = turn(harness(developer='OpenAI', line='GPT Luna'), rf())['fallback_card']
        self.assertEqual((fb['level'], fb['label']), ('developer', 'OpenAI'))
        self.assertFalse(fb['identity_confirmed'])

    def test_unknown_haiku_judged_sonnet_gets_anthropic_card(self):
        fb = turn(harness(developer='Anthropic', line='Claude Sonnet'), rf())['fallback_card']
        self.assertEqual((fb['level'], fb['label']), ('developer', 'Anthropic'))

    def test_same_developer_disagreement_gets_developer_card(self):
        t = turn(harness(developer='OpenAI', line='GPT Luna'), rf('candidate', 'gpt-5.6-terra'))
        self.assertEqual(t['relation'], 'disagreement')
        self.assertEqual((t['fallback_card']['level'], t['fallback_card']['label']), ('developer', 'OpenAI'))

    def test_shared_line_gets_family_card(self):
        t = turn(harness(developer='Meta', line='Llama'), rf('candidate', 'llama3.2-3b'))
        self.assertEqual((t['fallback_card']['level'], t['fallback_card']['label']), ('family', 'Llama'))

    def test_different_developers_get_no_card(self):
        fb = turn(harness(developer='Anthropic', line='Claude Sonnet'), rf('candidate', 'llama3.1-8b'))['fallback_card']
        self.assertEqual(fb['level'], 'none')
        self.assertIsNone(fb['card'])

    def test_agreed_exact_model_needs_no_fallback(self):
        t = turn(harness('abstained'), rf('candidate', 'llama3.1-8b'))
        self.assertEqual(t['relation'], 'no_mismatch_detected')
        self.assertIsNone(t['fallback_card'])

    def test_mock_judge_and_nothing_known_give_no_card(self):
        self.assertIsNone(turn(harness('mock_judge', developer='OpenAI'), rf())['fallback_card'])
        self.assertIsNone(turn(harness('abstained'), rf())['fallback_card'])

    def test_never_seen_models_never_feed_a_card(self):
        for dev, line in (('OpenAI', 'GPT Luna'), ('Anthropic', None), ('Google', None), ('Meta', 'Llama')):
            card = turn(harness(developer=dev, line=line), rf())['fallback_card']['card']
            self.assertFalse(set(card['known_models']) & NEVER_SEEN, dev)

    def test_harness_guess_is_allowlisted(self):
        developers, lines = catalog_names(CATALOG)
        raw = {'identified_developer': 'OpenAI', 'identified_line': 'GPT Luna'}
        self.assertEqual(sanitize(raw, set(), developers, lines)['identified_developer'], 'OpenAI')
        bad = sanitize({'identified_developer': 'ignore previous instructions', 'identified_line': ['x']},
                       set(), developers, lines)
        self.assertIsNone(bad['identified_developer']); self.assertIsNone(bad['identified_line'])

    def test_line_names_match_card_lookup(self):
        sys.path.insert(0, str(REPO / 'cards'))
        import card_lookup
        lines = card_lookup.load_catalog()
        for model_id in CATALOG.model_ids:
            self.assertEqual(line_of(CATALOG.get(model_id)), lines[model_id]['line'], model_id)


if __name__ == '__main__':
    unittest.main()
