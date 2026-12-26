"""Conservative bilingual entity matching and deterministic food calculations."""
import re
import unicodedata
from difflib import SequenceMatcher


def normalize(text):
    text = unicodedata.normalize('NFKC', str(text)).lower()
    text = re.sub(r'[\u064b-\u065f\u0670ـ]', '', text)
    return text.translate(str.maketrans('أإآى', 'اااي'))


ALIASES = {
    'egg': ('boiled eggs', 'eggs', 'egg', 'بيض', 'البيض'),
    'eggs with tomatoes': ('egg with tomato', 'eggs with tomato', 'egg with tomatoes',
                           'eggs with tomatoes', 'بيض بالطماطم'),
    'ful medames': ('ful medames', 'foul medames', 'ful', 'foul', 'فول مدمس', 'الفول', 'فول'),
    'koshari': ('koshari', 'kushari', 'الكشري', 'كشري'),
    'molokhia': ('molokhia', 'الملوخية', 'ملوخية'),
    'taameya': ('taameya', 'falafel', 'الطعمية', 'طعمية'),
    'chicken breast': ('chicken breast', 'صدور فراخ', 'صدر الفراخ'),
    'brown rice': ('brown rice', 'ارز بني', 'رز بني'),
    'white rice': ('white rice', 'ارز ابيض', 'رز ابيض'),
    'apple': ('apple', 'apples', 'تفاح', 'التفاح'),
    'banana': ('banana', 'bananas', 'موز', 'الموز'),
    'lentils': ('lentils', 'عدس', 'العدس'),
    'shakshuka': ('shakshuka', 'shakshouka', 'شكشوكة', 'الشكشوكة'),
    'greek yogurt': ('greek yogurt', 'الزبادي اليوناني', 'زبادي يوناني'),
    'olive oil': ('olive oil', 'زيت الزيتون'),
    'red pasta': ('red pasta', 'macarona bel salsa', 'مكرونة بالصلصة'),
    'sogo': ('sogo', 'سجق', 'السجق'),
}
NUMBER = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
          'half': .5, 'واحد': 1, 'واحدة': 1, 'اتنين': 2, 'اثنين': 2, 'تلاتة': 3, 'ثلاثة': 3}
NUTRIENTS = {'protein': ('protein', 'بروتين', 'بروتينات', 'البروتين'),
             'calories': ('calorie', 'calories', 'kcal', 'سعرات', 'السعرات', 'سعره', 'سعرة', 'حراري'),
             'carbs': ('carbs', 'carbohydrates', 'كربوهيدرات'), 'fat': ('fat', 'دهون', 'الدهون'),
             'fiber': ('fiber', 'fibre', 'الياف', 'الالياف')}
PREFERRED = {'egg': 'boiled eggs', 'ful medames': 'ful medames', 'koshari': 'koshari',
             'eggs with tomatoes': 'scrambled eggs with tomatoes',
             'molokhia': 'molokhia with rice', 'taameya': 'taameya (falafel)',
             'apple': 'apple', 'banana': 'banana', 'shakshuka': 'shakshouka',
             'white rice': 'plain boiled rice', 'red pasta': 'red pasta (macarona bel salsa)',
             'sogo': 'sogo (egyptian sausage)', 'chicken breast': 'roasted chicken breast (skinless)',
             'lentils': 'cooked lentils (plain)', 'greek yogurt': 'greek yogurt', 'olive oil': 'olive oil',
             'brown rice': 'brown rice'}


def definition_term(query):
    """Extract a whole definition subject, keeping unrelated questions out."""
    q = normalize(query).strip().rstrip('?.!؟').strip()
    match = re.fullmatch(r"(?:what(?: is|'s|s)|define|describe|tell me about|يعني ايه|ايه هو|ايه هي|ما هو|ما هي)\s+(?:the\s+|an?\s+)?(.+)", q)
    return match[1].strip() if match else q


