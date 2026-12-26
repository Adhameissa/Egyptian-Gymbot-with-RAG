"""Optional LangChain intent extraction. All arithmetic stays in Python."""
import os
import re
from typing import Literal

from pydantic import BaseModel, Field
from .query_tools import food_entities, normalize, NUTRIENTS, matches


class Portion(BaseModel):
    food: str = Field(description='Exact catalog food name explicitly mentioned by the user')
    quantity: float = Field(default=1, description='Number of servings, grams, or eggs')
    unit: Literal['serving', 'g', 'egg'] = 'serving'


class FoodIntent(BaseModel):
    intent: Literal['nutrition', 'compare', 'other']
    nutrient: Literal['protein', 'calories', 'carbs', 'fat', 'fiber'] = 'protein'
    portions: list[Portion] = Field(default_factory=list)


def extract_food_intent(query, food):
    """Return validated model extraction, or None to use the local handler.

    Only explicitly matched catalog entities are accepted. A model cannot
    introduce a food, invent a unit conversion, or calculate nutrient values.
    """
    if not os.getenv('GROQ_API_KEY'):
        return None
    entities = food_entities(query, food)
    allowed = {name for _, _, name in entities}
    if not allowed:
        return None
    try:
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(api_key=os.environ['GROQ_API_KEY'],
                         base_url='https://api.groq.com/openai/v1',
                         model=os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile'),
                         temperature=0)
        extractor = llm.with_structured_output(FoodIntent, method='function_calling')
        result = extractor.invoke([
            ('system', 'Extract the food nutrition intent and explicitly stated portions. '
             'Use only these exact food names: ' + ', '.join(sorted(allowed)) +
             '. Use serving when no amount is stated. Use egg only for a count of eggs. '
             'Return other if the question is not about nutrition or comparison.'),
            ('human', query),
        ])
    except Exception:
        # The local parser remains available if the provider is unavailable.
        return None
    if result.intent == 'other' or not result.portions or len(result.portions) > 4:
        return None
    q = normalize(query)
    requested = {n for n, words in NUTRIENTS.items() if any(matches(q, w) for w in words)}
    if len(requested) != 1 or result.nutrient not in requested:
        return None
    if {p.food for p in result.portions} != allowed or len(result.portions) != len(allowed):
        return None
    if re.search(r'\b(?:compare|more|higher|less|lower|versus|vs|which)\b|قارن|اكتر|اعلى', q) and len(allowed) > 1:
        if result.intent != 'compare':
            return None
    explicit_amount = bool(re.search(r'\d|\b(?:one|two|three|four|five|half|pair|couple)\b|اتنين|اثنين|تلاتة|ثلاثة|واحد', q))
    if any(p.food not in allowed or not 0 < p.quantity <= (5000 if p.unit == 'g' else 20)
           or (not explicit_amount and (p.quantity != 1 or p.unit != 'serving'))
           or (p.unit == 'egg' and p.food != 'Boiled Eggs')
           for p in result.portions):
        return None
    return result


def calculate_intent(intent, food):
    """Calculate a validated extraction using catalog values."""
    rows = food.set_index('food_name')
    column = {'protein': 'protein_g', 'calories': 'calories', 'carbs': 'carbs_g',
              'fat': 'fat_g', 'fiber': 'fiber_g'}[intent.nutrient]
    lines, sources, values = [], [], []
    for portion in intent.portions:
        row = rows.loc[portion.food]
        serving = str(row.serving_size)
        factor, label = portion.quantity, f'{portion.quantity:g} serving(s), {serving} each'
        if portion.unit in ('g', 'egg'):
            grams = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*g\s*', serving, re.I)
            if not grams:
                return None
            weight = portion.quantity * (50 if portion.unit == 'egg' else 1)
            factor = weight / float(grams[1])
            label = f'{weight:g} g'
            if portion.unit == 'egg':
                label = f'{portion.quantity:g} eggs (~{weight:g} g)'
        value = float(row[column]) * factor
        values.append((portion.food, value))
        unit = ' kcal' if intent.nutrient == 'calories' else ' g'
        lines.append(f'**{portion.food}** ({label}) · {intent.nutrient.title()}: {value:.1f}{unit}')
        sources.append((f'Food · {portion.food}', f'Catalog serving: {serving}; {row.get("source", "source unrecorded")}'))
    if intent.intent == 'compare' and len(values) > 1:
        best = max(values, key=lambda x: x[1])
        lines.append(f'{best[0]} has the higher value for the stated portions.')
    return '\n'.join(lines), sources
