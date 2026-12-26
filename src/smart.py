"""Intent routing for chat, plus safety and balance rules for workouts."""
import re
from .engine import Engine, SPLIT_ALIASES, FOOD_Q, TRAIN_Q, PLAN_Q, BOOK_Q
from .query_tools import (normalize, matches, food_entities, nutrient_reply, expand_query,
                          ARABIC_SEARCH, definition_reply, clarify_food_group)
from .understanding import intensity_definition, food_overview, exercise_overview
from .phrase_matching import expand_shorthand
from .food_recommendations import (local_intent, recommend, model_intent,
                                   followup_intent)

PAIN = r"\b(?:hurts?|pain|painful|sore|soreness|aching|ache|aches|injur\w*|dizzy|dizziness|faint\w*)\b|وجع|ألم|الم|بتوجع|بيوجع|اصابة|إصابة|موجوع|مشدود|دوخة"
CRASH = r"lose \d+ ?(?:kg|kilos?|pounds|lbs) in (?:a|one|\d+) ?(?:days?|weeks?)|starv\w*|crash diet|اخس.*(?:اسبوع|أسبوع|يومين)|تجويع"
ALLERGY = r"\b(?:allerg(?:y|ic|ies)|intoleran(?:t|ce)|anaphyl\w*)\b|حساسية|عندي حساسية"
MEAL_PLAN = r"\b(?:meal|diet|food|nutrition|eating) plan\b|جدول (?:أكل|اكل|غذائي)|نظام (?:أكل|اكل|غذائي)|دايت"
PLAN = r"\b(?:plan|routine|split|program|workout|ppl|phul|phat)\b|جدول|خطة|تمارين"
ARABIC = {"كشري": "koshari", "فول": "ful medames", "ملوخية": "molokhia", "طعمية": "taameya", "رز": "rice", "أرز": "rice",
          "فراخ": "chicken", "بيض": "egg", "عدس": "lentil", "تفاح": "apple", "موز": "banana", "عيش": "aish baladi",
          "سكوات": "squat", "بنش": "bench press", "شكشوكة": "shakshuka"}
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
    def answer_with_context(self, query, profile=None, week=None, training=None, previous=None):
        followup = followup_intent(query, previous)
        if followup:
            answer, sources = recommend(self, followup, profile)
            intent = followup
        else:
            intent = local_intent(query)
            answer, sources = self.answer(query, profile, week, training)
        if intent and sources and answer.startswith('**') and 'Options**' in answer.splitlines()[0]:
            shown = list(dict.fromkeys((previous or {}).get('shown', []) if followup else []))
            shown += [s.removeprefix('Food · ') for s, _ in sources]
            intent = dict(intent, shown=list(dict.fromkeys(shown)))
            intent.pop('exclude', None)
            return answer, sources, intent
        return answer, sources, None

    def answer(self, query, profile=None, week=None, training=None):
        q = expand_shorthand(query)
        arabic = bool(re.search(r'[\u0600-\u06ff]', q))
        # Safety takes precedence over every plan and retrieval route.
        if re.search(PAIN + '|' + CRASH + '|' + ALLERGY, q, re.I):
            return self._legacy_answer(query, profile, week, training)
        if not re.search(MEAL_PLAN, q):
            suggestion = local_intent(q)
            if suggestion:
                return recommend(self, suggestion, profile)
        definition = intensity_definition(q)
        if definition:
            return definition
        # A preparation qualifier must survive nutrition matching. Otherwise
        # "protein in scrambled eggs" would silently become boiled eggs.
        if re.search(r'\bscrambl\w*\s+eggs?\b', q) and not re.search(r'\b(?:calories|protein|carbs|fat|fiber|nutrition)\b', q):
            overview = food_overview(self, q)
            if overview:
                return overview
        if (re.search(r'\bscrambl\w*\s+eggs?\b', q) and
                re.search(r'\b(?:calories|protein|carbs|fat|fiber|nutrition)\b', q) and
                not re.search(r'\btomato(?:es)?\b', q)):
            return ('The catalog has Scrambled Eggs with Tomatoes. Are you asking about that preparation? '
                    'Its values include the tomatoes.', [('Food · Scrambled Eggs with Tomatoes', '')])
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
        exercise = exercise_overview(self, q)
        if exercise:
            return exercise
        foods = food_overview(self, q)
        if foods:
            return foods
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
        suggestion = model_intent(query)
        if suggestion:
            return recommend(self, suggestion, profile)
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