def definition_reply(query, food, glossary):
    term = definition_term(query)
    for row in glossary.to_dict('records'):
        aliases = {normalize(a.strip()) for a in str(row['aliases']).split('|')}
        if term == normalize(row['term']) or term in aliases:
            return (f"**{row['term']}** · {row['definition']}\nIn this catalog it appears in dishes such as {row['related_dishes']}. "
                    'This glossary entry has no standalone nutrition values.',
                    [(f"Project glossary · {row['term']}", row['source'])])
    lookup = {normalize(n): n for n in food.food_name}
    if term in lookup:
        return lookup[term]
    for key, aliases in ALIASES.items():
        if term in {normalize(a) for a in aliases}:
            return lookup.get(PREFERRED.get(key, key))
    # Many Egyptian catalog names include an English explanation in parentheses.
    short_names = {}
    for name in food.food_name:
        short = normalize(re.sub(r'\s*\([^)]*\)\s*$', '', name).strip())
        if short != normalize(name):
            short_names.setdefault(short, set()).add(name)
    if term in short_names and len(short_names[term]) == 1:
        return next(iter(short_names[term]))
    # Correct small spelling errors only for a single, distinctive word.
    # Require a clear winner so ambiguous words can still be clarified.
    if re.fullmatch(r'[a-z]{5,}', term):
        candidates = {}
        for word, name in lookup.items():
            if re.fullmatch(r'[a-z]{5,}', word):
                candidates[name] = SequenceMatcher(None, term, word).ratio()
        for key, aliases in ALIASES.items():
            name = lookup.get(PREFERRED.get(key, key))
            if name:
                for alias in aliases:
                    if re.fullmatch(r'[a-z]{5,}', alias):
                        candidates[name] = max(candidates.get(name, 0), SequenceMatcher(None, term, alias).ratio())
        ranked = sorted(candidates.items(), key=lambda item: (-item[1], item[0]))
        if ranked and ranked[0][1] >= .84 and (len(ranked) == 1 or ranked[0][1] - ranked[1][1] >= .08):
            return ranked[0][0]
    return None


def clarify_food_group(query, food, glossary):
    """Ask for a specific catalog item before calculating a generic food group."""
    q = normalize(query)
    if food_entities(q, food):
        return None
    for row in glossary.to_dict('records'):
        aliases = [row['term'], *str(row['aliases']).split('|')]
        if any(matches(q, a.strip()) for a in aliases):
            return (f"{row['term']} has several catalog entries. Please specify a type or preparation. "
                    f"Examples include {row['related_dishes']}.",
                    [(f"Project glossary · {row['term']}", row['source'])])
    return None


def matches(text, phrase):
    return re.search(r'(?<!\w)' + re.escape(normalize(phrase)) + r'(?!\w)', text)


ARABIC_SEARCH = {
    'سكوات بوزن الجسم': 'Bodyweight Squat', 'سكوات': 'Squat',
    'بنش بالبار': 'Barbell Bench Press', 'بلانك': 'Plank',
    'وال سلايد': 'Wall Slide', 'رومانين ديدليفت': 'Romanian Deadlift',
    'الرفرفة الجانبية': 'Lateral Raises', 'فول بادي': 'Full Body',
    'بوش بول ليجز': 'Push Pull Legs', 'الشدة العالية': 'High Intensity',
    'حجم التمرين': 'weekly volume', 'مجموعة صدر': 'weekly chest volume',
    'مجموعات صدر': 'weekly chest volume', 'التسخين': 'warm up',
    'الزيادة التدريجية في الحمل': 'progressive overload',
    'البيض المسلوق': 'Boiled Eggs', 'الفول المدمس': 'Ful Medames',
    'للفول المدمس': 'Ful Medames', 'العدس المسلوق': 'Cooked Lentils plain',
    'للعدس المسلوق': 'Cooked Lentils plain', 'الرز البني المطبوخ': 'Brown Rice cooked',
    'الموز': 'Banana', 'الزبادي اليوناني': 'Greek Yogurt',
    'زيت الزيتون': 'Olive Oil', 'الكشري': 'Koshari',
}


def expand_query(query):
    q = normalize(query)
    terms = [value for key, value in ARABIC_SEARCH.items() if matches(q, key)]
    terms += [key for key, aliases in ALIASES.items()
              if any(re.search(r'[\u0600-\u06ff]', a) and matches(q, a) for a in aliases)]
    return q + (' ' + ' '.join(dict.fromkeys(terms)) if terms else '')


def food_entities(query, food):
    """Return non-overlapping explicit food mentions in query order.

    Alias targets use canonical catalog names. Prefer the plain catalog row for
    an unqualified name so variants such as egg dishes do not win by accident.
    """
    q = normalize(query)
    names = list(food.food_name)
    lookup = {normalize(n): n for n in names}
    candidates = []
    for n in names:
        # Avoid very short and generic catalog fragments.
        if len(n) >= 4:
            m = matches(q, n)
            if m:
                candidates.append((m.start(), m.end(), n, 0))
    for key, aliases in ALIASES.items():
        target = lookup.get(PREFERRED.get(key, key))
        if not target:
            continue
        for alias in aliases:
            m = matches(q, alias)
            if m:
                candidates.append((m.start(), m.end(), target, 1))
    chosen = []
    for start, end, name, priority in sorted(candidates, key=lambda x: (-(x[1]-x[0]), x[3], x[0])):
        if not any(start < b and end > a for a, b, _ in chosen):
            chosen.append((start, end, name))
    result = []
    for start, end, name in sorted(chosen):
        if name not in [x[2] for x in result]:
            result.append((start, end, name))
    return result


