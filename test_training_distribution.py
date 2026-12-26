"""Checks for distributed working sets and split-specific programming."""
import unittest
from collections import Counter, defaultdict

from src.engine import Engine, GYM_DEFAULT
from src.smart import SmartEngine
from src.training_distribution import SESSION_LIMITS


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = SmartEngine()
        cls.profile = dict(sex='Male', age=25, weight=70, height=170,
                           goal='Build muscle', activity='Mostly sitting',
                           level='Intermediate', days=4, diets=[], likes='',
                           medical=False, equipment=list(GYM_DEFAULT), sore=[])

    def test_upper_lower_spreads_patterns(self):
        plan = self.engine.workouts(self.profile, split='Upper Lower')
        chest = defaultdict(list)
        for i, day in enumerate(plan['days']):
            for row in day['rows']:
                if row['Muscle'] == 'Chest':
                    chest[row['Pattern']].append((i, row['Sets']))
        self.assertEqual(set(chest), {'Chest Flat', 'Chest Incline'})
        for exposures in chest.values():
            self.assertEqual(exposures, [(0, 2), (2, 2)])
        self.assertEqual(plan['weekdays'], ['Mon', 'Tue', 'Thu', 'Sat'])

    def test_all_splits_and_equipment(self):
        splits = [('Full Body', 3), ('Upper Lower', 4), ('Upper Lower 2', 6),
                  ('Push Pull Legs', 6), ('Arnold Split', 6), ('Bro Split', 5),
                  ('PHUL', 4), ('PHAT', 5), ('Full Body 2', 4), ('5 Day Split', 5)]
        for split, days in splits:
            for level in ('Beginner', 'Intermediate', 'Advanced'):
                for equipment in (['Bodyweight'], ['Bodyweight', 'Dumbbells'], list(GYM_DEFAULT)):
                    with self.subTest(split=split, level=level, equipment=equipment):
                        profile = dict(self.profile, days=days, level=level, equipment=equipment)
                        plan = self.engine.workouts(profile, split=split)
                        self.assertEqual(len(plan['days']), days)
                        self.assertEqual(len(set(plan['weekdays'])), days)
                        totals = Counter()
                        for day in plan['days']:
                            rows = day['rows']
                            self.assertTrue(rows, day['title'])
                            self.assertLessEqual(sum(r['Sets'] for r in rows), SESSION_LIMITS[level])
                            self.assertEqual(len({r['Pattern'] for r in rows}), len(rows))
                            for row in rows:
                                self.assertEqual(row['Sets'], 2)
                                self.assertIn(row['Equipment'], equipment)
                                self.assertGreaterEqual(row['Rest s'], 120 if row['Type'] == 'Compound' else 60)
                                totals[row['Muscle']] += row['Sets']
                        for row in plan['volume']:
                            self.assertEqual(row['Sets'], totals[row['Muscle']])
                            self.assertLessEqual(row['Sets'], row['Max'])

    def test_phul_strength_and_hypertrophy(self):
        plan = self.engine.workouts(self.profile, split='PHUL')
        strength = [r for r in plan['days'][0]['rows'] if r['Type'] == 'Compound']
        size = [r for r in plan['days'][2]['rows'] if r['Type'] == 'Compound']
        self.assertTrue(strength and size)
        self.assertTrue(all(r['Reps'] == '5-8' for r in strength))
        self.assertTrue(all(r['Reps'] == '6-10' for r in size))

    def test_engine_and_chat_use_same_planner(self):
        self.assertEqual(Engine().workouts(self.profile), self.engine.workouts(self.profile))


if __name__ == '__main__':
    unittest.main()
