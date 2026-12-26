"""Profile plans from the CSVs, plus BM25 answers over food, exercises, and the Gym Book."""
import json, os, random, re
from functools import lru_cache
import pandas as pd
from rank_bm25 import BM25Okapi

tok = lambda s: re.findall(r"\w+", str(s).lower())
LEVELS = ["Beginner", "Intermediate", "Advanced"]
TAG_RX = {
    "meat": re.compile(r"chicken|meat|beef|lamb|fish|samak|kofta|kebda|liver|pigeon|hamam|shawarma|tuna|calamari|sayad|hawawshi|sausage|basterma|ringa|fesikh|mombar|mumbar|kaware|tarb|fattah|tilapia|goulash|rabbit|bolti|kebab", re.I),
    "dairy": re.compile(r"cheese|gebna|zabadi|yogurt|labneh|\bmilk\b|laban|cream|butter|ghee|bechamel|feta", re.I),
    "gluten": re.compile(r"pancake|bread|aish|pita|macaron|pasta|koshari|kushari|feteer|fiteer|freekeh|bulgur|burgul|couscous|sandwich|\bpane\b|goulash|semolina|flour|biscuit|hawawshi|fattah|wheat|toast", re.I),
    "egg": re.compile(r"egg(?!plant)|omelet|shakshouka|eggah|pancake", re.I),
    "nut": re.compile(r"\bnuts?\b|peanut|almond|sudani|dukkah|granola", re.I),
    "honey": re.compile(r"honey|\basal\b", re.I),
}
DIET_TAGS = {
    "Vegetarian": {"meat"},
    "Vegan": {"meat", "dairy", "egg", "honey"},
    "Dairy-free": {"dairy"},
    "Gluten-free": {"gluten"},
    "Egg-free": {"egg"},
    "Nut-free": {"nut"},
}
DIET = list(DIET_TAGS)
FOOD_Q = re.compile(r"food|meal|eat|calorie|protein|carb|fat|fiber|breakfast|lunch|dinner|snack|recipe|سعرات|أكل|طعام|فطار|غدا|عشا|بروتين", re.I)
TRAIN_Q = re.compile(r"exercise|workout|train|muscle|sets?|reps?|split|intens\w*|squat|bench|deadlift|press|row|curl|gym|plan|routine|تمرين|عضل|جيم|شدة", re.I)
PLAN_Q = re.compile(r"plan|routine|split|program|intens\w*|\bdays?\b|جدول|خطة", re.I)
BOOK_Q = re.compile(r"gym book|\bbook\b|progressive overload|warm.?up|cool.?down|breath\w*|technique|\bform\b|spotter|deload|weight training|lifting", re.I)
SPLIT_ALIASES = [
    ("Push Pull Legs", ("push pull legs", "push pull leg", "push-pull-legs", "push-pull-leg", "push/pull/legs", "push pull and legs", "ppl", "pushpulllegs")),
    ("Upper Lower", ("upper lower", "upper/lower", "upper-lower")),
    ("Upper Lower 2", ("upper lower 2", "upper lower three", "upper lower 3x")),
    ("Arnold Split", ("arnold split",)),
    ("Bro Split", ("bro split",)),
    ("Full Body", ("full body", "fullbody")),
    ("Full Body 2", ("full body 2", "full body four")),
    ("PHUL", ("phul",)),
    ("PHAT", ("phat",)),
    ("5 Day Split", ("5 day split", "five day split")),
]
INTENSITY_ALIASES = [
    ("Very High Intensity", ("very high intensity", "very high")),
    ("High Intensity", ("high intensity", "high inten")),
    ("Moderate Intensity", ("moderate intensity", "medium intensity", "moderate")),
    ("Low Intensity", ("low intensity", "low inten")),
    ("Circuit Training", ("circuit training", "circuit")),
    ("HIIT Style", ("hiit style", "hiit")),
]
GYM_DEFAULT = ["Barbell", "Dumbbells", "Cable Machine", "Machine", "Pull-up Bar", "Bodyweight", "Bench", "Parallel Bars"]
MEAL_SPECS = [(.25, ["breakfast", "carb", "veg"]), (.35, ["main", "carb", "veg"]), (.25, ["main", "carb", "veg"]), (.15, ["fruit", "snack"])]
MEAL_TITLES = ["Breakfast · الفطور", "Lunch · الغداء", "Dinner · العشاء", "Snack · سناك"]
QTY = {
    "breakfast": [.5, .75, 1, 1.25, 1.5],
    "main": [.5, .75, 1, 1.25, 1.5, 1.75],
    "carb": [.25, .5, .75, 1, 1.25, 1.5, 1.75, 2, 2.5],
    "veg": [.5, 1, 1.5],
    "fruit": [1, 2],
    "snack": [.25, .5, .75, 1, 1.25, 1.5, 2],
}


def _band(text):
    nums = [int(n) for n in re.findall(r"\d+", str(text))]
    if not nums:
        return (0, 0)
    return (nums[0], nums[-1])


def _tags(name, description):
    text = f"{name} {description}"
    return frozenset(tag for tag, rx in TAG_RX.items() if rx.search(text))


class Index:
    def __init__(self, texts):
        self.bm = BM25Okapi([tok(t) or ["empty"] for t in texts]) if texts else None

    def scores(self, q):
        if self.bm is None:
            return []
        return self.bm.get_scores(tok(q) or ["empty"])


