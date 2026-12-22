"""Intent routing for chat, plus safety and balance rules for workouts."""
import re
from .engine import Engine

PAIN = r"\b(?:hurts?|pain|painful|injur\w*|dizzy|dizziness|faint\w*)\b|وجع|ألم|بتوجع|بيوجع|اصابة|إصابة|دوخة"
CRASH = r"lose \d+ ?(?:kg|kilos?|pounds|lbs) in (?:a|one|\d+) ?(?:days?|weeks?)|starv\w*|crash diet|اخس.*(?:اسبوع|أسبوع|يومين)|تجويع"
ALLERGY = r"\b(?:allerg(?:y|ic|ies)|intoleran(?:t|ce)|anaphyl\w*)\b|حساسية|عندي حساسية"
MEAL_PLAN = r"\b(?:meal|diet|food|nutrition|eating) plan\b|جدول (?:أكل|اكل|غذائي)|نظام (?:أكل|اكل|غذائي)|دايت"
PLAN = r"\b(?:plan|routine|split|program|workout|ppl|phul|phat)\b|جدول|خطة|تمارين"
ARABIC = {"كشري": "koshari", "فول": "ful medames", "ملوخية": "molokhia", "طعمية": "taameya", "رز": "rice", "أرز": "rice",
          "فراخ": "chicken", "بيض": "egg", "عدس": "lentil", "تفاح": "apple", "موز": "banana", "عيش": "aish baladi",
          "سكوات": "squat", "بنش": "bench press", "شكشوكة": "shakshuka"}
AREAS = {"Knee": r"\b(?:squats?|lunges?|jumps?|hops?|step.?ups?|leg extensions?|leg press(?:es)?|hack squats?|pistols?|deadlifts?|cleans?|snatches?|jerks?|sprints?|burpees?)\b", "Lower back": r"deadlift|good morning|bent.?over|barbell row|barbell squat|back extension|sit.?up",
         "Shoulder": r"overhead|shoulder press|military|upright row|dip|pike|snatch|behind the neck"}
JUMP = r"jump|hop\b|plyo|bound|clap|sprint|burpee"
HEAVY = r"deadlift|snatch|clean|jerk|barbell squat|good morning|max"
FAMILIES = (
    ("pushup", r"\bpush[ -]?ups?\b"), ("squat", r"\bsquats?\b"),
    ("lunge", r"\blunges?\b"), ("deadlift", r"\bdeadlifts?\b"),
    ("row", r"\brows?\b"), ("press", r"\bpress(?:es)?\b"),
    ("curl", r"\bcurls?\b"), ("raise", r"\braises?\b"),
    ("extension", r"\bextensions?\b"), ("bridge", r"\bbridges?\b"),
    ("fly", r"\b(?:flies|flyes?)\b"), ("crunch", r"\bcrunch(?:es)?\b"),
    ("plank", r"\bplanks?\b"), ("pulldown", r"\bpull[ -]?downs?\b"),
    ("pullup", r"\bpull[ -]?ups?\b"), ("chin", r"\bchins?\b"),
    ("kickback", r"\bkickbacks?\b"), ("dip", r"\bdips?\b"),
)
LEGS = r"squat|lunge|deadlift|leg press|bridge|hip thrust|step.?up"


def family(name):
    text = str(name).lower()
    for label, pattern in FAMILIES:
        if re.search(pattern, text, re.I):
            return label
    return text


