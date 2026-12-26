"""Intent routing for chat, plus safety and balance rules for workouts."""
import re
from .engine import Engine, SPLIT_ALIASES, FOOD_Q, TRAIN_Q, PLAN_Q, BOOK_Q
from .query_tools import (normalize, matches, food_entities, nutrient_reply, expand_query,
                          ARABIC_SEARCH, definition_reply, clarify_food_group)

PAIN = r"\b(?:hurts?|pain|painful|sore|soreness|aching|ache|aches|injur\w*|dizzy|dizziness|faint\w*)\b|وجع|ألم|الم|بتوجع|بيوجع|اصابة|إصابة|موجوع|مشدود|دوخة"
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
        # The full catalog remains searchable. Plans use a smaller set with
        # consistent instructions and known equipment requirements.
        instructions = self.planner_exercises.set_index('exercise_name').instructions
        rows = rows[rows.exercise_name.isin(instructions.index)].copy()
        rows['instructions'] = rows.exercise_name.map(instructions)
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
            for row in rows:
                row['Sets'] = min(row['Sets'], 2 if p['level'] == 'Beginner' else 4)
                row['Rest s'] = max(row['Rest s'], 120 if row['Type'] == 'Compound' else 60)
            # Preserve the template order within each type, while placing
            # multi-joint movements before isolation and core work.
            day["rows"] = sorted(rows, key=lambda r: (
                0 if r.get("Type", "").lower() == "compound" else 1,
                1 if r["Muscle"] == "Core" else 0,
            ))
        # Conservative project caps count direct sets only. They are planning
        # limits, not universal evidence-based prescriptions.
        caps = {'Beginner': 8, 'Intermediate': 12, 'Advanced': 16}
        cap = caps[p['level']]
        for muscle in {r['Muscle'] for d in plan['days'] for r in d['rows']}:
            muscle_cap = min(cap, self._volume_targets(p['level']).get(muscle, {}).get('max', cap))
            spots = [r for d in plan['days'] for r in d['rows'] if r['Muscle'] == muscle]
            while sum(r['Sets'] for r in spots) > muscle_cap:
                row = max(spots, key=lambda r: (r['Sets'], r['Type'] != 'Compound'))
                row['Sets'] -= 1
                if row['Sets'] == 0:
                    spots.remove(row)
            for day in plan['days']:
                day['rows'] = [r for r in day['rows'] if r['Sets'] > 0]
        all_rows = [r for d in plan['days'] for r in d['rows']]
        if all_rows:
            plan['sets'] = max(r['Sets'] for r in all_rows)
            rests = sorted({r['Rest s'] for r in all_rows})
            plan['rest'] = str(rests[0]) if len(rests) == 1 else f'{rests[0]}-{rests[-1]}'
        plan["volume"] = self._volume_report(plan["days"], p["level"])
        plan['notes'].append('Rest and sets may vary by exercise. Start with manageable loads and increase gradually when repetitions remain controlled.')
        if set(p['equipment']) == {'Bodyweight'}:
            plan['notes'].append('Floor-based back work is limited. A suitable pulling setup can expand your options.')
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
        q = normalize(query)
        arabic = bool(re.search(r'[\u0600-\u06ff]', q))
        # Safety takes precedence over every plan and retrieval route.
        if re.search(PAIN + '|' + CRASH + '|' + ALLERGY, q, re.I):
            return self._legacy_answer(query, profile, week, training)
        # Comparisons use the deterministic handler so unspecified portions are
        # normalized to 100 g even when a model provider is configured.
        if re.search(r'\b(?:more|less|compare|versus|vs|higher|lower|which)\b|اكتر|اقل|قارن|اعلى', q):
            comparison = nutrient_reply(q, self.food)
            if comparison:
                return comparison
        if re.search(r'\b(?:protein|calories|carbs|fat|fiber|nutrition|compare)\b|بروتين|سعرات|حراري|دهون|قارن', q):
            from .llm_intent import extract_food_intent, calculate_intent
            intent = extract_food_intent(query, self.food)
            if intent:
                calculated = calculate_intent(intent, self.food)
                if calculated:
                    return calculated
        food_answer = nutrient_reply(q, self.food)
        if food_answer:
            return food_answer
        if re.search(r'\b(?:protein|calories|carbs|fat|fiber|nutrition)\b|بروتين|سعرات|حراري', q):
            clarification = clarify_food_group(q, self.food, self.food_glossary)
            if clarification:
                return clarification
        if re.search(r'ازاي (?:ابني|اكبر|ازود) عضلات|بناء العضلات|build muscle|gain muscle|muscle building', q) and profile:
            person = dict(profile, goal='Build muscle')
            if arabic:
                plan = self.workouts(person)
                lines = [f"دي خطة لهدف بناء العضلات على {person['days']} أيام. التقسيمة {plan['split']}."]
                for day in plan['days']:
                    lines.append(f"**{day['title']}**")
                    lines.extend(f"- {r['Exercise']}: {r['Sets']} × {r['Reps']}" for r in day['rows'])
                return '\n'.join(lines), [('Your generated training plan', ''),
                                         (f"Split · {plan['split']}", '')]
            reply = self._training_reply(f"{person['days']} days workout plan", person, training)
            if reply:
                return (('دي خطة مناسبة لبياناتك لهدف بناء العضلات.\n\n' if arabic else '') + reply[0], reply[1])
        if re.search(MEAL_PLAN, q) and week or re.search(r'\b(?:day|session)\s*[1-6]\b|\bmy\s+(?:workout|training|routine)\b', q) and training:
            return self._legacy_answer(query, profile, week, training)
        expanded = expand_query(q)
        guide = self._guide_reply(expanded)
        if guide:
            return guide
        if re.search(PLAN, expanded) or self._match_alias(self._normalize_question(expanded), SPLIT_ALIASES):
            plan = self._training_reply(expanded, profile, training)
            if plan:
                return plan
        # Explicit catalog names only. Never turn a vague query into a row
        # merely because one word is a substring of a catalog name.
        translated = [v for k, v in ARABIC_SEARCH.items() if matches(q, k)]
        exercises = [n for n in self.ex.exercise_name if len(n) >= 4 and matches(q, n)]
        exercises += [n for n in self.ex.exercise_name if normalize(n) in {normalize(t) for t in translated}]
        if exercises:
            return self._exact_exercise(max(exercises, key=len))
        definition = definition_reply(q, self.food, self.food_glossary)
        if isinstance(definition, tuple):
            return definition
        if isinstance(definition, str):
            return self._exact_food(definition)
        entities = food_entities(q, self.food)
        if entities and re.search(r'\b(?:about|recipe|cook|make|food|eat|healthy)\b|اعمل|طريقه|وصفه', q):
            return self._exact_food(entities[0][2])
        # The general retrieval path is limited to recognizable fitness topics.
        if not re.search(r'\b(?:gym|training|exercise|workout|lifting|warm.?up|cool.?down|overload|technique|form|recovery|nutrition|food|meal|protein|calories|muscle|book)\b|تمرين|عضلات|اكل|غذاء|تسخين', q):
            return ("مش لاقي إجابة للسؤال ده في بيانات المشروع." if arabic else "I couldn't find an answer to that in the project data."), []
        hits = self.retrieve(expanded)
        # Require a meaningful lexical overlap with the source content. Semantic
        # rankings alone always return a nearest neighbor, even off topic.
        stop = {'the', 'what', 'how', 'should', 'about', 'with', 'does', 'this', 'from', 'your', 'before', 'after', 'gym', 'book', 'training', 'exercise', 'workout', 'food', 'meal', 'protein', 'calories', 'nutrition', 'muscle'}
        terms = set(re.findall(r'\w{3,}', expanded)) - stop
        hits = [(s, t) for s, t in hits if terms & (set(re.findall(r'\w{3,}', normalize(s + ' ' + t))) - stop)]
        if not hits:
            return ("مش لاقي إجابة للسؤال ده في بيانات المشروع." if arabic else "I couldn't find an answer to that in the project data."), []
        return self.answer_from_hits(query, hits, profile, week, training)

    def retrieve(self, query, k=6):
        import os
        mode = os.getenv('GYMBOT_RETRIEVAL', 'auto').lower()
        if mode == 'bm25':
            self.retrieval_mode = 'bm25'
            return super().retrieve(query, k)
        if getattr(self, '_semantic_failed', False):
            self.retrieval_mode = 'bm25'
            return super().retrieve(query, k)
        if not hasattr(self, '_hybrid_index'):
            from .hybrid import HybridIndex
            self._hybrid_index = HybridIndex(self.food_docs + self.ex_docs + self.guide_docs + self.book_docs)
        try:
            foodish, trainish = bool(FOOD_Q.search(query)), bool(TRAIN_Q.search(query))
            planish = bool(PLAN_Q.search(query)) and not foodish
            if foodish and not trainish:
                prefixes = ('Food', 'Recipe', 'Gym Book')
            elif BOOK_Q.search(query) and not planish:
                prefixes = ('Gym Book', 'Exercise', 'Split', 'Plan day', 'Intensity', 'Volume', 'Frequency')
            elif trainish or planish:
                prefixes = ('Exercise', 'Split', 'Plan day', 'Intensity', 'Volume', 'Frequency', 'Gym Book')
            else:
                prefixes = None
            allowed = ({i for i, (s, _) in enumerate(self._hybrid_index.docs) if s.startswith(prefixes)}
                       if prefixes else None)
            hits = self._hybrid_index.search(query, 'hybrid', k, allowed)
            self.retrieval_mode = 'hybrid'
            return hits
        except Exception as exc:
            # ONNX Runtime exposes several native exception types. Retrieval
            # remains usable through BM25 if the optional encoder cannot load.
            self._semantic_failed = True
            self.retrieval_mode = 'bm25'
            self.retrieval_note = f'Multilingual model unavailable locally ({type(exc).__name__}); using BM25.'
            return super().retrieve(query, k)

    def _legacy_answer(self, query, profile=None, week=None, training=None):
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
