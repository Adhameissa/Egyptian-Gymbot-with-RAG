"""Checks for the profile planner. Run: py -3 test_engine.py"""
from src.engine import Engine
from src.smart import SmartEngine as Engine

engine = Engine()

def profile(**overrides):
    base = dict(sex="Male", age=25, weight=70, height=170, goal="Stay fit", activity="Mostly sitting",
                level="Beginner", days=3, diets=[], likes="", medical=False, equipment=["Bodyweight"])
    base.update(overrides)
    return base

def foods(week):
    return [item["Food"] for day in week for _, meal in day for item in meal]

def check(name, ok):
    print(("ok  " if ok else "FAIL") + " " + name)
    if not ok:
        raise SystemExit(1)

low = engine.targets(profile(days=2))
high = engine.targets(profile(days=6))
check("training days raise calories", high["kcal"] > low["kcal"])
build = engine.targets(profile(goal="Build muscle", days=4, activity="Somewhat active"))
medical = engine.targets(profile(goal="Build muscle", days=4, activity="Somewhat active", medical=True))
check("medical profile skips the surplus", medical["kcal"] < build["kcal"])
check("targets include carbs fat and fiber", all(build[k] > 0 for k in ("carbs", "fat", "fiber", "protein")))

home = engine.workouts(profile())
check("3-day plan is full body", home["split"] == "Full Body")
check("beginner goal uses the low-intensity row", home["intensity"] == "Low Intensity")
check("home equipment stays bodyweight", all(row["Equipment"] == "Bodyweight" for day in home["days"] for row in day["rows"]))
check("home days have exercises", all(day["rows"] for day in home["days"]))
check("weekly sets stay within the volume table", all(row["Sets"] <= row["Max"] for row in home["volume"]))

gym = ["Barbell", "Dumbbells", "Cable Machine", "Machine", "Pull-up Bar", "Bodyweight", "Bench", "Parallel Bars"]
advanced = engine.workouts(profile(level="Advanced", days=6, goal="Build muscle", equipment=gym))
loss = engine.workouts(profile(level="Advanced", days=6, goal="Lose weight", equipment=gym))
upper = engine.workouts(profile(level="Intermediate", days=4, goal="Build muscle", equipment=gym))
check("advanced 6-day plan uses Arnold", advanced["split"] == "Arnold Split")
check("4-day plan uses upper/lower", upper["split"] == "Upper Lower")
check("goal changes the rep range", advanced["reps"] != loss["reps"])
check("muscle-gain rest is shorter than fat-loss rest for advanced lifters", int(str(advanced["rest"]).split("-")[0]) <= int(str(loss["rest"]).split("-")[0]))
check("gym sets stay within the volume table", all(row["Sets"] <= row["Max"] for row in advanced["volume"]))
check("prescribed equipment is available", all(row["Equipment"] in gym for day in advanced["days"] for row in day["rows"]))

week = engine.meals(profile(likes="ful, chicken"))
check("week has 7 days and 4 meals", len(week) == 7 and all(len(day) == 4 for day in week))
day_kcal = sum(item["kcal"] for _, meal in week[0] for item in meal)
check("first day is near the calorie target", abs(day_kcal - low["kcal"]) / low["kcal"] < 0.2)
names = foods(week)
veg = engine.meals(profile(diets=["Vegetarian"]))
meat = engine._forbidden(["Vegetarian"])
check("vegetarian week has no meat tag", all(not (set(engine.food.loc[engine.food.food_name == name, "tags"].iloc[0]) & meat) for name in foods(veg)))
before = week[0][0][1][0]["Food"]
engine.swap(profile(likes="ful, chicken"), week, 0, 0, before)
check("swap replaces the chosen food", week[0][0][1][0]["Food"] != before)
shop = engine.shopping_list(week)
check("shopping list covers every food", {row["Food"] for row in shop} == set(foods(week)))

hits = engine.retrieve("how many calories in koshari")
check("food question hits the food index", any(source.startswith("Food") for source, _ in hits))
check("food question skips exercises", all(not source.startswith("Exercise") for source, _ in hits))
train_hits = engine.retrieve("bench press sets and rest")
check("training question hits exercises or the guides", any(source.startswith(("Exercise", "Intensity", "Split", "Plan")) for source, _ in train_hits))

for question in ("high intensity 4 days plan", "high intenity 4 days plan"):
    text, sources = engine.answer(question, profile(level="Intermediate", days=3, equipment=gym))
    names = [source for source, _ in sources]
    check(question + " uses the upper/lower split", "Upper Lower" in text and any(source.startswith("Split") for source in names))
    check(question + " uses the high intensity row", "High Intensity" in text and any("High Intensity" in source for source in names))
    check(question + " has four training days", text.count("**Day ") == 4)
    check(question + " does not answer with foods or sit-ups", "Sweet Potatoes" not in text and "Heel Touchers" not in text)
text, _ = engine.answer("calories in koshari")
check("koshari answer uses the plain food row", text.startswith("**Koshari**"))
text, _ = engine.answer("how do I do barbell bench press")
check("bench press answer uses the plain exercise row", text.startswith("**Barbell Bench Press**"))
text, _ = engine.answer("PHUL plan", profile(level="Intermediate", days=4, equipment=gym))
check("PHUL answer keeps the PHUL split name", "**PHUL**" in text)
print("all checks passed", "meals", len(foods(week)), "kcal", day_kcal)