class Engine:
    def __init__(self, data="data"):
        self.data = data
        food = pd.concat([self._csv(n) for n in ("food_web.csv", "food.csv", "food_extra.csv")], ignore_index=True)
        for col in ("calories", "protein_g", "carbs_g", "fat_g", "fiber_g"):
            food[col] = pd.to_numeric(food[col], errors="coerce").fillna(0)
        food["food_name"] = food["food_name"].astype(str).str.strip()
        food["category"] = food["category"].fillna("").astype(str)
        food["description"] = food["description"].fillna("").astype(str)
        food["serving_size"] = food["serving_size"].fillna("1 serving").astype(str)
        food = food.drop_duplicates("food_name").reset_index(drop=True)
        food["tags"] = [_tags(n, d) for n, d in zip(food.food_name, food.description)]
        self.food = food

        frames = [self._csv(n) for n in ("exercises.csv", "exercises_extra.csv", "exercises_web.csv")]
        ex = pd.concat(frames, ignore_index=True)
        ex["exercise_name"] = ex["exercise_name"].astype(str).str.strip()
        ex["equipment"] = ex["equipment"].fillna("Bodyweight").astype(str).str.strip().replace({"Dumbbell": "Dumbbells"})
        ex["muscle_group"] = ex["muscle_group"].fillna("").astype(str).str.strip()
        ex["difficulty"] = ex["difficulty"].fillna("Beginner").astype(str).str.strip()
        ex["exercise_type"] = ex.get("exercise_type", pd.Series(dtype=str)).fillna("Compound").astype(str)
        ex["instructions"] = ex.get("instructions", pd.Series(dtype=str)).fillna("").astype(str)
        ex = ex.drop_duplicates("exercise_name").reset_index(drop=True)
        self.ex = ex
        self.equipment_options = sorted(ex.equipment.dropna().unique())

        self.splits = self._csv("workout_splits.csv")
        self.plan_days = self._csv("workout_plan_days.csv")
        self.intensity = self._csv("intensity_guidelines.csv")
        self.volume = self._csv("muscle_group_volume.csv")
        self.frequency = self._csv("training_frequency.csv")
        self.food_glossary = self._csv("food_glossary.csv")
        self.planner_exercises = self._csv("planner_exercises.csv")
        self._names_by_len = sorted(ex.exercise_name.tolist(), key=len, reverse=True)

        self.food_docs = self._food_docs()
        self.ex_docs = self._exercise_docs()
        self.guide_docs = self._guide_docs()
        self.book_docs = self._book_docs()
        self.food_ix = Index([t for _, t in self.food_docs])
        self.ex_ix = Index([t for _, t in self.ex_docs])
        self.guide_ix = Index([t for _, t in self.guide_docs])
        self.book_ix = Index([t for _, t in self.book_docs])

    def _csv(self, name):
        return pd.read_csv(os.path.join(self.data, name)).fillna("")

    def _food_docs(self):
        docs = []
        for row in self.food.to_dict("records"):
            tags = ",".join(sorted(row["tags"]))
            text = (
                f"{row['food_name']} {row['category']} {row['description']} tags:{tags} "
                f"calories:{row['calories']} protein:{row['protein_g']} carbs:{row['carbs_g']} "
                f"fat:{row['fat_g']} fiber:{row['fiber_g']} serving:{row['serving_size']}"
            )
            docs.append((f"Food · {row['food_name']}", text))
        recipes = self._csv("recipes.csv")
        for row in recipes.to_dict("records"):
            docs.append((f"Recipe · {row['recipe']}", f"{row['recipe']} {row['steps']}"))
        return docs

    def _exercise_docs(self):
        docs = []
        for row in self.ex.to_dict("records"):
            text = " ".join(str(row.get(k, "")) for k in (
                "exercise_name", "muscle_group", "equipment", "difficulty", "exercise_type", "reps_range", "instructions"))
            docs.append((f"Exercise · {row['exercise_name']}", text))
        return docs

    def _guide_docs(self):
        docs = []
        for label, frame in (
            ("Split", self.splits), ("Plan day", self.plan_days), ("Intensity", self.intensity),
            ("Volume", self.volume), ("Frequency", self.frequency),
        ):
            for i, row in enumerate(frame.to_dict("records"), 1):
                text = "; ".join(f"{k}: {v}" for k, v in row.items() if v != "")
                title = row.get("workout_split") or row.get("workout_plan_day") or row.get("intensity_guideline") or row.get("muscle_group") or row.get("training_frequency") or i
                docs.append((f"{label} · {title}", text))
        return docs

    def _book_docs(self):
        docs = []
        try:
            from PyPDF2 import PdfReader
            for n, page in enumerate(PdfReader(os.path.join(self.data, "Gym Book.pdf")).pages, 1):
                text = " ".join((page.extract_text() or "").split())
                docs += [(f"Gym Book p.{n}", text[i:i + 900]) for i in range(0, len(text), 750) if text[i:i + 900]]
        except Exception as exc:
            print("Gym Book not indexed:", exc)
        return docs

    def _top(self, index, docs, query, n):
        scores = index.scores(query)
        if len(scores) == 0:
            return []
        found = []
        for i in scores.argsort()[::-1]:
            if scores[i] <= 0:
                break
            found.append(docs[int(i)])
            if len(found) >= n:
                break
        return found

    def retrieve(self, query, k=6):
        foodish, trainish = bool(FOOD_Q.search(query)), bool(TRAIN_Q.search(query))
        planish = bool(PLAN_Q.search(query)) and not foodish
        bookish = bool(BOOK_Q.search(query))
        if foodish and not trainish:
            buckets = ((self.food_ix, self.food_docs, 4), (self.book_ix, self.book_docs, 2))
        elif bookish and not planish:
            buckets = ((self.book_ix, self.book_docs, 4), (self.ex_ix, self.ex_docs, 1), (self.guide_ix, self.guide_docs, 1))
        elif planish:
            buckets = ((self.guide_ix, self.guide_docs, 4), (self.ex_ix, self.ex_docs, 2), (self.book_ix, self.book_docs, 1))
        elif trainish and not foodish:
            buckets = ((self.ex_ix, self.ex_docs, 4), (self.guide_ix, self.guide_docs, 2), (self.book_ix, self.book_docs, 2))
        else:
            buckets = (
                (self.food_ix, self.food_docs, 3), (self.ex_ix, self.ex_docs, 3),
                (self.guide_ix, self.guide_docs, 2), (self.book_ix, self.book_docs, 2),
            )
        hits = []
        for index, docs, n in buckets:
            for hit in self._top(index, docs, query, n):
                if hit not in hits:
                    hits.append(hit)
        return hits[:k]

    def targets(self, p):
        bmr = 10 * p["weight"] + 6.25 * p["height"] - 5 * p["age"] + (5 if p["sex"] == "Male" else -161)
        neat = {"Mostly sitting": 1.2, "Somewhat active": 1.35, "Very active": 1.5}[p["activity"]]
        tdee = bmr * min(neat + 0.04 * p["days"], 1.9)
        bmi = p["weight"] / (p["height"] / 100) ** 2
        notes, kcal, goal = [], tdee, p["goal"]
        if p["age"] < 18 or p["medical"]:
            notes.append("No calorie deficit or surplus applied. Please plan changes with a doctor or dietitian.")
        elif goal == "Lose weight":
            if bmi < 18.5:
                notes.append("Your BMI is already low, so no deficit was applied.")
            else:
                kcal = max(tdee - min(500, tdee * .2), bmr, 1500 if p["sex"] == "Male" else 1200)
        elif goal == "Build muscle":
            kcal = tdee + min(300, tdee * .1)
        ref = min(p["weight"], 25 * (p["height"] / 100) ** 2)
        protein = ref * (1.2 if p["age"] < 18 or p["medical"] else 1.6 if goal != "Stay fit" else 1.3)
        protein, kcal = round(protein), round(kcal)
        fat = max(round(0.8 * ref), round(0.25 * kcal / 9))
        if protein * 4 + fat * 9 > kcal * 0.9:
            fat = max(round(0.6 * ref), round(0.2 * kcal / 9))
        carbs = max(0, round((kcal - protein * 4 - fat * 9) / 4))
        fiber = max(20, round(14 * kcal / 1000))
        return {"bmr": round(bmr), "tdee": round(tdee), "kcal": kcal, "protein": protein,
                "fat": fat, "carbs": carbs, "fiber": fiber, "notes": notes}

    def _forbidden(self, diets):
        blocked = set()
        for diet in diets:
            blocked |= DIET_TAGS[diet]
        return blocked

    def _pool(self, role, diets):
        food, name, cat = self.food, self.food.food_name, self.food.category
        has = lambda rx: name.str.contains(rx, case=False, regex=True)
        dense = food.protein_g * 4 / food.calories.clip(lower=1) >= .15
        cultural = has(r"koshari|kushari|molokhia|ful |^ful|falafel|taameya|fava|lentil|bean")
        mask = {
            "breakfast": cat.isin(["Breakfast", "Dairy"]) & (food.protein_g >= 7),
            "main": ((cat.eq("Main Dish") & (food.protein_g >= 8) & (dense | cultural))
                     | has(r"cooked (?:lentils|chickpeas)|tuna|chicken breast")),
            "carb": cat.isin(["Staple", "Bread"]) & ~has(r"oil|ghee|sugar|flour|semolina|dry|crumbs|pastry|pudding|fried|^(?:yellow|brown) lentils|^white beans|^chickpeas"),
            "veg": has(r"salad|cucumber|tomato \(|spinach \(|vegetable soup") & ~has(r"fesikh|potato|chicken|tahini"),
            "fruit": has(r"^(?:banana|apple|orange|dates)$"),
            "snack": cat.isin(["Snack", "Dairy"]) & ~has(r"chips|biscuit|molasses"),
        }[role]
        blocked = self._forbidden(diets)
        if blocked:
            mask &= ~food.tags.map(lambda tags: bool(set(tags) & blocked))
        picked = food[mask]
        macros = [pd.to_numeric(picked[k], errors="coerce").fillna(0) for k in ("protein_g", "carbs_g", "fat_g")]
        plausible = ((4 * macros[0] + 4 * macros[1] + 9 * macros[2] - picked.calories).abs() <= picked.calories * .3) | (picked.calories < 60)
        return picked[plausible].to_dict("records")

    @lru_cache(maxsize=32)
    def _pools(self, diets):
        # Cache each immutable diet key independently across Streamlit sessions.
        return {role: self._pool(role, diets) for role in QTY}

    def _seed(self, p, extra=""):
        goal = self.targets(p)
        return json.dumps({"kcal": goal["kcal"], "protein": goal["protein"], "diets": sorted(p["diets"]),
                           "likes": p.get("likes", ""), "extra": extra}, sort_keys=True)

    def meals(self, p, days=7):
        goal, rng, used = self.targets(p), random.Random(self._seed(p)), {}
        pools = self._pools(tuple(p["diets"]))
        return [self._best_day(p, goal, rng, used, pools) for _ in range(days)]

    def shuffle_day(self, p, week, index, nonce):
        goal = self.targets(p)
        used = {}
        for i, day in enumerate(week):
            if i == index:
                continue
            for _, items in day:
                for item in items:
                    used[item["Food"]] = used.get(item["Food"], 0) + 1
        rng = random.Random(self._seed(p, f"shuffle-{index}-{nonce}"))
        week[index] = self._best_day(p, goal, rng, used, self._pools(tuple(p["diets"])))

    def swap(self, p, week, day_i, meal_i, food_name):
        pools = self._pools(tuple(p["diets"]))
        items = week[day_i][meal_i][1]
        current = next(item for item in items if item["Food"] == food_name)
        on_day = {item["Food"] for _, meal in week[day_i] for item in meal}
        options = [row for row in pools[current["Role"]] if row["food_name"] not in on_day]
        if not options:
            options = [row for row in pools[current["Role"]] if row["food_name"] != food_name]
        if not options:
            return
        options.sort(key=lambda row: row["food_name"])
        liked = tok(p.get("likes", ""))
        liked_opts = [row for row in options if any(word in row["food_name"].lower() for word in liked)]
        if liked_opts and not any(word in food_name.lower() for word in liked):
            choice = liked_opts[0]
        else:
            after = [row for row in options if row["food_name"] > food_name]
            choice = (after or options)[0]
        target_kcal = max(current["kcal"], 1)
        qty = min(QTY[current["Role"]], key=lambda q: abs(choice["calories"] * q - target_kcal))
        items[items.index(current)] = self._line(choice, qty, current["Role"])

    def _line(self, row, qty, role):
        return {
            "Food": row["food_name"], "Servings": qty, "Serving size": row["serving_size"],
            "kcal": round(row["calories"] * qty), "Protein g": round(row["protein_g"] * qty, 1),
            "Carbs g": round(row["carbs_g"] * qty, 1), "Fat g": round(row["fat_g"] * qty, 1),
            "Fiber g": round(row["fiber_g"] * qty, 1), "Role": role,
        }

    def _best_day(self, p, goal, rng, used, pools):
        liked = tok(p.get("likes", ""))
        best = None
        for _ in range(90):
            items = []
            for meal_i, (_, roles) in enumerate(MEAL_SPECS):
                for role in roles:
                    if not pools[role]:
                        continue
                    if role == "carb" and items and re.search(r"rice|biryani|koshari|kushari|mujaddara|macaron|sandwich|maqluba|fatt|freekeh|hawawshi|bread|pancake|feteer|pie|plate", items[-1][1]["food_name"], re.I):
                        continue
                    weights = [1 + 3 * sum(word in row["food_name"].lower() for word in liked) for row in pools[role]]
                    items.append([meal_i, rng.choices(pools[role], weights=weights, k=1)[0], 1, role])
            if not items:
                continue
            for _ in range(4):
                for item in items:
                    item[2] = min(QTY[item[3]], key=lambda q, item=item: self._assign(item, q, items, goal))
            names = [item[1]["food_name"] for item in items]
            total = (self._day_score(items, goal)
                     + .05 * sum(used.get(name, 0) for name in names)
                     + .2 * (len(names) - len(set(names)))
                     - .03 * sum(word in name.lower() for name in names for word in liked))
            if best is None or total < best[0]:
                best = (total, [(a, b, c, d) for a, b, c, d in items])
        if best is None:
            return [(title, []) for title in MEAL_TITLES]
        for item in best[1]:
            used[item[1]["food_name"]] = used.get(item[1]["food_name"], 0) + 1
        return [(MEAL_TITLES[meal], [self._line(row, qty, role) for i, row, qty, role in best[1] if i == meal]) for meal in range(4)]

    def _assign(self, item, qty, items, goal):
        previous = item[2]
        item[2] = qty
        score = self._day_score(items, goal)
        item[2] = previous
        return score

    def _day_score(self, items, goal):
        meal_kcal, protein, fat, fiber, total = [0, 0, 0, 0], 0, 0, 0, 0
        for meal, row, qty, _ in items:
            meal_kcal[meal] += row["calories"] * qty
            protein += row["protein_g"] * qty
            fat += row["fat_g"] * qty
            fiber += row["fiber_g"] * qty
            total += row["calories"] * qty
        kcal = goal["kcal"]
        return (40 * (total / kcal - 1) ** 2
                + 6 * max(0, 1 - protein / goal["protein"]) ** 2
                + 3 * max(0, 1 - fat / max(goal["fat"], 1)) ** 2
                + 2 * max(0, 1 - fiber / max(goal["fiber"], 1)) ** 2
                + sum((meal_kcal[i] / kcal - MEAL_SPECS[i][0]) ** 2 for i in range(4)))

    def workouts(self, p, intensity=None, split=None):
        split = split or self._choose_split(p["days"], p["level"])
        guide = self._named_intensity(intensity) if intensity else self._intensity_row(p["level"], p["goal"])
        if intensity:
            sets, rest, reps = self._explicit_prescription(guide)
        else:
            sets = self._sets_for(guide, p["level"], p["goal"])
            rest = self._rest_for(guide, p["level"], p["goal"])
            reps = self._reps_for(guide, p["goal"])
        tempo = str(guide.get("tempo", ""))
        template_name = {
            "PHUL": "Upper Lower", "Upper Lower 2": "Upper Lower",
            "PHAT": "Bro Split", "5 Day Split": "Bro Split", "Full Body 2": "Full Body",
        }.get(split, split)
        templates = self.plan_days[self.plan_days.split_name.astype(str) == template_name].copy()
        templates["_day"] = pd.to_numeric(templates["day_number"], errors="coerce").fillna(0)
        templates = templates.sort_values("_day")
        allowed = self._allowed(p)
        if template_name != split:
            meta_note = f"{split} uses the {template_name} day template from the plan table because no dedicated day rows exist yet."
        else:
            meta_note = None
        used = {}
        days = []
        for _, template in templates.head(p["days"]).iterrows():
            days.append(self._day_from_template(template, allowed, used, sets, reps, rest, tempo))
        while len(days) < p["days"]:
            days.append(self._extra_day(days, allowed, used, sets, reps, rest, tempo, len(days) + 1))
        self._fit_volume(days, p["level"], sets, allowed, used, reps, rest, tempo)
        volume = self._volume_report(days, p["level"])
        meta = self.splits[self.splits.workout_split.astype(str) == split]
        focus = str(meta.iloc[0]["description"]) if len(meta) else split
        notes = [focus]
        if meta_note:
            notes.append(meta_note)
        if p["days"] >= 6 and p["level"] == "Beginner":
            notes.append("Six training days is a lot while the movements are still new. Keep the load easy and take a rest day if a muscle is still sore.")
        if p["days"] == 2:
            notes.append("Two sessions cover the whole body. Weekly set targets for every muscle need more days.")
        if intensity and "advanced" in str(guide.get("intensity_level", "")).lower() and p["level"] != "Advanced":
            notes.append("This intensity row is marked for advanced lifters. The exercises still match your level and equipment.")
        short = [row["Muscle"] for row in volume if row["Sets"] < row["Min"]]
        if short and p["days"] > 2:
            notes.append("Still under the weekly set target for " + ", ".join(short) + ". Sessions stay short enough to recover; add work there if you feel fine.")
        description = str(guide.get("description", "")).strip()
        if description:
            notes.append(description)
        freq = self._frequency_row(p["days"])
        if freq is not None:
            notes.append(f"Frequency table for {int(p['days'])} days: {freq['recommended_splits']}. {freq['recovery_needs']}. {freq['training_focus']}")
        notes.append("When the top of the rep range feels steady, add a little load or one rep. Warm up 5–10 minutes and stop for pain, chest discomfort, or dizziness.")
        return {
            "split": split, "intensity": str(guide.get("intensity_guideline", "")),
            "style": str(guide.get("training_style", "")), "tempo": tempo, "reps": reps,
            "rest": str(guide.get("rest_between_sets", rest)), "sets": sets,
            "notes": notes, "days": days, "volume": volume,
        }

    def _frequency_row(self, days):
        nums = pd.to_numeric(self.frequency.days_per_week, errors="coerce")
        hit = self.frequency[nums == int(days)]
        if hit.empty:
            return None
        return hit.iloc[0]

    def _choose_split(self, days, level):
        if days <= 3:
            return "Full Body"
        if days == 4 or (days == 5 and level == "Beginner"):
            return "Upper Lower"
        if days == 5:
            return "Bro Split"
        if level == "Advanced":
            return "Arnold Split"
        return "Push Pull Legs"

    def _named_intensity(self, name):
        label = str(name).strip().lower()
        table = self.intensity.copy()
        table["_name"] = table.intensity_guideline.astype(str).str.lower()
        hit = table[table["_name"] == label]
        if hit.empty:
            hit = table[table["_name"].str.contains(label, na=False)]
        return (hit.iloc[0] if len(hit) else self.intensity.iloc[0]).to_dict()

    def _explicit_prescription(self, guide):
        set_low, set_high = _band(guide.get("sets_range", "3"))
        rest_low, rest_high = _band(guide.get("rest_between_sets", "90"))
        name = str(guide.get("intensity_guideline", ""))
        if name.startswith("Low"):
            sets, rest = set_low or 3, rest_high or rest_low or 90
        elif name.startswith("Moderate"):
            sets, rest = set_low or 3, rest_low or rest_high or 60
        else:
            sets, rest = min(set_high or set_low or 4, 6), rest_low or rest_high or 45
        return sets, rest, str(guide.get("reps_range", "8-12"))

    def _intensity_row(self, level, goal):
        if level == "Beginner":
            name = "Low Intensity"
        elif level == "Advanced" and goal in {"Build muscle", "Lose weight"}:
            name = "High Intensity"
        else:
            name = "Moderate Intensity"
        hit = self.intensity[self.intensity.intensity_guideline.astype(str) == name]
        return (hit.iloc[0] if len(hit) else self.intensity.iloc[0]).to_dict()

    def _sets_for(self, guide, level, goal):
        low, high = _band(guide.get("sets_range", "3"))
        high = high or low or 3
        low = low or high
        if level == "Beginner" or goal != "Build muscle":
            return min(low, 3)
        return min(high, 5)

    def _rest_for(self, guide, level, goal):
        low, high = _band(guide.get("rest_between_sets", "90"))
        if level == "Beginner" or goal == "Stay fit":
            return high or low or 90
        return low or high or 60

    def _reps_for(self, guide, goal):
        reps = str(guide.get("reps_range", "8-12"))
        if goal == "Lose weight":
            return {"8-12": "10-15", "6-10": "8-12", "4-8": "8-12"}.get(reps, reps)
        return reps

    def _allowed(self, p):
        rank = LEVELS.index(p["level"])
        equipment = set(p["equipment"])
        rows = self.ex[self.ex.equipment.isin(equipment) & self.ex.difficulty.isin(LEVELS[:rank + 1])]
        return rows

    def _parse_names(self, text):
        found, pos = [], 0
        raw = str(text)
        while pos < len(raw):
            chunk = raw[pos:].lstrip()
            pos += len(raw[pos:]) - len(chunk)
            hit = next((name for name in self._names_by_len if chunk.lower().startswith(name.lower())), None)
            if hit:
                found.append(hit)
                pos += len(hit)
            else:
                pos += 1
        return found

    def _day_from_template(self, template, allowed, used, sets, reps, rest, tempo):
        rows, today = [], set()
        for name in self._parse_names(template.get("exercises", "")):
            row = self._resolve(name, allowed, today, used)
            if row is None:
                continue
            rows.append(self._workout_row(row, sets, reps, rest, tempo))
            today.add(row.exercise_name)
            used[row.exercise_name] = used.get(row.exercise_name, 0) + 1
        title = f"Day {int(template.get('_day') or template.get('day_number') or 1)} · {template.get('focus', '')}".strip()
        return {"title": title, "rows": rows}

    def _resolve(self, name, allowed, today, used):
        hit = self.ex[self.ex.exercise_name == name]
        if hit.empty:
            return None
        row = hit.iloc[0]
        match = allowed[allowed.exercise_name == name]
        if len(match) and name not in today:
            return match.iloc[0]
        return self._substitute(row.muscle_group, row.exercise_type, allowed, today, used, name)

    def _substitute(self, muscle, kind, allowed, today, used, name):
        pool = allowed[(allowed.muscle_group == muscle) & ~allowed.exercise_name.isin(today)]
        if pool.empty:
            return None
        tokens = set(tok(name))

        def rank(row):
            overlap = len(tokens & set(tok(row.exercise_name)))
            return (used.get(row.exercise_name, 0), row.exercise_type != kind, -overlap, row.exercise_type != "Compound", row.exercise_name)

        return pool.loc[min(pool.index, key=lambda i: rank(pool.loc[i]))]

    def _workout_row(self, row, sets, reps, rest, tempo):
        return {
            "Exercise": row.exercise_name, "Muscle": row.muscle_group, "Equipment": row.equipment,
            "Sets": int(sets), "Reps": reps, "Rest s": int(rest), "Tempo": tempo,
            "Type": row.exercise_type or "Compound", "How": row.instructions,
        }

    def _extra_day(self, days, allowed, used, sets, reps, rest, tempo, number):
        counts = self._set_counts(days)
        muscles = sorted({"Chest", "Back", "Legs", "Shoulders", "Arms", "Core"}, key=lambda m: counts.get(m, 0))
        rows, today = [], set()
        for muscle in muscles:
            if len(rows) >= 5:
                break
            row = self._substitute(muscle, "Compound", allowed, today, used, muscle)
            if row is None:
                continue
            rows.append(self._workout_row(row, sets, reps, rest, tempo))
            today.add(row.exercise_name)
            used[row.exercise_name] = used.get(row.exercise_name, 0) + 1
        return {"title": f"Day {number} · Extra practice", "rows": rows}

    def _set_counts(self, days):
        counts = {}
        for day in days:
            for row in day["rows"]:
                counts[row["Muscle"]] = counts.get(row["Muscle"], 0) + row["Sets"]
        return counts

    def _day_focus_muscles(self, title):
        focus = str(title).split("·", 1)[-1].lower()
        all_muscles = {"Chest", "Back", "Legs", "Shoulders", "Arms", "Core"}
        if "total body" in focus or "full body" in focus or "extra practice" in focus:
            return all_muscles
        if "upper body" in focus:
            return {"Chest", "Back", "Shoulders", "Arms"}
        if "lower body" in focus:
            return {"Legs", "Core"}

        muscles = set()
        if "push" in focus:
            muscles.update({"Chest", "Shoulders", "Arms"})
        if "pull" in focus:
            muscles.update({"Back", "Arms"})
        for word, muscle in (("chest", "Chest"), ("back", "Back"), ("shoulder", "Shoulders"),
                             ("arm", "Arms"), ("leg", "Legs"), ("core", "Core"), ("abs", "Core")):
            if word in focus:
                muscles.add(muscle)
        if "leg" in focus:
            muscles.add("Core")
        return muscles or all_muscles

    def _volume_targets(self, level):
        column = {"Beginner": "sets_per_week_beginner", "Intermediate": "sets_per_week_intermediate", "Advanced": "sets_per_week_advanced"}[level]
        targets = {}
        for row in self.volume.to_dict("records"):
            low, high = _band(row.get(column, ""))
            targets[row["muscle_group"]] = {"min": low, "max": high or low, "label": str(row.get(column, ""))}
        return targets

    def _fit_volume(self, days, level, sets, allowed, used, reps, rest, tempo):
        targets = self._volume_targets(level)

        def counts():
            return self._set_counts(days)

        for muscle, band in targets.items():
            guard = 0
            while counts().get(muscle, 0) > band["max"] and guard < 40:
                guard += 1
                spots = [(di, ri, row) for di, day in enumerate(days) for ri, row in enumerate(day["rows"]) if row["Muscle"] == muscle]
                if not spots:
                    break
                isolations = [spot for spot in spots if spot[2]["Type"] != "Compound"]
                di, ri, row = (isolations or spots)[-1]
                if row["Sets"] > 2 and not isolations:
                    row["Sets"] -= 1
                elif len(days[di]["rows"]) > 1:
                    days[di]["rows"].pop(ri)
                else:
                    row["Sets"] = min(row["Sets"], band["max"])
                    break

        for muscle, band in targets.items():
            guard = 0
            while counts().get(muscle, 0) + sets <= band["max"] and counts().get(muscle, 0) < band["min"] and guard < 8:
                guard += 1
                hosts = [(di, day) for di, day in enumerate(days)
                         if len(day["rows"]) < 6 and muscle in self._day_focus_muscles(day["title"])]
                if not hosts:
                    break
                hosts.sort(key=lambda pair: (not any(r["Muscle"] == muscle for r in pair[1]["rows"]), len(pair[1]["rows"])))
                di, day = hosts[0]
                today = {r["Exercise"] for r in day["rows"]}
                row = self._substitute(muscle, "Compound", allowed, today, used, muscle)
                if row is None:
                    break
                day["rows"].append(self._workout_row(row, sets, reps, rest, tempo))
                used[row.exercise_name] = used.get(row.exercise_name, 0) + 1

    def _volume_report(self, days, level):
        counts = self._set_counts(days)
        report = []
        for muscle, band in self._volume_targets(level).items():
            report.append({"Muscle": muscle, "Sets": counts.get(muscle, 0), "Target": band["label"], "Min": band["min"], "Max": band["max"]})
        return report

    def shopping_list(self, week):
        grouped = {}
        for day in week:
            for _, items in day:
                for item in items:
                    key = (item["Food"], item["Serving size"])
                    bucket = grouped.setdefault(key, {"Food": item["Food"], "Serving size": item["Serving size"], "Servings": 0, "kcal": 0, "Protein g": 0, "Carbs g": 0, "Fat g": 0, "Fiber g": 0})
                    bucket["Servings"] += item["Servings"]
                    for col in ("kcal", "Protein g", "Carbs g", "Fat g", "Fiber g"):
                        bucket[col] += item[col]
        rows = list(grouped.values())
        for row in rows:
            row["Servings"] = round(row["Servings"], 2)
            row["Protein g"] = round(row["Protein g"], 1)
            row["Carbs g"] = round(row["Carbs g"], 1)
            row["Fat g"] = round(row["Fat g"], 1)
            row["Fiber g"] = round(row["Fiber g"], 1)
        return sorted(rows, key=lambda row: row["Food"])

    def plan_brief(self, p, week, training):
        goal = self.targets(p)
        lines = [
            f"Profile: {p['sex']}, {p['age']}y, {p['weight']}kg, {p['height']}cm, goal {p['goal']}, {p['activity']}, {p['level']}, {p['days']} training days.",
            f"Equipment: {', '.join(p['equipment'])}. Restrictions: {', '.join(p['diets']) or 'none'}.",
            f"Targets: {goal['kcal']} kcal, {goal['protein']}g protein, {goal['carbs']}g carbs, {goal['fat']}g fat, {goal['fiber']}g fiber.",
        ]
        if week:
            for i, day in enumerate(week, 1):
                names = [item["Food"] for _, items in day for item in items]
                lines.append(f"Meals day {i}: {', '.join(names)}")
        if training:
            lines.append(f"Training split: {training['split']} · {training['intensity']} · {training['reps']} reps · rest {training['rest']}s.")
            for day in training["days"]:
                moves = [f"{row['Exercise']} {row['Sets']}x{row['Reps']}" for row in day["rows"]]
                lines.append(f"{day['title']}: {', '.join(moves)}")
        return "\n".join(lines)

    def _normalize_question(self, query):
        text = str(query).lower().replace("-", " ")
        text = re.sub(r"intens\w+|intenity|intinsity|intesity", "intensity", text)
        return re.sub(r"\s+", " ", text).strip()

    def _match_alias(self, text, aliases):
        for name, keys in aliases:
            if any(re.search(rf"\b{re.escape(key)}\b", text) for key in keys):
                return name
        return None

    def _parse_training_ask(self, query):
        text = self._normalize_question(query)
        foodish = bool(FOOD_Q.search(text))
        split = self._match_alias(text, SPLIT_ALIASES)
        intensity = self._match_alias(text, INTENSITY_ALIASES)
        wants_plan = bool(re.search(r"plan|routine|split|program|جدول|خطة", text)) or bool(split)
        day_match = re.search(r"\b([2-6])\s*days?\b|\b([2-6])\b(?=\s*(?:day|days|يوم))", text)
        if not day_match:
            day_match = re.search(r"(?:days?|يوم)\s*([2-6])\b", text)
        days = None
        if day_match:
            days = int(next(g for g in day_match.groups() if g))
        # Bare intensity questions belong to the intensity table, not a full plan.
        if not (wants_plan or days or split):
            return None
        if foodish and not (wants_plan or days or split):
            return None
        return {
            "days": days, "intensity": intensity, "split": split,
            "saved": bool(re.search(r"\bmy plan\b|current plan", text)),
        }

    def _training_reply(self, query, profile, training):
        asked = self._parse_training_ask(query)
        if not asked:
            return None
        if asked["saved"] and training and not asked["intensity"] and not asked["days"] and not asked["split"]:
            return self._format_training(training, "This is the plan saved from your profile."), [
                (f"Split · {training['split']}", training["intensity"]),
                (f"Intensity · {training['intensity']}", training["style"]),
            ]
        person = dict(profile or {
            "sex": "Male", "age": 25, "weight": 70, "height": 170, "goal": "Build muscle",
            "activity": "Somewhat active", "level": "Intermediate", "days": 4, "diets": [],
            "likes": "", "medical": False, "equipment": list(GYM_DEFAULT),
        })
        split = asked["split"]
        if asked["days"]:
            person["days"] = asked["days"]
        elif split:
            row = self.splits[self.splits.workout_split.astype(str) == split]
            if len(row):
                person["days"] = int(row.iloc[0]["days_per_week"])
        plan = self.workouts(person, intensity=asked["intensity"], split=split)
        intro = "Built from the split, intensity, frequency, and volume tables"
        if asked["intensity"]:
            intro += f" for {asked['intensity'].lower()}"
        if asked["days"]:
            intro += f", {asked['days']} days"
        elif split:
            intro += f" using {split}"
        intro += "."
        hits = [
            (f"Split · {plan['split']}", plan["notes"][0] if plan["notes"] else plan["split"]),
            (f"Intensity · {plan['intensity']}", f"{plan['style']}; {plan['reps']} reps; rest {plan['rest']}s; tempo {plan['tempo']}"),
            (f"Frequency · {person['days']} Days", str(self._frequency_row(person["days"])["recommended_splits"]) if self._frequency_row(person["days"]) is not None else ""),
        ]
        return self._format_training(plan, intro), hits

    def _format_training(self, plan, intro):
        lines = [
            intro,
            "",
            f"**{plan['split']}** · {plan['intensity']} · {plan['style']}",
            f"{plan['sets']} sets · {plan['reps']} reps · rest {plan['rest']} s · tempo {plan['tempo']}",
            "",
        ]
        lines.extend(plan["notes"])
        lines.append("")
        lines.append("Weekly sets vs volume table:")
        for row in plan["volume"]:
            lines.append(f"- {row['Muscle']}: {row['Sets']} sets (target {row['Target']})")
        lines.append("")
        for day in plan["days"]:
            lines.append(f"**{day['title']}**")
            if not day["rows"]:
                lines.append("- No exercise matches this equipment and level.")
            for row in day["rows"]:
                lines.append(f"- {row['Exercise']} ({row['Muscle']}, {row['Equipment']}): {row['Sets']} × {row['Reps']}, rest {row['Rest s']}s")
            lines.append("")
        return "\n".join(lines).strip()

    def _best_name(self, cleaned, names):
        exact = [name for name in names if name.lower() == cleaned]
        if exact:
            return sorted(exact, key=len)[0]
        starts = [name for name in names if name.lower().startswith(cleaned) or cleaned.startswith(name.lower())]
        if starts:
            return sorted(starts, key=lambda name: (abs(len(name) - len(cleaned)), len(name)))[0]
        tokens = [t for t in cleaned.split() if len(t) > 2]
        if not tokens:
            return None
        scored = []
        for name in names:
            low = name.lower()
            if all(token in low for token in tokens):
                scored.append((len(tokens) / max(len(low.split()), 1), abs(len(name) - len(cleaned)), len(name), name))
        if not scored:
            return None
        scored.sort(key=lambda item: (-item[0], item[1], item[2]))
        return scored[0][3]

    def _exact_food(self, query):
        text = self._normalize_question(query)
        cleaned = re.sub(r"^(?:what(?: is|'s|s)?|tell me about|give me|show me)\s+", "", text)
        cleaned = re.sub(r"^the\s+", "", cleaned)
        cleaned = re.sub(
            r"^(?:how many\s+)?(?:calories?|protein|carbs?|carbohydrates?|fat|fiber|nutrition|macros?)\s+(?:are\s+)?(?:in|for|of)\s+",
            "", cleaned,
        )
        cleaned = cleaned.rstrip("?.!").strip()
        if not cleaned:
            return None
        hit = self._best_name(cleaned, self.food.food_name.astype(str).tolist())
        if not hit:
            return None
        row = self.food[self.food.food_name == hit].iloc[0]
        recipe = self._csv("recipes.csv")
        recipe_hit = recipe[recipe.recipe.astype(str).str.lower() == hit.lower()]
        if recipe_hit.empty:
            recipe_hit = recipe[recipe.recipe.astype(str).str.lower().str.startswith(cleaned)]
        lines = [
            f"**{row.food_name}** · {row.category}",
            f"Serving: {row.serving_size}",
            f"Calories: {row.calories} · Protein: {row.protein_g}g · Carbs: {row.carbs_g}g · Fat: {row.fat_g}g · Fiber: {row.fiber_g}g",
        ]
        if row.description:
            lines.append(str(row.description))
        if len(recipe_hit):
            lines.append(f"Recipe: {recipe_hit.iloc[0]['steps']}")
        hits = [(f"Food · {row.food_name}", f"calories:{row.calories} protein:{row.protein_g}")]
        if len(recipe_hit):
            hits.append((f"Recipe · {recipe_hit.iloc[0]['recipe']}", str(recipe_hit.iloc[0]["steps"])))
        return "\n".join(lines), hits

    def _exact_exercise(self, query):
        text = self._normalize_question(query)
        cleaned = re.sub(r"^(what is|what's|whats|tell me about|how (?:do|to) (?:i )?(?:do|perform)|explain)\s+", "", text)
        cleaned = cleaned.rstrip("?.!").strip()
        if not cleaned or len(cleaned) < 3:
            return None
        hit = self._best_name(cleaned, self.ex.exercise_name.astype(str).tolist())
        if not hit:
            return None
        row = self.ex[self.ex.exercise_name == hit].iloc[0]
        lines = [
            f"**{row.exercise_name}**",
            f"Muscle: {row.muscle_group} · Equipment: {row.equipment} · Level: {row.difficulty} · Type: {row.exercise_type}",
            f"Sets beginner/intermediate/advanced: {int(row.sets_beginner)} / {int(row.sets_intermediate)} / {int(row.sets_advanced)}",
            f"Reps: {row.reps_range} · Rest: {int(row.rest_seconds)}s",
            f"How: {row.instructions}",
        ]
        return "\n".join(lines), [(f"Exercise · {row.exercise_name}", str(row.instructions)[:200])]

    def _guide_reply(self, query):
        text = self._normalize_question(query)
        intensity = self._match_alias(text, INTENSITY_ALIASES)
        if intensity and not re.search(r"plan|routine|split|program|\bdays?\b|جدول|خطة", text):
            row = self._named_intensity(intensity)
            lines = [
                f"**{row['intensity_guideline']}** · {row['intensity_level']}",
                f"Rest: {row['rest_between_sets']}s · Tempo: {row['tempo']} · Reps: {row['reps_range']} · Sets: {row['sets_range']}",
                f"Style: {row['training_style']}",
                str(row.get("description", "")),
            ]
            return "\n".join(lines), [(f"Intensity · {row['intensity_guideline']}", str(row.get("description", "")))]
        if re.search(r"volume|sets per week|weekly sets", text):
            lines = ["Weekly set targets from the volume table:", ""]
            for row in self.volume.to_dict("records"):
                lines.append(
                    f"- {row['muscle_group']}: beginner {row['sets_per_week_beginner']}, "
                    f"intermediate {row['sets_per_week_intermediate']}, advanced {row['sets_per_week_advanced']} "
                    f"(frequency {row['frequency_per_week']}/week). Priority: {row['priority_exercises']}"
                )
            return "\n".join(lines), [("Volume · all", "muscle_group_volume.csv")]
        day_match = re.search(r"\b([3-6])\s*days?\b", text)
        if day_match and re.search(r"frequenc|how many|recovery|recommended split", text):
            days = int(day_match.group(1))
            row = self._frequency_row(days)
            if row is not None:
                lines = [
                    f"**{row['training_frequency']}** · {row['experience_level']}",
                    f"Recommended splits: {row['recommended_splits']}",
                    f"Recovery: {row['recovery_needs']}",
                    f"Focus: {row['training_focus']}",
                ]
                return "\n".join(lines), [(f"Frequency · {row['training_frequency']}", str(row["recommended_splits"]))]
        return None

    def _fallback(self, hits):
        lines = ["These are the closest rows in the project tables. I did not add anything beyond them.", ""]
        for source, text in hits[:4]:
            lines.append(f"**{source}**")
            if source.startswith("Food"):
                bits = re.findall(r"(calories|protein|carbs|fat|fiber|serving):([^\s]+)", text)
                lines.append(", ".join(f"{key} {value}" for key, value in bits) or text[:180])
            elif source.startswith("Exercise"):
                lines.append(text[:180].rsplit(" ", 1)[0] + "…")
            else:
                lines.append(text[:220])
            lines.append("")
        return "\n".join(lines).strip()

    def answer(self, query, profile=None, week=None, training=None):
        for reply in (
            self._training_reply(query, profile, training),
            self._guide_reply(query),
            self._exact_food(query),
            self._exact_exercise(query),
        ):
            if reply:
                return reply
        hits = self.retrieve(query)
        brief = self.plan_brief(profile, week, training) if profile else ""
        if not hits and not brief:
            return "I couldn't find that in the food, exercise, or Gym Book data.", []
        return self.answer_from_hits(query, hits, profile, week, training)

    def answer_from_hits(self, query, hits, profile=None, week=None, training=None):
        brief = self.plan_brief(profile, week, training) if profile else ""
        context = "\n".join(f"[{source}] {text}" for source, text in hits)
        fallback = self._fallback(hits)
        if not os.getenv("GROQ_API_KEY"):
            if hits:
                return fallback, hits
            return "A Groq API key is needed for a written answer. Your plan is still on the Meals and Training tabs.", []
        try:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                api_key=os.getenv("GROQ_API_KEY"), base_url="https://api.groq.com/openai/v1",
                model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"), temperature=0,
            )
            system = (
                "Answer only from the context and the user's saved plan. Cite [source] when you use a source. "
                "If the context does not contain the answer, say it is not in the data. "
                "Do not use an unrelated food or exercise to fill a gap. "
                "Reply in the user's language. No diagnosis, no crash diets, "
                "and refer medical issues to a professional.\n"
                + (f"\nSaved plan:\n{brief}\n" if brief else "")
                + "\nContext:\n" + context
            )
            return llm.invoke([("system", system), ("human", query)]).content, hits
        except Exception as exc:
            print(exc)
            return fallback or "The model request failed. The closest table rows could not be shown.", hits
