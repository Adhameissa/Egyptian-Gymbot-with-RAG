"""Regression coverage for short, incomplete and misspelled questions."""
import os
import unittest
from unittest.mock import patch

from src.smart import SmartEngine


class UnderstandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = SmartEngine()
        cls.profile = dict(sex='Male', age=25, weight=70, height=170, goal='Build muscle',
                           activity='Mostly sitting', level='Intermediate', days=4,
                           diets=[], likes='', medical=False,
                           equipment=['Bodyweight', 'Dumbbells'], sore=[])

    @patch.dict(os.environ, {'GROQ_API_KEY': '', 'GYMBOT_RETRIEVAL': 'bm25'})
    def test_short_questions(self):
        cases = {
            'egg': ['Boiled Eggs', 'Scrambled Eggs with Tomatoes', 'Cheese Omelet'],
            'scrambled egg': ['Scrambled Eggs with Tomatoes'],
            'egg with tomato': ['Scrambled Eggs with Tomatoes'],
            'what is white rice': ['Plain Boiled Rice'],
            'koshari': ['Koshari'],
            'what is intensity': ['Training intensity', 'RIR'],
            'intensity': ['Training intensity'],
            'high intensity': ['High Intensity'],
            'leg extension': ['Leg Extensions'],
            'leg extenson': ['Leg Extensions'],
            'bench press': ['Barbell Bench Press', 'Dumbbell Bench Press'],
            'dumbbell bench press': ['Dumbbell Bench Press'],
            'db bench press': ['Dumbbell Bench Press'],
            'leg ext': ['Leg Extensions'],
            'what is rdl': ['Romanian Deadlift'],
            'scrambeld eggs': ['Scrambled Eggs with Tomatoes'],
            'bannana': ['Banana'],
            'what is red pasta': ['Red Pasta'],
            'egg with tomatoes': ['Scrambled Eggs with Tomatoes'],
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                answer, sources = self.engine.answer(query, self.profile)
                self.assertTrue(sources, answer)
                for text in expected:
                    self.assertIn(text.lower(), answer.lower())

    def test_split_words_and_numbers(self):
        for query in ('i want a 3 days split', 'three day split', '3-day workout plan'):
            with self.subTest(query=query):
                answer, _ = self.engine.answer(query, self.profile)
                self.assertIn('Full Body', answer)
                self.assertIn('Day 3', answer)
                self.assertNotIn('Day 4 ·', answer)

    def test_no_false_nutrition_conversion(self):
        answer, _ = self.engine.answer('protein in scrambled eggs', self.profile)
        self.assertIn('Tomatoes', answer)
        self.assertNotIn('Boiled Eggs', answer)

    def test_unrelated_question(self):
        answer, sources = self.engine.answer('who is messi', self.profile)
        self.assertIn("couldn't find", answer)
        self.assertFalse(sources)


if __name__ == '__main__':
    unittest.main()
