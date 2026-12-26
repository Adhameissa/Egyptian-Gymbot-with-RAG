"""Natural-language food requests and conversational follow-ups."""
import os
import unittest
from unittest.mock import patch
from src.smart import SmartEngine


class RecommendationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = SmartEngine()

    @patch.dict(os.environ, {'GROQ_API_KEY': '', 'GYMBOT_RETRIEVAL': 'bm25'})
    def test_requests(self):
        cases = [
            ('i want a dessert', 'Dessert Options', 'Dessert', False),
            ('dessert', 'Dessert Options', 'Dessert', False),
            ('i hant a high protien', 'High-Protein Food Options', None, True),
            ('high protien food', 'High-Protein Food Options', None, True),
            ('high protein food breackfast', 'High-Protein Breakfast Options', 'Breakfast', True),
            ('what can I eat for breakfast', 'Breakfast Options', 'Breakfast', False),
            ('give me a high protein dessert', 'High-Protein Dessert Options', 'Dessert', True),
            ('low calorie dessert', 'Lower-Calorie Dessert Options', 'Dessert', False),
        ]
        rows = self.engine.food.set_index('food_name')
        for query, title, category, protein in cases:
            with self.subTest(query=query):
                answer, sources = self.engine.answer(query)
                self.assertIn(title.lower(), answer.lower())
                self.assertTrue(sources)
                for label, _ in sources:
                    row = rows.loc[label.removeprefix('Food · ')]
                    if category:
                        self.assertEqual(row.category, category)
                    if protein:
                        self.assertGreaterEqual(row.protein_g, 10)

    @patch.dict(os.environ, {'GROQ_API_KEY': '', 'GYMBOT_RETRIEVAL': 'bm25'})
    def test_followups(self):
        answer, sources, state = self.engine.answer_with_context('high protein breakfast')
        self.assertIsNotNone(state)
        other, next_sources, state = self.engine.answer_with_context('more', previous=state)
        self.assertFalse({s for s, _ in sources} & {s for s, _ in next_sources})
        self.assertIsNotNone(state)
        answer, _, _ = self.engine.answer_with_context('vegetarian ones', previous=state)
        self.assertNotIn('couldn\'t find', answer)

    def test_specific_nutrition_is_preserved(self):
        answer, _ = self.engine.answer('protein in eggs')
        self.assertIn('Boiled Eggs', answer)


if __name__ == '__main__':
    unittest.main()