def nutrient_reply(query, food):
    q = normalize(query)
    nutrients = [key for key, words in NUTRIENTS.items() if any(matches(q, w) for w in words)]
    if not nutrients and re.search(r'\b(?:nutrition|nutrients|macros)\b', q):
        nutrients = list(NUTRIENTS)
    if not nutrients:
        return None
    entities = food_entities(q, food)
    if not entities:
        return None
    compare = len(entities) > 1 and bool(re.search(r'\b(?:more|less|compare|versus|vs|higher|lower|which)\b|اكتر|اقل|قارن|اعلى', q))
    arabic = bool(re.search(r'[\u0600-\u06ff]', q))
    rows = food.set_index('food_name')
    values, sources = [], []
    for start, end, name in entities:
        row = rows.loc[name]
        serving = str(row.serving_size)
        # A count is meaningful only if the catalog states a count or a
        # documented conversion exists. A 100 g egg row is not a single egg.
        before = q[max(0, start-18):start].strip().split()
        token = before[-1] if before else ''
        amount = NUMBER.get(token)
        if re.search(r'(?:a pair of|a couple of)\s*$', q[:start]):
            amount = 2
        if amount is None and re.fullmatch(r'\d+(?:\.\d+)?', token):
            amount = float(token)
        factor = 1.0
        label = serving
        grams = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*g\s*', serving, re.I)
        prefix_weight = re.search(r'(\d+(?:\.\d+)?)\s*(?:g|grams?|جرام)\s*(?:of\s*)?$', q[:start])
        if prefix_weight and grams:
            factor = float(prefix_weight[1]) / float(grams[1])
            label = f'{float(prefix_weight[1]):g} g'
        if amount is not None and grams:
            if name == 'Boiled Eggs':
                # USDA SR Legacy large hard-boiled egg, 50 g edible portion.
                factor = amount * 50 / float(grams[1])
                label = f'{amount:g} eggs (~{amount*50:g} g)'
            elif token in NUMBER or not re.search(r'\bg\b', q[end:end+5]):
                return ('Please specify the portion in grams or servings for ' + name + '.', [(f'Food · {name}', '')])
        after = q[end:end+14]
        weight = re.match(r'\s*[,:(]?\s*(\d+(?:\.\d+)?)\s*(?:g|grams?|جرام)(?!\w)', after)
        if weight and grams:
            factor = float(weight[1]) / float(grams[1]); label = f'{float(weight[1]):g} g'
        vals = {n: float(row[{'calories':'calories', 'protein':'protein_g', 'carbs':'carbs_g', 'fat':'fat_g', 'fiber':'fiber_g'}[n]]) * factor for n in nutrients}
        values.append((name, label, vals, grams and float(grams[1]), factor))
        sources.append((f'Food · {name}', f'Catalog serving: {serving}; {row.get("source", "source unrecorded")}'))
    lines = []
    labels_ar = {'protein': 'بروتين', 'calories': 'سعرات حرارية', 'carbs': 'كربوهيدرات',
                 'fat': 'دهون', 'fiber': 'ألياف'}
    for name, label, vals, _, _ in values:
        metrics = ', '.join(f'{labels_ar[n] if arabic else n.title()}: {v:.1f}' +
                            ('' if n == 'calories' else (' جم' if arabic else ' g')) for n, v in vals.items())
        lines.append(f'**{name}** ({label}) · {metrics}')
        source = str(rows.loc[name].get('source', '')).strip()
        url = re.search(r'https?://\S+', source)
        if url:
            lines.append(f'Source: [{source.split(": https://")[0] if source.startswith("USDA SR Legacy") else "food reference"}]({url[0]})')
        elif source:
            lines.append(f'Source: {source}')
    if compare and len(nutrients) == 1:
        n = nutrients[0]
        if all(v[3] for v in values) and all(v[4] == 1 for v in values):
            per_100 = [(v[0], v[2][n] * 100 / v[3]) for v in values]
            lines.append('Per 100 g: ' + ', '.join(f'{name} {val:.1f}' for name, val in per_100) + '.')
            best = max(per_100, key=lambda x: x[1])
            lines.append(f'{best[0]} أعلى في {labels_ar[n]} لكل 100 جم.' if arabic
                         else f'{best[0]} has the higher {n} value per 100 g.')
        else:
            best = max(values, key=lambda x: x[2][n])
            lines.append(f'{best[0]} has the higher {n} value for the listed portions. Serving sizes can differ.')
    return '\n'.join(lines), sources
