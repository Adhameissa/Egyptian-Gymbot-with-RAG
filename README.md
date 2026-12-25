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
- Build weekly training plans using split, intensity, frequency, and volume tables. Goals, experience, equipment, and sore areas influence the plan.
- Generate Egyptian meal plans with dietary filters inferred from food names and descriptions.
- Swap foods, shuffle a day or week, and download meal, shopping, and training CSVs.
- Ask about foods, exercises, splits, intensity, the Gym Book, or the current plan. Split aliases such as PPL and Arnold resolve to their matching plans.
- Keep chat history during the Streamlit session and show the sources used for answers.

## 🛠️ Technologies Used

- Python and Streamlit for the application
- pandas for loading and processing the datasets
- BM25 retrieval through `rank-bm25` for relevant source rows and passages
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

To enable Groq phrasing, create a `.env` file in the project root.

```dotenv
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

The model setting is optional. Without a Groq key, the app still builds plans and shows matching data rows in Ask. Groq requests can include the current profile, plan, question, and retrieved passages as context.

Start the app.

```bash
python -m streamlit run app.py
```

## 🚀 Usage

1. Open the local URL printed by Streamlit.
2. Set your profile, training location, goal, experience, available days, food restrictions, and any sore areas in the sidebar.
3. Select **Build my plan** and explore the **Meals** and **Training** tabs.
4. Use **Ask** for questions such as “What are the calories in koshari?”, “Push pull leg plan”, or “What should I train on Day 2?”
5. Use the shuffle, swap, and download controls to adjust or export the plan.

## 📸 Demo

The following screenshots were captured from the running Streamlit app using the default home profile.

### Meal planning

![Meal targets and Egyptian meal plan](docs/screenshots/meals.png)

### Training planning

![Full-body training plan and weekly volume](docs/screenshots/training.png)

### Chat with the saved plan

![Chat answering a question about Day 2 with its source](docs/screenshots/chat.png)

## 📈 Results

The current dataset indexes 265 foods, 487 exercises, training guides, recipes, and 187 Gym Book chunks. The local regression checks passed, including 10/10 scripted chat questions and 55 additional scenarios covering routing, profile limits, diet tags, and plan balance.

Run the checks from the project root.

```bash
python test_engine.py
python test_fixes.py
python simulate_chat.py
python test_scenarios.py
```

`test_engine.py` checks targets, equipment, volume caps, diet tags, and search routing. `test_fixes.py` covers safety and chat regressions. `simulate_chat.py` prints sample conversations. `test_scenarios.py` covers split aliases, source retrieval, profile constraints, and plan balance.

## 🔮 Future Improvements

- Expand the reviewed bodyweight exercise catalog, especially for shoulder work.
- Add ingredient-level allergen information and clearer data provenance for composite dishes.
- Add screenshots or a short recorded walkthrough of the app.

## 📚 About the Challenge

This project was developed as part of the [Tips Hindawi](https://www.tipshindawi.com/) **Challenge (June–July) 2026**.

Tips Hindawi is the internships department of [Edrak for Ai](https://edrak4ai.com/en). The challenge encourages participants to build real-world projects, apply practical skills, and showcase their work through GitHub. Visit [Tips Hindawi](https://www.tipshindawi.com/) for challenge and training information.

## Data and Planning

CSV files in `data/` supply the planning data. `food.csv`, `food_extra.csv`, and `food_web.csv` contain servings and macros. `exercises.csv`, `exercises_extra.csv`, and `exercises_web.csv` contain muscles, equipment, difficulty, and instructions. The workout split, plan day, intensity, volume, and frequency CSVs drive training plans. `recipes.csv` is searchable with foods, and `Gym Book.pdf` is chunked for search.

The meal planner uses familiar combinations such as ful, eggs, cheese, and baladi bread for breakfast. Lunch and dinner pair a main dish with a staple and vegetables when the catalog permits. Portion sizes are adjusted against calorie, protein, fat, and fiber targets. The approach draws on the [WHO Eastern Mediterranean food habits paper](https://applications.emro.who.int/emhj/1006/10_6_2004_898_915.pdf), [urban Egyptian dietary pattern study](https://pmc.ncbi.nlm.nih.gov/articles/PMC6964731/), and [OECD nutrition overview for Egypt](https://www.oecd.org/en/publications/policies-for-the-future-of-farming-and-food-in-egypt_cab0cefd-en/full-report/strengthening-food-security-and-nutrition-in-egypt_8c70f45d.html).

Ingredient-level entries are attributed in the `source` column to [USDA FoodData Central](https://fdc.nal.usda.gov/api-guide/). Composite Egyptian dishes remain estimates because recipes and oil quantities vary.

Workout prescriptions scale sets, reps, and rest from the intensity guide. Weekly sets stay within the volume table when available exercises allow it. The rationale draws on the [2026 ACSM resistance training review](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/) and [WHO activity guidance](https://www.ncbi.nlm.nih.gov/sites/books/NBK566046/).

## Project Structure

- `app.py` contains the Streamlit profile, meal, training, and chat screens.
- `src/engine.py` contains targets, meal and workout generation, catalog lookups, BM25 retrieval, and Gym Book indexing.
- `src/smart.py` handles chat intent routing, split aliases, exercise filtering, and plan checks.
- `data/` contains the editable CSV datasets and Gym Book PDF.

Nutrition values are estimates. Diet tags cannot guarantee allergen safety. Plans provide general fitness guidance and should be adjusted for individual needs and medical conditions.

## 📄 License

This project is shared for educational and portfolio purposes.
