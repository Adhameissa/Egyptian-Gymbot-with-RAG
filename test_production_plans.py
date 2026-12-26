"""Regression checks for the curated planner and its project policy limits."""
import unittest
from collections import Counter

from src.engine import GYM_DEFAULT
from src.smart import SmartEngine


class PlannerPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = SmartEngine()

    def test_catalog_integrity(self):
        names = self.engine.planner_exercises.exercise_name
        self.assertFalse(names.duplicated().any())
        self.assertTrue(set(names) <= set(self.engine.ex.exercise_name))

    def test_plans(self):
        for level, cap in [('Beginner', 8), ('Intermediate', 12), ('Advanced', 16)]:
            for days in (2, 3, 4, 5, 6):
                for equipment in (['Bodyweight'], ['Bodyweight', 'Dumbbells'], list(GYM_DEFAULT)):
                    with self.subTest(level=level, days=days, equipment=equipment):
                        p = dict(sex='Male', age=25, weight=70, height=170, goal='Build muscle',
                                 activity='Mostly sitting', level=level, days=days, diets=[],
                                 likes='', medical=False, equipment=equipment, sore=[])
                        plan = self.engine.workouts(p)
                        allowed = set(self.engine.planner_exercises.exercise_name)
                        self.assertEqual(len(plan['days']), days)
                        totals = Counter()
                        for day in plan['days']:
                            self.assertTrue(day['rows'], day['title'])
                            for row in day['rows']:
                                self.assertIn(row['Exercise'], allowed)
                                self.assertIn(row['Equipment'], equipment)
                                self.assertGreater(row['Sets'], 0)
                                self.assertLessEqual(row['Sets'], 2 if level == 'Beginner' else 4)
                                self.assertGreaterEqual(row['Rest s'], 120 if row['Type'] == 'Compound' else 60)
                                totals[row['Muscle']] += row['Sets']
                        self.assertTrue(all(n <= cap for n in totals.values()), totals)


if __name__ == '__main__':
    unittest.main()
