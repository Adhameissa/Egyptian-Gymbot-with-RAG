"""Interpret food suggestion requests and rank actual catalog entries."""
import re
from difflib import get_close_matches
from typing import Literal
from pydantic import BaseModel
from .query_tools import normalize
from .engine import DIET_TAGS

VOCAB = ('want', 'high', 'protein', 'food', 'foods', 'breakfast', 'lunch',
         'dinner', 'dessert', 'desserts', 'snack', 'snacks', 'vegetarian',
         'vegan', 'calories', 'low', 'fat', 'fiber', 'healthy', 'suggest',
         'recommend', 'options', 'meals', 'meal')
ALIASES = {'brekkie': 'breakfast', 'sweets': 'dessert', 'sweet': 'dessert',
           'protien': 'protein', 'hant': 'want',
           'فطار': 'breakfast', 'الفطار': 'breakfast', 'افطار': 'breakfast',
           'غدا': 'lunch', 'عشا': 'dinner', 'سناك': 'snack',
           'حلويات': 'dessert', 'حلو': 'dessert', 'بروتين': 'protein',
           'بروتين عالي': 'high protein', 'نباتي': 'vegetarian'}
MEALS = {'breakfast': ('Breakfast',), 'lunch': ('Main Dish',),
         'dinner': ('Main Dish',), 'dessert': ('Dessert',),
         'snack': ('Snack',)}
SUPPLEMENT = re.compile(r'\b(?:shake|protein bar|supplement|powder|whey)\b', re.I)


def canonical_query(query):
    q = normalize(query)
    for old, new in sorted(ALIASES.items(), key=lambda pair: -len(pair[0])):
        q = re.sub(r'(?<!\w)' + re.escape(old) + r'(?!\w)', new, q)
    result = []
    for word in re.findall(r'\w+|[^\w\s]', q):
        if word.isascii() and word.isalpha() and len(word) >= 4 and word not in VOCAB:
            close = get_close_matches(word, VOCAB, n=1, cutoff=.78)
            word = close[0] if close else word
        result.append(word)
    return ' '.join(result)


def local_intent(query):
    q = canonical_query(query)
    # Avoid treating a named dish or a nutrient calculation as a request for ideas.
    if re.search(r'\b(?:calories|protein|carbs|fat|fiber)\s+(?:in|of|for)\b|\bhow many\b', q):
        return None
    if re.match(r'^(?:is|are|does|do)\b', q):
        return None
    words = set(q.split())
    meal = next((m for m in ('dessert', 'breakfast', 'lunch', 'dinner', 'snack')
                 if m in words or m + 's' in words), None)
    high_protein = 'protein' in words and bool(words & {'high', 'want', 'food', 'foods',
                                                        'meal', 'meals', 'suggest', 'recommend', 'options'})
    low_calorie = bool(re.search(r'\b(?:low|lower|few)\s+calories?\b', q))
    request = bool(words & {'want', 'suggest', 'recommend', 'options', 'ideas', 'some', 'give',
                            'eat', 'need', 'have', 'should', 'can'})
    bare = q.strip(' ?.!') in set(MEALS) | {'desserts', 'snacks'}
    general = bool(re.search(r'\b(?:what (?:can|should) i eat|i(?: am| m) hungry|suggest (?:some )?food)\b', q))
    if not (high_protein or general or (meal and (request or bare or low_calorie or 'food' in words or 'foods' in words))):
        return None
    diet = [d for d in DIET_TAGS if d.lower() in q]
    for phrase, label in [('no eggs', 'Egg-free'), ('without eggs', 'Egg-free'),
                          ('no dairy', 'Dairy-free'), ('without dairy', 'Dairy-free'),
                          ('no nuts', 'Nut-free'), ('without nuts', 'Nut-free'),
                          ('no gluten', 'Gluten-free'), ('without gluten', 'Gluten-free')]:
        if phrase in q:
            diet.append(label)
    return {'meal': meal, 'high_protein': high_protein, 'diets': diet,
            'low_calorie': low_calorie}


class SuggestedFoodIntent(BaseModel):
    request: bool
    meal: Literal['breakfast', 'lunch', 'dinner', 'dessert', 'snack'] | None = None
    high_protein: bool = False
    low_calorie: bool = False
    diets: list[Literal['Vegetarian', 'Vegan', 'Dairy-free', 'Gluten-free', 'Egg-free', 'Nut-free']] = []


