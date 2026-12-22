import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
from src.smart import SmartEngine, family, LEGS
e = SmartEngine()
p = dict(sex="Male", age=25, weight=75, height=175, goal="Build muscle", activity="Somewhat active", level="Beginner",
         days=3, diets=[], likes="", medical=False, equipment=["Bodyweight"])
week, train = e.meals(p, 2), e.workouts(p)
ask = lambda q: e.answer(q, p, week, train)[0]
for q, want in [("calories in apple", "Apple"), ("how many calories in brown rice", "Calories"), ("is broccoli healthy", ""),
                ("give me a meal plan", "Day 1"), ("how to do arnold press", "Muscle"), ("my knee hurts when I squat", "physio"),
                ("how to lose 10 kg in one week", "can't plan"), ("كام سعر حراري في الكشري", "Koshari"), ("PPL workout", "Push Pull Legs"),
                ("I am allergic to peanuts", "cannot verify allergen"), ("my workout", "saved from your profile"),
                ("what about day 2?", train["days"][1]["title"])]:
    a = ask(q)
    ok = want.lower() in a.lower() and (q == "PPL workout" or "Split**" not in a and "Bro Split" not in a and "Push Pull" not in a)
    if q == "I am allergic to peanuts":
        ok = ok and "Roasted Peanuts" not in a
    if q == "what about day 2?":
        ok = ok and "Built from the split" not in a and "Your saved training plan" in str(e.answer(q, p, week, train)[1])
    print("ok  " if ok else "FAIL", q, "" if ok else a[:100])
    if not ok:
        raise AssertionError(f"chat logic failed for: {q}")
def rows(plan): return [r for d in plan["days"] for r in d["rows"]]
old = e.workouts(dict(p, age=65, medical=True, level="Advanced", equipment=e.equipment_options))
print("gentle", all(r["Sets"] <= 2 and "Jump" not in r["Exercise"] and "Deadlift" not in r["Exercise"] for r in rows(old)))
print("legs daily", all(any(r["Muscle"] == "Legs" and re.search(LEGS, r["Exercise"], re.I) for r in d["rows"]) for d in train["days"]))
print("no repeats", all(len({family(r["Exercise"]) for r in d["rows"]}) == len(d["rows"]) for d in train["days"]))
print("knee", not any("squat" in r["Exercise"].lower() for r in rows(e.workouts(dict(p, sore=["Knee"])))))
print("reps", train["reps"], train["intensity"])
for d in train["days"]: print([r["Exercise"] for r in d["rows"]])
