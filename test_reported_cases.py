"""Regression cases for the reported failures and bilingual behavior."""
import csv
import os

os.environ['GYMBOT_RETRIEVAL'] = 'bm25'
os.environ.pop('GROQ_API_KEY', None)
from src.smart import SmartEngine

engine = SmartEngine()
profile = dict(sex='Male', age=25, weight=70, height=170, goal='Stay fit',
               activity='Mostly sitting', level='Beginner', days=3, diets=[],
               likes='', medical=False, equipment=['Bodyweight'], sore=[])
week = engine.meals(profile, 1)
training = engine.workouts(profile)
with open('eval/behavior_questions.csv', encoding='utf-8', newline='') as f:
    cases = list(csv.DictReader(f))
for case in cases:
    answer, _ = engine.answer(case['query'], profile, week, training)
    assert case['expected_text'].lower() in answer.lower(), (case['query'], answer)
    print('ok', case['query'])
assert 'higher' in engine.answer('which has more protein, ful or koshari?')[0]
assert not engine.answer("what's the capital of France")[1]
for day in training['days']:
    ranks = [0 if r['Type'].lower() == 'compound' else 1 for r in day['rows']]
    assert ranks == sorted(ranks), day['title']
assert '100 g' in engine.answer('protein in 100 g of Boiled Eggs')[0]
assert '12.6' in engine.answer('how much protein is in two eggs')[0]
for question, expected in [('what is chicken breast', 'Roasted Chicken Breast'),
                           ('what is lentils', 'Cooked Lentils'),
                           ('brown rice', 'Brown Rice'), ('greek yogurt', 'Greek Yogurt')]:
    answer, _ = engine.answer(question)
    assert expected.lower() in answer.lower(), (question, answer)
print(f'Passed {len(cases)} behavior cases')
