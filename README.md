# Egyptian Gym & Nutrition Assistant (GYMBOT)

An AI-powered fitness and nutrition assistant tailored for Egyptian foods and common training splits. It runs as a Streamlit app, reads your CSV datasets, and uses Google's Gemini to answer questions, generate personalized workout/nutrition plans, and explore foods/exercises.

## Features

- Personalized dashboard with profile, quick stats, and recommendations
- One-click full workout + nutrition plan based on CSV data and your profile
- Q&A chat about exercises, splits, foods, calories, and intensity guidelines
- Nutrition Center: filter/search foods, meal nutrition calculator, and data explorer
- Simple RAG over CSVs (TF‑IDF) for relevant foods/exercises
- Optional PDF snippet extraction from `data/Gym Book.pdf`

## Project Structure

```
.
├─ app.py                # Main Streamlit app
├─ src/
│  ├─ chatbot.py         # Core bot logic (Gemini + CSV + RAG)
│  ├─ data_processor.py  # Loads/normalizes CSV datasets
│  ├─ simple_rag.py      # TF‑IDF retrieval over foods/exercises
│  ├─ meal_planner.py    # Rule-based meal planner
│  ├─ nutrition_calculator.py
│  └─ utils.py           # Plotly helpers, charts, calculators
├─ data/                 # CSVs and optional Gym Book PDF
│  ├─ exercises.csv
│  ├─ food.csv
│  ├─ workout_splits.csv (optional)
│  ├─ workout_plan_days.csv (optional)
│  ├─ intensity_guidelines.csv (optional)
│  ├─ muscle_group_volume.csv (optional)
│  └─ training_frequency.csv (optional)
├─ chroma_db/            # (not required for current version)
├─ test_app.py           # Simple Streamlit smoke test
├─ test_exact_data.py    # CLI test for exact profile
├─ requirements.txt
└─ README.md
```

## Requirements

- Python 3.10+
- Google Gemini API key
- CSV data files in `data/` (see below)

Install Python dependencies:

```bash
pip install -r requirements.txt
```

## Environment Setup

Create a `.env` file in the project root with your Gemini key:

```
GOOGLE_API_KEY=your_gemini_api_key_here
```

Tip: You can verify your key and see available models by running:

```bash
python check_models.py
```

## Data Setup (CSV files)

Place your CSV files in the `data/` directory. Minimum recommended:

- `food.csv` — columns like: `food_name, category, serving_size, calories, protein_g, carbs_g, fat_g, fiber_g, description`
- `exercises.csv` — columns like: `exercise_name, muscle_group, equipment, difficulty, reps_range, sets_beginner, sets_intermediate, sets_advanced, instructions, exercise_type`

Optional (improves plans and Q&A):

- `workout_splits.csv`
- `workout_plan_days.csv`
- `intensity_guidelines.csv`
- `muscle_group_volume.csv`
- `training_frequency.csv`
- `Gym Book.pdf` (for optional snippet extraction)

The app is defensive and will fall back to reasonable defaults if some CSVs are missing.

## How to Run

Start the main app:

```bash
streamlit run app.py
```

Test app quick check:

```bash
streamlit run test_app.py
```

Exact-data CLI test:

```bash
python test_exact_data.py
```

Then open the Streamlit UI (it prints a local URL). Configure your profile in the sidebar and explore the tabs: Dashboard, Personalized Plan, Ask Questions, Nutrition Center.

## What the Bot Does

- Reads your profile (age, gender, height, weight, experience, goal, equipment, available days)
- Loads CSVs into dataframes and builds TF‑IDF indices for fast lookups
- Calculates TDEE and derives calorie/protein targets per goal
- Generates a weekly workout split (uses `workout_plan_days.csv` when available, otherwise a robust fallback)
- Creates a realistic daily meal plan with serving sizes using only foods from `food.csv`
- Answers questions using a blend of:
  - CSV data lookups (foods, exercises, intensity)
  - Simple RAG over CSVs for relevant items
  - Gemini for phrasing and additional context

## Troubleshooting

If initialization fails:
- Ensure `.env` has `GOOGLE_API_KEY`
- Verify `data/food.csv` and `data/exercises.csv` exist and are readable
- Reinstall dependencies: `pip install --upgrade -r requirements.txt`

If PDF extraction is needed, ensure `PyPDF2` is installed and `data/Gym Book.pdf` is present.

If plots don’t render, ensure `plotly` is installed.

## Notes

- This project focuses on Egyptian cuisine naming; ensure your `food.csv` uses the same names the app expects or adapt accordingly.
- No external vector DB is required; the included RAG is TF‑IDF based.
- The app is designed to work fully offline except for Gemini API calls.

---

Made with 💪 for fitness and good Egyptian food.