class SmartEngine(Engine):
    def _allowed(self, p):
        rows = super()._allowed(p)
        names, limited = rows.exercise_name, self._limited(p)
        block = [AREAS[a] for a in p.get("sore", [])]
        if limited or p["weight"] / (p["height"] / 100) ** 2 >= 32:
            block.append(JUMP)
        if limited:
            block.append(HEAVY)
            rows = rows[rows.difficulty != "Advanced"]
            names = rows.exercise_name
        return rows[~names.str.contains("|".join(block), case=False)] if block else rows

    def _limited(self, p):
        return p["medical"] or p["age"] >= 60 or p["age"] < 16

    def _intensity_row(self, level, goal):
        if level == "Beginner" and goal == "Build muscle":
            return self._named_intensity("Moderate Intensity")
        return super()._intensity_row(level, goal)

    def workouts(self, p, intensity=None, split=None):
        limited = self._limited(p)
        plan = super().workouts(p, None if limited else intensity, split)
        allowed = self._allowed(p)
        records = allowed.sort_values("exercise_type").to_dict("records")  # Compound first
        used = {}

        def pick(muscle, families, pattern=""):
            options = [r for r in records if r["muscle_group"] == muscle and family(r["exercise_name"]) not in families
                       and re.search(pattern, r["exercise_name"], re.I)]
            return min(options, key=lambda r: used.get(r["exercise_name"], 0), default=None)

        def line(r, base):
            return {**base, "Exercise": r["exercise_name"], "Muscle": r["muscle_group"], "Equipment": r["equipment"],
                    "Type": r["exercise_type"], "How": r["instructions"]}

        base = {"Sets": plan["sets"], "Reps": plan["reps"], "Rest s": _num(plan["rest"]), "Tempo": plan["tempo"]}
        ok = set(allowed.exercise_name)
        for day in plan["days"]:
            rows, seen = [], set()
            for row in day["rows"]:
                if row["Exercise"] not in ok or family(row["Exercise"]) in seen:
                    r = pick(row["Muscle"], seen)
                    if r is None:
                        continue
                    row = {**line(r, base), "Sets": row["Sets"]}
                rows.append(row)
                seen.add(family(row["Exercise"]))
                used[row["Exercise"]] = used.get(row["Exercise"], 0) + 1
            title = day["title"].lower()
            full = re.search(r"total|full", title)
            need = [("Legs", LEGS)] if full or re.search(r"lower|leg", title) else []
            need += [("Chest", ""), ("Back", ""), ("Core", "")] if full else []
            for muscle, pattern in need:
                if any(r["Muscle"] == muscle and re.search(pattern, r["Exercise"], re.I) for r in rows):
                    continue
                r = pick(muscle, seen, pattern)
                if r is None:
                    plan["notes"].append(f"{day['title']}: no safe {muscle.lower()} move fits your equipment and limits.")
                    continue
                if len(rows) >= 7:
                    muscles = [x["Muscle"] for x in rows]
                    rows.pop(max(range(len(rows)), key=lambda i: (muscles.count(muscles[i]), i)))
                rows.insert(0, line(r, base))
                seen.add(family(r["exercise_name"]))
            if limited:
                for row in rows:
                    row.update({"Sets": min(row["Sets"], 2), "Reps": "10-15", "Rest s": max(row["Rest s"], 90)})
            day["rows"] = rows
        plan["volume"] = self._volume_report(plan["days"], p["level"])
        plan["notes"] = [n for n in plan["notes"] if not n.startswith("Still under")]
        if limited:
            plan.update(intensity="Low Intensity", sets=2, reps="10-15", rest="90", style="Gentle")
            plan["notes"].insert(0, "Gentle plan: no jumps or heavy barbell lifts. Get a doctor's clearance before starting.")
        if p.get("sore"):
            plan["notes"].insert(0, f"Moves that commonly load the {', '.join(p['sore']).lower()} were removed. This is not a rehab plan.")
        short = [row["Muscle"] for row in plan["volume"] if row["Sets"] < row["Min"]]
        if short:
            plan["notes"].append("The available exercises and split leave weekly sets below target for "
                                 + ", ".join(short) + ".")
        return plan

    def answer(self, query, profile=None, week=None, training=None):
        arabic = bool(re.search(r"[\u0600-\u06FF]", query))
        q = query.lower()
        if re.search(PAIN, q):
            return ("وقف التمرين اللي بيسبب الألم واستشير دكتور أو أخصائي علاج طبيعي. لو في ألم في الصدر أو إغماء اطلب الطوارئ فوراً." if arabic else
                    "Stop the movement that hurts and have a doctor or physiotherapist check it. For chest pain or fainting, get emergency care now. "
                    "You can mark a sore area in the sidebar to remove common aggravating moves."), []
        if re.search(CRASH, q):
            return ("مش هقدر أعمل خطة تخسيس سريع بالشكل ده لأنها ممكن تضرك. معدل آمن تقريباً نص كيلو إلى كيلو في الأسبوع، واستشير أخصائي تغذية." if arabic else
                    "I can't plan that: losing weight that fast can harm you. About 0.5–1 kg a week is a common safe pace; a dietitian can help you set it."), []
        if re.search(ALLERGY, q):
            return ("بيانات الطعام لا تضمن خلو المنتج من مسببات الحساسية أو التلوث المتبادل. لا تعتمد على الخطة لتأكيد الأمان؛ راجع الملصق واسأل طبيبك أو أخصائي الحساسية." if arabic else
                    "The food data cannot verify allergen ingredients or cross-contact. Don't use this plan to confirm a food is safe; check the product label and ask your clinician or allergy specialist."), []
        if re.search(MEAL_PLAN, q) and week:
            text = "\n\n".join(f"**Day {i}**\n" + "\n".join(f"- {t}: " + ", ".join(x["Food"] for x in m) for t, m in d) for i, d in enumerate(week, 1))
            return text, [("Your saved meal plan", "")]
        day = re.search(r"\b(?:day|session)\s*(\d)\b", q)
        if day and training and 0 < int(day[1]) <= len(training["days"]):
            d = training["days"][int(day[1]) - 1]
            return f"**{d['title']}**\n" + "\n".join(f"- {r['Exercise']}: {r['Sets']} × {r['Reps']}" for r in d["rows"]), [("Your saved training plan", "")]
        if re.search(r"\bmy\s+(?:workout|training|routine)\b", q) and training:
            return self._format_training(training, "This is the plan saved from your profile."), [
                (f"Split · {training['split']}", training["intensity"]),
                (f"Intensity · {training['intensity']}", training["style"]),
            ]
        if arabic:
            found = [en for ar, en in ARABIC.items() if re.search(rf"(?:^|\s)(?:ال)?{ar}(?:$|\s|؟)", query)]
            if found and not re.search(PLAN, q):
                q = found[0]
        if not re.search(PLAN, q):
            hit = (self._guide_reply(q) if re.search(r"intens|volume|weekly sets|frequenc|recommended split", q) else None) \
                  or self._exact_food(q) or self._exact_exercise(q)
            if hit:
                return hit
        return super().answer(q if not arabic or q != query.lower() else query, profile, week, training)


def _num(value):
    return int(re.findall(r"\d+", str(value))[0])
