# 🚀 [Tips Hindawi](https://www.tipshindawi.com/) Challenge (June–July) 2026

This repository is my official submission for the **Tips Hindawi Challenge (June–July) 2026**.

## 👤 Participant

| Field | Value |
| --- | --- |
| Full Name | Adham Mohamed Eissa |
| Project Name | Egyptian Gym & Nutrition Assistant (GYMBOT) |
| GitHub Username | [Adhameissa](https://github.com/Adhameissa) |
| Challenge Batch | June–July 2026 |
| Training Program | Large Language Models (LLMs) Program |
| Organization | [Edrak for Ai](https://edrak4ai.com/en) |

## 📖 Project Overview

GYMBOT is a Streamlit fitness and nutrition assistant built around Egyptian foods and practical training plans. Python calculates profile targets, meals, and workouts from the project CSV files. The chat retrieves matching food, exercise, training guide, and Gym Book passages. An optional Groq connection phrases answers using the retrieved context.

## ✨ Features

- Calculate daily calorie, protein, carbohydrate, fat, and fiber targets from a profile.
- Build weekly training plans with two working sets per exercise, distributed across eligible sessions and complementary movement patterns. Goals, experience, equipment, and sore areas influence the plan.
- Generate Egyptian meal plans with dietary filters inferred from food names and descriptions.
- Swap foods, shuffle a day or week, and download meal, shopping, and training CSVs.
- Ask about foods, exercises, splits, intensity, the Gym Book, or the current plan. Split aliases such as PPL and Arnold resolve to their matching plans.
- Keep chat history during the Streamlit session and show the sources used for answers.
- Answer explicit nutrient quantities and food comparisons in Python, with comparable per-100-g values when portions are unspecified.
- Look up food definitions and bare catalog names, with common spellings in `data/food_glossary.csv`. A small spelling correction handles clear single-word matches. Broad food categories prompt for a specific preparation.
- Match incomplete food and exercise names, plurals and common misspellings. Short queries can show several catalog options, with preparation-specific values. Ask for a specific version to see details.
- Explain training terms such as intensity and interpret day counts written as words or digits.
- Route pain, allergy and crash-diet questions before retrieval. Unsupported questions receive a data-not-found response.
- Use optional multilingual embeddings with BM25 rank fusion for general retrieval, and optional Groq extraction for nutrition questions.
- Request food suggestions by meal, protein or dietary preference. Follow up with “more” or “vegetarian ones” to refine the current suggestions.
- Use the optional Groq tool-calling agent for multi-part questions and requests
  that local catalog handlers cannot resolve. Direct matches and follow-ups
  retain the local answers and calculations.
- Order compound movements before isolation and core work. View weekly sets by day, exercise patterns, rest and effort in Training.

## 🛠️ Technologies Used

- Python and Streamlit for the application
- pandas for loading and processing the datasets
- BM25 retrieval through `rank-bm25` for relevant source rows and passages
- Quantized multilingual MiniLM with ONNX Runtime and reciprocal-rank fusion
- PyPDF2 for indexing the Gym Book
- LangChain’s OpenAI-compatible client for optional Groq responses
- python-dotenv for local configuration

## ⚙️ Installation

Use Python 3.10 or newer. Clone the repository and install the dependencies.

```bash
git clone https://github.com/Adhameissa/Egyptian-Gymbot-with-RAG.git
cd Egyptian-Gymbot-with-RAG
python -m pip install -r requirements.txt
```

For hybrid retrieval, download the quantized multilingual encoder once into the local cache.

```bash
python -m src.hybrid --download
```

This downloads the ONNX AVX2 encoder and tokenizer without loading PyTorch weights.
The quantized export reduces memory use on compatible x64 CPUs. If it cannot
run on your machine, the app falls back to BM25. You can force that mode with
`GYMBOT_RETRIEVAL=bm25`.

On Windows, an error 1455 indicates insufficient committed memory. If other
programs also encounter it, check the Windows virtual-memory settings and
consider a system-managed paging file with sufficient free disk space.

The default `GYMBOT_RETRIEVAL=auto` uses the cached model when available and falls back to BM25 when it is unavailable. Set `GYMBOT_RETRIEVAL=bm25` to force lexical retrieval. The first hybrid query builds the local document embeddings and can take longer.

To enable Groq, create a `.env` file in the project root.

```dotenv
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

The model setting is optional. The default Groq adapter uses the OpenAI-compatible
SDK to avoid loading local ML frameworks. Set `GYMBOT_LLM_BACKEND=langchain`
to use the optional LangChain adapter. Without a key, local answers and plans
remain available. Groq requests can include the current profile, plan, question,
and retrieved passages as context. Use **Ask → Groq connection** to check the
configured provider, or run `python test_groq_live.py` for a live text and
structured-output check.

Start the app.

```bash
python -m streamlit run app.py
```

## 🚀 Usage

1. Open the local URL printed by Streamlit.
2. Set your profile, training location, goal, experience, available days, food restrictions, and any sore areas in the sidebar.
3. Select **Build my plan** and explore the **Meals** and **Training** views.
4. Use **Ask** for questions such as “What are the calories in koshari?”, “Push pull leg plan”, or “What should I train on Day 2?”
5. Use the shuffle, swap, and download controls to adjust or export the plan.

## 📸 Demo

The screenshots were captured from the running Streamlit app. Meals use the
default home profile. Training and chat use a four-day intermediate gym profile.

### Meal planning

![Meal targets and Egyptian meal plan](docs/screenshots/meals.png)

### Training planning

![Full-body training plan and weekly volume](docs/screenshots/training.png)

### Chat with the saved plan

![Chat answering a question about Day 2 with its source](docs/screenshots/chat.png)

## 📈 Results

The planner uses a 62-entry curated exercise list with movement patterns,
two-set working blocks, weekly direct-set budgets and rest periods. See the
[planning policy](docs/planning-policy.md) for assumptions, evidence and limits.
Personalized plans are withheld for minors and users reporting relevant medical
conditions. Independent professional review is needed before public deployment.
The merged catalog currently has 265 distinct food names, of which 199 have an
unrecorded source. Treat those values as estimates. Dietary tags are inferred and
cannot verify allergens or cross-contact. Review provenance and ingredients before
using the catalog for public nutrition guidance.

The catalog includes foods, exercises, training guides, recipes, and Gym Book chunks. The local regression checks include 10 scripted chat questions, 55 scenarios, 21 reported-behavior cases and 45 planning combinations.

### Retrieval evaluation

On the 40-question bilingual pilot set, raw BM25 Hit@5 was 47.5% and quantized ONNX hybrid Hit@5 was 62.5%. With bilingual query expansion, BM25 reached 95.0% and hybrid reached 97.5%. These are results on a small, hand-authored development set, not held-out performance. See [evaluation notes](eval/README.md) and the per-question CSVs.

Run the checks from the project root.

```bash
python test_engine.py
python test_fixes.py
python simulate_chat.py
python test_scenarios.py
python test_reported_cases.py
python test_production_plans.py
python test_training_distribution.py
python test_understanding.py
python test_recommendations.py
python test_agent.py
python test_llm_intent.py
python evaluate_retrieval.py
python evaluate_retrieval.py --expanded
```

`test_engine.py` checks targets, equipment, volume caps, diet tags, and search routing. `test_fixes.py` covers safety and chat regressions. `simulate_chat.py` prints sample conversations. `test_scenarios.py` covers split aliases, source retrieval, profile constraints, and plan balance. `test_production_plans.py` checks 45 planning combinations. `test_training_distribution.py` checks 90 combinations of split, equipment and experience. `test_llm_intent.py` tests the optional model integration with a mock provider.

For a browser smoke test, install the development dependency and Chromium, then run the test. It starts and stops its own Streamlit server and checks navigation, chat, downloads and restricted profiles.

```bash
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python test_ui_smoke.py
```

Set `GYMBOT_CHROME_PATH` to use an existing Chrome executable. The browser test runs without a Groq key. Live provider responses require a separate check with your own key.

The evaluation commands require the downloaded multilingual model. They compare both retrievers on the same corpus.

## 🔮 Future Improvements

- Expand the reviewed bodyweight exercise catalog, especially for shoulder work.
- Add ingredient-level allergen information and clearer data provenance for composite dishes.
- Expand the bilingual evaluation with held-out questions and human review.

## 📚 About the Challenge

This project was developed as part of the [Tips Hindawi](https://www.tipshindawi.com/) **Challenge (June–July) 2026**.

Tips Hindawi is the internships department of [Edrak for Ai](https://edrak4ai.com/en). The challenge encourages participants to build real-world projects, apply practical skills, and showcase their work through GitHub. Visit [Tips Hindawi](https://www.tipshindawi.com/) for challenge and training information.

## Data and Planning

CSV files in `data/` supply the planning data. `food.csv`, `food_extra.csv`, and `food_web.csv` contain servings and macros. `exercises.csv`, `exercises_extra.csv`, and `exercises_web.csv` contain muscles, equipment, difficulty, and instructions. Split and day tables define session focuses. `planner_exercises.csv` maps exercises to movement patterns, and the volume table bounds weekly sets. The intensity and frequency tables remain available for guidance and lookup. `recipes.csv` is searchable with foods, and `Gym Book.pdf` is chunked for search.

The meal planner uses familiar combinations such as ful, eggs, cheese, and baladi bread for breakfast. Lunch and dinner pair a main dish with a staple and vegetables when the catalog permits. Portion sizes are adjusted against calorie, protein, fat, and fiber targets. The approach draws on the [WHO Eastern Mediterranean food habits paper](https://applications.emro.who.int/emhj/1006/10_6_2004_898_915.pdf), [urban Egyptian dietary pattern study](https://pmc.ncbi.nlm.nih.gov/articles/PMC6964731/), and [OECD nutrition overview for Egypt](https://www.oecd.org/en/publications/policies-for-the-future-of-farming-and-food-in-egypt_cab0cefd-en/full-report/strengthening-food-security-and-nutrition-in-egypt_8c70f45d.html).

Ingredient-level entries are attributed in the `source` column to [USDA FoodData Central](https://fdc.nal.usda.gov/api-guide/). Composite Egyptian dishes remain estimates because recipes and oil quantities vary.

The [USDA SR Legacy download](https://fdc.nal.usda.gov/download-datasets/) supplies 40 explicitly mapped catalog references in `data/usda_reference.csv`. Ten common dishes use assumed ingredient weights recorded in `data/recipe_ingredients.csv`. These are project recipe estimates. Other rows with unrecorded sources are labeled accordingly. To reproduce the mapped values, download the April 2018 SR Legacy CSV archive and run `python tools/import_usda.py path/to/archive.zip`.

For nutrition questions, the optional LangChain client can extract a structured intent and quantities. The application validates food names and units and calculates values in Python. Direct handlers and the local fallback work without Groq. A configured provider receives the question, and general generation can also receive the saved plan and retrieved context.

Workout prescriptions distribute two working sets per exercise across eligible sessions and complementary patterns. Weekly sets stay within the volume table. See the [planning policy](docs/planning-policy.md) for the evidence, assumptions, and limitations.

## Project Structure

- `app.py` contains the Streamlit profile, meal, training, and chat screens.
- `src/engine.py` contains targets, meal generation, catalog lookups, BM25 retrieval, and Gym Book indexing.
- `src/training_distribution.py` allocates working sets across sessions and movement patterns.
- `src/smart.py` handles chat intent routing, split aliases, exercise filtering, and plan checks.
- `data/` contains the editable CSV datasets and Gym Book PDF.

Nutrition values are estimates. Diet tags cannot guarantee allergen safety. Plans provide general fitness guidance and should be adjusted for individual needs and medical conditions.

## 📄 License

This project is shared for educational and portfolio purposes.
