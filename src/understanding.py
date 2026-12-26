"""Catalog-aware answers for incomplete food and exercise names."""
import re
from .phrase_matching import subject, tokens, catalog_suggestions
from .query_tools import normalize, definition_reply


INTENSITY_EXPLANATION = (
    "**Training intensity** describes how demanding an exercise is. In resistance "
    "training, load can be expressed as a percentage of your one-repetition maximum, "
    "and effort can be described by repetitions in reserve (RIR). "
    "A set with 2 RIR ends when you could perform about two more controlled reps. "
    "The project's low, moderate and high labels are broad programming categories. "
    "Actual effort depends on the load and how close you go to failure."
)


def intensity_definition(query):
    term = subject(query)
    if term in ('intensity', 'training intensity', 'workout intensity',
                'exercise intensity', 'what is intensity in training'):
        return INTENSITY_EXPLANATION, [('Training glossary · Intensity', 'Planning terminology')]
    return None


def food_overview(engine, query):
    term = subject(query)
    ts = tokens(term)
    if not ts or len(ts) > 5:
        return None
    # Let the existing quantity, comparison and recipe handlers own those intents.
    if re.search(r'\b(?:calories|protein|carbs|fat|fiber|nutrition|compare|recipe|cook|make|how|why)\b', normalize(query)):
        return None
    if term == 'egg' or term == 'eggs' or term in ('بيض', 'البيض'):
        names = [n for n in engine.food.food_name
                 if re.search(r'\beggs?\b|omelet|omelette|shakshouka|eggah', normalize(n))
                 and not re.search(r'eggplant|egg white|, 2 eggs', normalize(n))]
        preferred = ['Boiled Eggs', 'Scrambled Eggs with Tomatoes', 'Omelet with Vegetables',
                     'Cheese Omelet', 'Shakshouka', 'Eggah']
        names = list(dict.fromkeys([n for n in preferred if n in set(names)] + names))
        return _food_choices(engine, names, 'Egg options in the catalog', limit=len(names))
    # Match every meaningful word, including preparation and ingredients.
    # A partial preparation match is offered as an alternative, never as an exact recipe.
    names = list(engine.food.food_name)
    ranked = catalog_suggestions(query, names, limit=6)
    if not ranked:
        return None
    exact = definition_reply(query, engine.food, engine.food_glossary)
    if exact:
        return None
    if len(ranked) == 1 and set(tokens(term)) == set(tokens(ranked[0])):
        return engine._exact_food(ranked[0])
    return _food_choices(engine, ranked, 'Related catalog foods', limit=5)


def _food_choices(engine, names, title, limit=5):
    if not names:
        return None
    rows = engine.food.set_index('food_name')
    lines = [f"**{title}**"]
    sources = []
    for name in names[:limit]:
        row = rows.loc[name]
        lines.append(f"- **{name}** · {row.serving_size} · {row.calories:g} kcal · "
                     f"{row.protein_g:g} g protein")
        if len(names) == 1:
            lines.append(str(row.description))
        sources.append((f'Food · {name}', str(row.get('source', ''))))
    lines.append('Ask for a specific preparation or its nutrition for more detail.')
    return '\n'.join(lines), sources


def exercise_overview(engine, query):
    term = subject(query)
    if not term or len(tokens(term)) > 6:
        return None
    names = list(engine.ex.exercise_name)
    ranked = catalog_suggestions(query, names, limit=8)
    if not ranked:
        return None
    # An exact name takes precedence over its variants.
    exact = next((n for n in ranked if normalize(n) == term), None)
    if exact:
        return engine._exact_exercise(exact)
    if not re.search(r'\b(?:press|squat|deadlift|row|curl|extension|pulldown|plank|lunge|raise|pushup|pullup|exercise)\b', term) and not (
        ranked and any(t in ('leg', 'bench', 'shoulder', 'tricep', 'bicep') for t in tokens(term))
    ):
        return None
    # Prefer the curated catalog for common ambiguous names.
    curated = set(engine.planner_exercises.exercise_name)
    candidates = [n for n in ranked if n in curated]
    if term == 'bench press':
        candidates = [n for n in ('Barbell Bench Press', 'Dumbbell Bench Press') if n in names]
    if not candidates:
        candidates = ranked[:3]
    if len(candidates) == 1:
        return engine._exact_exercise(candidates[0])
    lines = ['**Matching exercises**']
    sources = []
    for name in candidates[:5]:
        row = engine.ex[engine.ex.exercise_name == name].iloc[0]
        lines.append(f"- **{name}** · {row.muscle_group} · {row.equipment}")
        sources.append((f'Exercise · {name}', str(row.instructions)[:200]))
    lines.append('Ask for a specific version for instructions.')
    return '\n'.join(lines), sources
