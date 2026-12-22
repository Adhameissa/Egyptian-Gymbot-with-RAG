"""Simulate Ask-tab questions against the CSV-backed engine. Run: py -3 simulate_chat.py"""
from src.engine import Engine, GYM_DEFAULT
from src.smart import SmartEngine as Engine

engine = Engine()
profile = dict(
    sex="Male", age=25, weight=75, height=178, goal="Build muscle",
    activity="Somewhat active", level="Intermediate", days=4, diets=[],
    likes="chicken, rice", medical=False, equipment=list(GYM_DEFAULT),
)
week = engine.meals(profile)
training = engine.workouts(profile)

CASES = [
    ("high intensity 4 days plan", ("Upper Lower", "High Intensity", "Day 1")),
    ("high intenity 4 days plan", ("Upper Lower", "High Intensity")),
    ("PHUL plan", ("PHUL",)),
    ("PPL workout", ("Push Pull Legs",)),
    ("what is high intensity", ("High Intensity", "6-10")),
    ("weekly set volume", ("Chest", "priority")),
    ("recommended splits for 4 days", ("Upper Lower", "PHUL")),
    ("calories in koshari", ("**Koshari**", "Calories:")),
    ("how do I do barbell bench press", ("**Barbell Bench Press**", "Chest")),
    ("tell me about ful medames", ("**Ful Medames**",)),
]

print("=" * 72)
print("SIMULATION: saved profile is Intermediate, 4 days, gym equipment")
print("=" * 72)
ok = 0
for question, must in CASES:
    text, sources = engine.answer(question, profile, week, training)
    names = [source for source, _ in sources]
    lower = text.lower()
    failed = [needle for needle in must if needle.lower() not in lower]
    food_noise = ("Sweet Potatoes" in text or "Heel Touchers" in text) and "plan" in question.lower()
    status = "ok" if not failed and not food_noise else "FAIL"
    if status == "ok":
        ok += 1
    print(f"\nQ: {question}")
    print(f"STATUS: {status}")
    if failed:
        print(f"MISSING: {failed}")
    print("SOURCES:", ", ".join(names[:6]) or "(none)")
    print("ANSWER:")
    print("\n".join(text.splitlines()[:18]))
    if len(text.splitlines()) > 18:
        print("...")

print("\n" + "=" * 72)
print(f"RESULT: {ok}/{len(CASES)} questions answered from the tables")
print("=" * 72)
raise SystemExit(0 if ok == len(CASES) else 1)
