"""Refresh selected catalog rows from the USDA SR Legacy CSV archive.

Download the April 2018 CSV archive from
https://fdc.nal.usda.gov/download-datasets/ and pass its path as the argument.
Values are scaled from the USDA 100 g basis to the catalog serving in grams.
Only explicitly mapped foods are updated. The reference CSV records the
preparation used, which may differ from a local recipe.
"""
import csv
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FOODS = {
    'Boiled Eggs': 173424, 'Spinach (cooked)': 168463,
    'Tomato (fresh)': 170457, 'Cucumber (fresh)': 168409,
    'Banana': 173944, 'Apple': 171688, 'Orange': 169097,
    'Cooked Lentils (plain)': 172421, 'Cooked Fava Beans (plain)': 173753,
    'Cooked Chickpeas (plain)': 173757, 'Brown Rice (cooked)': 169704,
    'Plain Boiled Rice': 168878, 'Plain White Pasta': 169737,
    'Couscous': 169700, 'Sweet Potatoes (Roasted)': 168483,
    'Potato (baked with skin)': 170434, 'Whole Wheat Bread': 172688,
    'White Bread': 174924, 'Pita Bread': 172816, 'Olive Oil': 171413,
    'White Sugar': 169655, 'Flour (White)': 168894,
    'Semolina (Solet)': 168933, 'Greek Yogurt': 170903,
    'Plain Low-fat Yogurt': 170886, 'Roasted Peanuts (unsalted)': 173806,
    'Sunflower Seeds': 170563, 'Popcorn': 167959, 'Dates': 168191,
    'Rolled Oats (dry)': 169705, 'Roasted Chicken Breast (skinless)': 171477,
    'Canned Tuna in Water (drained)': 171986, 'Boiled Corn': 169999,
    'Milk': 171265, 'Orange Juice': 169098, 'Coffee (Black)': 171881,
    'Green Tea': 171917, 'Brown Lentils': 172420, 'Chickpeas': 173756,
    'White Beans': 175202,
}
NUTRIENTS = {1008: 'calories', 1003: 'protein_g', 1005: 'carbs_g',
             1004: 'fat_g', 1079: 'fiber_g'}
# Assumed edible ingredient weights in grams, summing to the catalog serving.
# These are project recipes, not USDA measurements of the finished dishes.
RECIPES = {
    'Green Salad': [(170457, 45), (168409, 40), (170000, 15)],
    'Egyptian Salad': [(170457, 65), (168409, 50), (170000, 20), (167747, 10), (171413, 5)],
    'Beetroot Salad': [(168506, 140), (167747, 7), (169230, 3)],
    'Lentil Salad': [(172421, 120), (170000, 15), (170416, 5), (167747, 10)],
    'Vegetable Soup': [(171583, 150), (169339, 30), (169988, 20)],
    'Cucumber Yogurt Salad': [(170886, 75), (168409, 42), (169230, 3)],
    'Red Pasta (Macarona Bel Salsa)': [(169737, 150), (169074, 45), (171413, 5)],
    'Lentil with Rice and Onions': [(172421, 120), (168878, 150), (170000, 25), (171413, 5)],
    'Rice with Lentils': [(172421, 80), (168878, 115), (171413, 5)],
    'Rice with Chickpeas': [(173757, 45), (168878, 150), (171413, 5)],
}


