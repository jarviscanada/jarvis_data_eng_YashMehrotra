import unittest
from src.conversation_scope import ConversationState, resolve


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.state = ConversationState()

    def accept(self, text):
        result = resolve(text, self.state)
        self.assertTrue(result['ready'], result)
        self.state.accept(result)
        return result

    def test_followup_switch_and_comparison(self):
        self.accept('BMO credit risk in 2025')
        self.assertEqual(self.accept('What were its credit losses?')['banks'], ['BMO'])
        self.assertEqual(self.accept('Compare TD with it')['banks'], ['TD', 'BMO'])
        self.assertFalse(resolve('What were its losses?', self.state)['ready'])
        self.assertEqual(self.accept('Now describe TD liquidity risk')['banks'], ['TD'])
        self.assertEqual(self.accept('What was its LCR?')['banks'], ['TD'])
        self.assertEqual(self.accept('Compare TD with it')['banks'], ['TD', 'BMO'])

    def test_unknown_bank_cannot_inherit_known_entity(self):
        self.accept('BMO credit risk in 2025')
        self.assertFalse(resolve('What did Bank of Atlantis report?', self.state)['ready'])
        self.assertEqual(self.state.banks, ['BMO'])

    def test_gotham_case_variants_never_inherit_bmo(self):
        self.accept('BMO credit risk in 2025')
        for bank in ['bank of gotham', 'Bank of Gotham', 'BANK OF GOTHAM',
                     'gotham bank', 'Gotham Bank', 'bank of atlantis']:
            with self.subTest(bank=bank):
                result = resolve(f'What did {bank} disclose about credit risk in its 2025 annual report?', self.state)
                self.assertFalse(result['ready'])
                self.assertIn('outside the supported scope', result['message'])
                self.assertEqual(self.state.banks, ['BMO'])

    def test_unknown_bank_is_rejected_while_clarification_pending(self):
        self.accept('Compare TD and BMO in 2025')
        resolve('What was its liquidity coverage ratio?', self.state)
        pending = self.state.pending_question
        result = resolve('What did bank of gotham disclose about credit risk in 2025?', self.state)
        self.assertFalse(result['ready'])
        self.assertIn('outside the supported scope', result['message'])
        self.assertEqual(self.state.pending_question, pending)
        clarified = self.accept('BMO')
        self.assertIn('liquidity coverage ratio', clarified['retrieval_query'])

    def test_generic_bank_references_still_resolve(self):
        self.accept('bmo credit risk in 2025')
        for reference in ['the bank', 'that bank', 'THE BANK', 'its']:
            result = resolve(f'What was {reference} liquidity coverage ratio?', self.state)
            self.assertTrue(result['ready'], result)
            self.assertEqual(result['banks'], ['BMO'])

    def test_unknown_bank_in_comparison_with_supported_bank(self):
        self.accept('BMO credit risk in 2025')
        self.assertFalse(resolve('Compare TD with bank of gotham in 2025', self.state)['ready'])

    def test_no_year_and_out_of_corpus_year(self):
        self.assertFalse(resolve('BMO credit risk', self.state)['ready'])
        self.assertFalse(resolve('BMO credit risk 2030', self.state)['ready'])

    def test_year_override_and_two_period_comparison(self):
        self.accept('BMO liquidity in 2025')
        result = self.accept('Compare BMO liquidity in 2024 and 2025')
        self.assertEqual(result['years'], [2024, 2025])
        self.assertEqual(len(result['scopes']), 2)

    def test_alias_and_explicit_possessive(self):
        self.assertEqual(self.accept('What did Scotiabank say about its risks in 2025?')['banks'], ['BNS'])

    def test_bank_clarification_preserves_liquidity_question(self):
        self.accept('Compare TD and BMO in 2025')
        for wording in ["What was it's liquidity coverage ratio?", 'What was its liquidity coverage ratio?']:
            self.assertFalse(resolve(wording, self.state)['ready'])
            result = resolve('BMO', self.state)
            self.assertTrue(result['ready'])
            self.assertEqual(result['banks'], ['BMO'])
            self.assertEqual(result['years'], [2025])
            self.assertIn('liquidity coverage ratio', result['retrieval_query'])
            self.assertNotIn('it\'s', result['retrieval_query'])
            self.state.accept(result)
            self.assertIsNone(self.state.pending_question)
            self.accept('Compare TD and BMO in 2025')

    def test_new_complete_question_replaces_pending_request(self):
        self.accept('Compare TD and BMO in 2025')
        resolve('What was its liquidity coverage ratio?', self.state)
        result = self.accept('What did RBC disclose about climate risk in 2024?')
        self.assertEqual(result['banks'], ['RBC'])
        self.assertNotIn('liquidity coverage ratio', result['retrieval_query'])
        self.assertIsNone(self.state.pending_question)

    def test_initial_missing_bank_can_be_supplied_as_short_reply(self):
        self.assertFalse(resolve('What was the liquidity coverage ratio in 2025?', self.state)['ready'])
        result = self.accept('Bank of Montreal')
        self.assertEqual(result['banks'], ['BMO'])
        self.assertIn('liquidity coverage ratio', result['retrieval_query'])


if __name__ == '__main__':
    unittest.main()
