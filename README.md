# Egyptian Gym & Nutrition Assistant

GYMBOT is a Streamlit fitness and nutrition assistant built around Egyptian foods and practical training plans. Profile targets, meals, and workouts are calculated in Python from the CSV files. Questions are answered from those files and the Gym Book, with Groq used only to phrase the retrieved notes.

## Features

- Profile-based weekly training and daily calorie, protein, carb, fat, and fiber targets
- Training days affect the calorie estimate, and a medical flag blocks a deficit or surplus
- Workout splits, intensity, and weekly set targets come from the planning CSVs
- Goal changes rep range and rest; level and equipment decide which exercises are used
- Egyptian meals with diet tags inferred from names and descriptions
- Swap a food, shuffle a day or the week, and download the meals, shopping list, or training plan
- Separate search over foods, exercises, training guides, and the Gym Book
- Chat keeps the thread and can see the current plan
- Split aliases such as PPL and Arnold route to the matching table-backed plan
- Exercise and food questions use exact catalog rows; general questions retrieve source rows before an optional Groq phrasing step

## Run locally

Use Python 3.10 or newer.

```bash
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```dotenv
GROQ_API_KEY=your_groq_api_key
# Optional; defaults to llama-3.3-70b-versatile
GROQ_MODEL=llama-3.3-70b-versatile
```

Then run:

```bash
streamlit run app.py
```

The app still builds plans when no Groq key is set; Ask then shows the closest data rows. Run the local checks with:

```bash
py -3 test_engine.py
py -3 test_fixes.py
py -3 simulate_chat.py
py -3 test_scenarios.py
```

`test_engine.py` checks targets, equipment, volume caps, diet tags, and search routing. `test_fixes.py` covers safety and chat regressions. `simulate_chat.py` prints representative conversations. `test_scenarios.py` exercises split aliases, profile constraints, source retrieval, and plan balance across 55 scenarios.

## Data

CSV files in `data/` are the source of truth. `food.csv`, `food_extra.csv`, and `food_web.csv` supply servings and macros. `exercises.csv`, `exercises_extra.csv`, and `exercises_web.csv` supply muscles, equipment, difficulty, and instructions. `workout_splits.csv`, `workout_plan_days.csv`, `intensity_guidelines.csv`, `muscle_group_volume.csv`, and `training_frequency.csv` drive the weekly training plan. `recipes.csv` is searchable with foods. `Gym Book.pdf` is chunked for search.

Diet tags are inferred from food names and descriptions. They are a filter, not an allergen guarantee.

## Egyptian meal planning approach

The daily menu follows familiar meal combinations represented in the food catalog: breakfast choices such as ful, eggs, cheese, and baladi bread; lunch or dinner built from a main dish, rice/pasta/bread, and salad or vegetables; and a lighter dairy, fruit, or snack option. Portion sizes are adjusted against calorie, protein, fat, and fiber targets. The cultural structure is informed by research describing the place of bread, legumes, dairy, vegetables, and animal proteins in Egyptian diets, while the planner pairs staples with protein and vegetables rather than treating high staple intake as a health target. See the [WHO Eastern Mediterranean food habits paper](https://applications.emro.who.int/emhj/1006/10_6_2004_898_915.pdf), [urban Egyptian dietary pattern study](https://pmc.ncbi.nlm.nih.gov/articles/PMC6964731/), and [OECD nutrition overview for Egypt](https://www.oecd.org/en/publications/policies-for-the-future-of-farming-and-food-in-egypt_cab0cefd-en/full-report/strengthening-food-security-and-nutrition-in-egypt_8c70f45d.html).

The food catalog includes plain cooked legumes, chicken and tuna, whole grains, oats, fresh produce, and measured snack options. Added ingredient-level entries are attributed in the `source` column to [USDA FoodData Central](https://fdc.nal.usda.gov/api-guide/); composite Egyptian dishes remain estimates from the project dataset because recipes and oil quantities vary.

Workout prescriptions use the split tables, then scale sets, reps, and rest from the intensity guide for the person's level and goal. Weekly sets are kept inside `muscle_group_volume.csv` when the available exercises allow it. These are practical defaults, not a clinical prescription. The rationale draws on the [2026 ACSM resistance training review](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/) and [WHO activity guidance](https://www.ncbi.nlm.nih.gov/sites/books/NBK566046/), which supports major-muscle strengthening on at least two days per week and recognizes home/bodyweight training options.

## Architecture

- `app.py`: Streamlit profile, meal and training screens, and chat history
- `src/engine.py`: profile targets, meal and workout generation, exact catalog lookups, BM25 retrieval, and Gym Book indexing
- `src/smart.py`: chat intent routing, split aliases, injury-aware exercise filtering, and plan checks
- `data/`: editable source datasets

## Notes

Nutrition values are estimates from the dataset. Plans are general fitness guidance and should be adjusted for allergies, medical conditions, and individual needs.