def main(archive):
    with zipfile.ZipFile(archive) as z:
        prefix = next(n.rsplit('/', 1)[0] + '/' for n in z.namelist()
                      if n.endswith('/food.csv'))
        foods = pd.read_csv(z.open(prefix + 'food.csv')).set_index('fdc_id')
        nutrients = pd.read_csv(z.open(prefix + 'food_nutrient.csv'),
                                usecols=['fdc_id', 'nutrient_id', 'amount'])
        ids = set(FOODS.values()) | {fdc for items in RECIPES.values() for fdc, _ in items}
        nutrients = nutrients[nutrients.fdc_id.isin(ids) &
                          nutrients.nutrient_id.isin(NUTRIENTS)]
    values = nutrients.pivot(index='fdc_id', columns='nutrient_id', values='amount')
    path = ROOT / 'data/food.csv'
    catalog = pd.read_csv(path, keep_default_na=False)
    catalog[list(NUTRIENTS.values())] = catalog[list(NUTRIENTS.values())].astype(float)
    # Preserve the original source status of all other rows.
    catalog.loc[catalog.source.astype(str).str.strip().eq(''), 'source'] = (
        'Project estimate; original source unrecorded')
    reference = []
    for name, fdc in FOODS.items():
        ix = catalog.index[catalog.food_name.eq(name)]
        if not len(ix):
            raise ValueError(f'Catalog row not found: {name}')
        # The engine keeps the first occurrence of a duplicate food name.
        i = ix[0]
        serving = str(catalog.at[i, 'serving_size']).strip().lower()
        # Milliliters in this small set of beverages are treated as an
        # approximate gram equivalent. Record that assumption in the reference.
        if serving.endswith('g'):
            grams = float(serving[:-1].strip())
            basis = 'g'
        elif serving.endswith('ml'):
            grams = float(serving[:-2].strip())
            basis = 'ml approximated as g'
        else:
            raise ValueError(f'Unsupported serving {serving} for {name}')
        for nutrient, column in NUTRIENTS.items():
            amount = values.loc[fdc, nutrient]
            if pd.isna(amount):
                raise ValueError(f'Missing {column} for {fdc}')
            catalog.at[i, column] = round(float(amount) * grams / 100, 1)
        description = foods.loc[fdc, 'description']
        url = f'https://fdc.nal.usda.gov/food-details/{fdc}/nutrients'
        catalog.at[i, 'source'] = f'USDA SR Legacy {fdc}: {url}'
        base = str(catalog.at[i, 'description']).split(' USDA reference preparation:')[0]
        catalog.at[i, 'description'] = f'{base} USDA reference preparation: {description}.'
        reference.append({'food_name': name, 'fdc_id': fdc, 'usda_description': description,
                          'catalog_serving': serving, 'scaling_basis': basis, 'source': url})
    ingredients = []
    for name, recipe in RECIPES.items():
        ix = catalog.index[catalog.food_name.eq(name)]
        if not len(ix):
            raise ValueError(f'Recipe row not found: {name}')
        i = ix[0]
        serving = str(catalog.at[i, 'serving_size']).lower().strip()
        if not serving.endswith('g') or float(serving[:-1]) != sum(g for _, g in recipe):
            raise ValueError(f'Recipe weights do not match serving: {name}')
        for column in NUTRIENTS.values():
            nutrient = next(k for k, v in NUTRIENTS.items() if v == column)
            catalog.at[i, column] = round(sum(float(values.loc[fdc, nutrient]) * grams / 100
                                              for fdc, grams in recipe), 1)
        catalog.at[i, 'source'] = ('Project recipe estimate from USDA SR Legacy ingredients; '
                                    'see data/recipe_ingredients.csv')
        for fdc, grams in recipe:
            ingredients.append({'food_name': name, 'fdc_id': fdc, 'grams': grams,
                                'usda_description': foods.loc[fdc, 'description'],
                                'source': f'https://fdc.nal.usda.gov/food-details/{fdc}/nutrients'})
    catalog.to_csv(path, index=False, quoting=csv.QUOTE_MINIMAL)
    pd.DataFrame(reference).to_csv(ROOT / 'data/usda_reference.csv', index=False)
    pd.DataFrame(ingredients).to_csv(ROOT / 'data/recipe_ingredients.csv', index=False)
    print(f'Updated {len(reference)} reference rows and {len(RECIPES)} recipe estimates.')


if __name__ == '__main__':
    main(sys.argv[1])
