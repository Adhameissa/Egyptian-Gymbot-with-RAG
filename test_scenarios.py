"""Broad local chat and plan scenarios. Run with: py -3 test_scenarios.py"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import re

from src.engine import DIET_TAGS, GYM_DEFAULT
from src.smart import SmartEngine, family


engine = SmartEngine()
profile = dict(
    sex="Male", age=25, weight=70, height=170, goal="Stay fit",
    activity="Mostly sitting", level="Beginner", days=3, diets=[], likes="",
    medical=False, equipment=["Bodyweight"], sore=[],
)
week = engine.meals(profile)
training = engine.workouts(profile)
checks = 0


def check(label, condition):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(label)


def ask(query):
    return engine.answer(query, profile, week, training)


# Every local dataset is indexed, including the Gym Book PDF.
check("food index includes catalog and recipes", len(engine.food_docs) > len(engine.food))
check("exercise index is populated", len(engine.ex_docs) == len(engine.ex))
check("training guides are indexed", len(engine.guide_docs) >= 40)
check("Gym Book pages are indexed", len(engine.book_docs) > 100)

# A varied question set checks food, exercise, splits, prescriptions, safety,
# saved plans, Arabic lookup, and searches over the PDF.
cases = [
    ("calories in koshari", "Koshari"),
    ("tell me about ful medames", "Ful Medames"),
    ("what is the nutrition for brown rice", "Brown Rice"),
    ("how many calories are in an apple", "Apple"),
    ("how do I do barbell bench press", "Barbell Bench Press"),
    ("how to perform wall slide", "Wall Slide"),
    ("what is high intensity", "High Intensity"),
    ("weekly set volume", "Weekly set targets"),
    ("recommended splits for 4 days", "Recommended splits"),
    ("what should I train on Day 2?", training["days"][1]["title"]),
    ("my workout", "This is the plan saved from your profile."),
    ("give me a meal plan", "Day 7"),
    ("I am allergic to peanuts", "cross-contact"),
    ("my knee hurts when I squat", "physiotherapist"),
    ("how to lose 10 kg in one week", "can't plan that"),
    ("كام سعر حراري في الكشري؟", "Koshari"),
    ("كيف أعمل فول مدمس؟", "Ful Medames"),
    ("how can I use progressive overload", "progressively overload"),
    ("how should I warm up before training", "warm-up"),
]
for query, expected in cases:
    answer, _ = ask(query)
    check("chat answer: " + query, expected.lower() in answer.lower())

# Split aliases must override the saved 3-day profile, including the singular
# wording used in the pasted example.
for query in ("PPL", "PPL plan", "Push Pull Legs", "push pull leg plan",
              "push/pull/legs split", "push-pull-leg routine", "pushpulllegs"):
    answer, _ = ask(query)
    check("split alias: " + query, "**Push Pull Legs**" in answer and "Day 6" in answer)
for query, split in (("Arnold split", "Arnold Split"), ("Upper Lower plan", "Upper Lower"),
                     ("PHUL plan", "PHUL"), ("PHAT plan", "PHAT"),
                     ("five day split", "5 Day Split")):
    answer, _ = ask(query)
    check("split route: " + query, f"**{split}**" in answer)

# Book specific queries should surface PDF chunks, and should not be crowded
# out by unrelated food rows.
for query in ("how do I warm up before lifting", "what does the Gym Book say about bench press form",
              "how does progressive overload work"):
    hits = engine.retrieve(query)
    check("book retrieval: " + query, any(source.startswith("Gym Book") for source, _ in hits))

# Diet filtering uses the catalog's inferred tags for every supported diet.
for diet, blocked in DIET_TAGS.items():
    restricted = dict(profile, diets=[diet])
    restricted_week = engine.meals(restricted)
    tags = engine.food.set_index("food_name")["tags"]
    foods = [item["Food"] for day in restricted_week for _, meal in day for item in meal]
    check("diet filter: " + diet, all(not (set(tags[name]) & blocked) for name in foods))

# Equipment, soreness, and limited-profile rules apply after every split is
# assembled.  No day repeats one movement family.
for label, equipment in (("home", ["Bodyweight"]),
                         ("home dumbbells", ["Bodyweight", "Dumbbells"]),
                         ("gym", list(GYM_DEFAULT))):
    p = dict(profile, equipment=equipment, days=4, level="Intermediate")
    plan = engine.workouts(p)
    check(label + " equipment", all(row["Equipment"] in equipment for day in plan["days"] for row in day["rows"]))

knee_plan = engine.workouts(dict(profile, days=6, sore=["Knee"], equipment=list(GYM_DEFAULT)))
knee_block = re.compile(r"squat|lunge|jump|step.?up|leg extension|leg press(?:es)?|hack squat|pistol|deadlift|clean|snatch|jerk|sprint|burpee", re.I)
check("knee filter removes common loaded moves", not any(knee_block.search(row["Exercise"]) for day in knee_plan["days"] for row in day["rows"]))

limited = engine.workouts(dict(profile, age=65, medical=True, level="Advanced", days=4, equipment=list(GYM_DEFAULT)))
check("limited plan is gentle", limited["intensity"] == "Low Intensity" and all(
    row["Sets"] <= 2 and row["Reps"] in {"10-15", "20–30 s"} and row["Rest s"] >= 90
    for day in limited["days"] for row in day["rows"]))

arnold = engine.workouts(dict(profile, days=6), split="Arnold Split")
check("Arnold shoulder day stays focused", all(row["Muscle"] == "Shoulders" for row in arnold["days"][1]["rows"]))
check("under-target volume is disclosed", any("below target" in note for note in arnold["notes"]))
check("family matcher avoids Narrow substring false match", family("Narrow Stance Leg Press") == family("Leg Press"))
check("family matcher folds singular and plural push-ups", family("Push-up") == family("Push-ups"))
for plan in (engine.workouts(dict(profile, days=6), split="Arnold Split"),
             engine.workouts(dict(profile, days=6), split="Push Pull Legs")):
    check("no repeated movement patterns", all(
        len({row["Pattern"] for row in day["rows"]}) == len(day["rows"])
        for day in plan["days"]))

print(f"passed {checks} scenarios")
