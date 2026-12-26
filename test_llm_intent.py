"""Offline checks for structured extraction validation and calculations."""
import os
import unittest
from unittest.mock import patch

import pandas as pd
from src.llm_intent import FoodIntent, Portion, extract_food_intent, calculate_intent


class IntentTests(unittest.TestCase):
    def setUp(self):
        self.food = pd.DataFrame([dict(food_name='Boiled Eggs', serving_size='100g',
                                       protein_g=12.6, calories=155, carbs_g=1.1,
                                       fat_g=10.6, fiber_g=0)])

    @patch.dict(os.environ, {'GROQ_API_KEY': ''})
    def test_no_key(self):
        self.assertIsNone(extract_food_intent('protein in two eggs', self.food))

    @patch('langchain_openai.ChatOpenAI')
    @patch.dict(os.environ, {'GROQ_API_KEY': 'test-only'})
    def test_validated_egg_count(self, client):
        client.return_value.with_structured_output.return_value.invoke.return_value = FoodIntent(
            intent='nutrition', nutrient='protein',
            portions=[Portion(food='Boiled Eggs', quantity=2, unit='egg')])
        intent = extract_food_intent('protein in two eggs', self.food)
        self.assertIsNotNone(intent)
        answer, sources = calculate_intent(intent, self.food)
        self.assertIn('12.6', answer)
        self.assertEqual(sources[0][0], 'Food · Boiled Eggs')

    @patch('langchain_openai.ChatOpenAI')
    @patch.dict(os.environ, {'GROQ_API_KEY': 'test-only'})
    def test_reject_invented_food_or_nutrient(self, client):
        invoke = client.return_value.with_structured_output.return_value.invoke
        invoke.return_value = FoodIntent(intent='nutrition', nutrient='protein',
                                         portions=[Portion(food='Shakshuka', quantity=2)])
        self.assertIsNone(extract_food_intent('protein in two eggs', self.food))
        invoke.return_value = FoodIntent(intent='nutrition', nutrient='fat',
                                         portions=[Portion(food='Boiled Eggs')])
        self.assertIsNone(extract_food_intent('protein in eggs', self.food))


if __name__ == '__main__':
    unittest.main()