def model_intent(query):
    """Interpret less explicit food requests when Groq is available."""
    from .groq_client import configured, complete
    q = canonical_query(query)
    if not configured() or not re.search(r'\b(?:eat|food|meal|hungry|something|ideas|recommend|suggest)\b', q):
        return None
    if re.search(r'\b(?:how many|calories in|protein in|recipe|cook|workout|plan)\b', q):
        return None
    try:
        result = complete([
            ('system', 'Identify whether the user is requesting food suggestions. '
             'Extract only explicitly requested meal, high protein, low calorie and dietary preferences. '
             'Return request=false for other questions. Do not invent preferences.'),
            ('user', query),
        ], schema=SuggestedFoodIntent)
        if not result.request:
            return None
        # Reject filters the user did not mention.
        if result.meal and result.meal not in q:
            return None
        if result.high_protein and 'protein' not in q:
            return None
        if result.low_calorie and 'calorie' not in q:
            return None
        if any(d.lower() not in q for d in result.diets):
            return None
        return result.model_dump(exclude={'request'})
    except Exception as exc:
        print('Groq food intent unavailable:', type(exc).__name__)
        return None


def followup_intent(query, previous):
    if not previous:
        return None
    q = canonical_query(query).strip(' ?.!')
    if re.fullmatch(r'(?:more|more options|more ideas|another|other options|show me more|anything else)', q):
        return dict(previous, exclude=previous.get('shown', []))
    if re.fullmatch(r'(?:for |make it |only |any )?(?:vegetarian|vegan|dairy-free|gluten-free|egg-free|nut-free)(?: ones| options)?', q):
        diet = next(d for d in DIET_TAGS if d.lower() in q)
        return dict(previous, diets=list(set(previous.get('diets', [])) | {diet}), exclude=[])
    for meal in MEALS:
        if q in (f'for {meal}', f'{meal} ones', f'for {meal} please'):
            return dict(previous, meal=meal, exclude=[])
    return None


def recommend(engine, intent, profile=None):
    foods = engine.food.copy()
    foods = foods[~foods.food_name.isin(intent.get('exclude', []))]
    diets = set(intent.get('diets', [])) | set((profile or {}).get('diets', []))
    blocked = set().union(*(DIET_TAGS.get(d, set()) for d in diets))
    if blocked:
        foods = foods[foods.tags.map(lambda tags: not bool(set(tags) & blocked))]
    meal = intent.get('meal')
    if meal:
        foods = foods[foods.category.isin(MEALS[meal])]
    elif not intent.get('high_protein'):
        foods = foods[foods.category.isin(('Breakfast', 'Main Dish', 'Snack'))]
    if not intent.get('supplements'):
        foods = foods[~foods.food_name.str.contains(SUPPLEMENT, na=False)]
    if intent.get('high_protein'):
        foods = foods[foods.protein_g >= 10].copy()
        foods['_density'] = foods.protein_g / foods.calories.clip(lower=1)
        foods = foods.sort_values(['_density', 'protein_g'], ascending=False)
        if intent.get('low_calorie'):
            foods = foods.sort_values('calories', kind='stable')
    elif intent.get('low_calorie'):
        foods = foods.sort_values('calories')
    else:
        foods = foods.sort_values(['category', 'food_name'])
    if foods.empty:
        return ('I could not find a catalog option that meets those filters. '
                'Try a different meal or preference.', [])
    label = (('Lower-calorie ' if intent.get('low_calorie') else '') +
             ('high-protein ' if intent.get('high_protein') else '') + (meal or 'food') + ' options')
    lines, sources = [f'**{label.title()}**'], []
    for row in foods.head(6).itertuples():
        lines.append(f'- **{row.food_name}** · {row.serving_size} · '
                     f'{row.protein_g:g} g protein · {row.calories:g} kcal')
        sources.append((f'Food · {row.food_name}', str(row.source)))
    lines.append('Values are catalog estimates for the listed servings.')
    if diets:
        lines.append('Diet filters use inferred tags. Check ingredients for allergies.')
    return '\n'.join(lines), sources
