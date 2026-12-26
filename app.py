import json
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from src.engine import DIET, GYM_DEFAULT, Engine
from src.smart import SmartEngine as Engine
from src.agent import agent_reply

load_dotenv()
st.set_page_config(page_title="GymBot Egypt", page_icon="💪", layout="wide")
st.markdown("<style>.block-container{max-width:1100px}[data-testid=stMetric]{border:1px solid #8884;border-radius:12px;padding:12px}</style>", unsafe_allow_html=True)
engine = st.cache_resource(Engine)()
SHOW = ["Food", "Servings", "Serving size", "kcal", "Protein g", "Carbs g", "Fat g", "Fiber g"]
TRAIN_SHOW = ["Exercise", "Muscle", "Pattern", "Equipment", "Sets", "Reps", "Rest s", "Effort", "Tempo", "How"]

def signature(profile):
    body = dict(profile)
    body["diets"] = sorted(profile["diets"])
    body["equipment"] = sorted(profile["equipment"])
    return json.dumps(body, sort_keys=True, default=str)

def remember(profile):
    sig = signature(profile)
    if st.session_state.get("sig") != sig:
        st.session_state.sig = sig
        st.session_state.week = engine.meals(profile)
        st.session_state.training = engine.workouts(profile)
        st.session_state.nonce = 0

st.title("💪 GymBot Egypt")
st.caption("Egyptian food and training plans built from the project data. General guidance, not medical advice.")

with st.sidebar:
    st.subheader("About you")
    place = st.radio("Where do you train?", ["Home", "Home + dumbbells", "Gym"])
    with st.form("profile_form"):
        sex = st.radio("Sex", ["Male", "Female"], horizontal=True)
        age = st.number_input("Age", 13, 90, 25)
        weight = st.number_input("Weight (kg)", 35, 220, 70)
        height = st.number_input("Height (cm)", 130, 220, 170)
        goal = st.selectbox("Goal", ["Stay fit", "Lose weight", "Build muscle"])
        activity = st.selectbox("Daily activity", ["Mostly sitting", "Somewhat active", "Very active"])
        level = st.selectbox("Training level", ["Beginner", "Intermediate", "Advanced"])
        days = st.slider("Training days a week", 2, 6, 3)
        diets = st.multiselect("Food restrictions", list(DIET))
        sore = st.multiselect("Sore or injured area", ["Knee", "Lower back", "Shoulder"])
        likes = st.text_input("Foods you enjoy", placeholder="ful, chicken, rice")
        medical = st.checkbox("Pregnant, breastfeeding, or have a medical condition / eating disorder history")
        if place == "Gym":
            gear = st.multiselect("Equipment you can use", engine.equipment_options, default=[item for item in GYM_DEFAULT if item in engine.equipment_options])
        elif place == "Home + dumbbells":
            gear = ["Bodyweight", "Dumbbells"]
            st.caption("Home workouts use bodyweight and dumbbells.")
        else:
            gear = ["Bodyweight"]
            st.caption("Home workouts use bodyweight only.")
        submitted = st.form_submit_button("Build my plan", type="primary", width="stretch")

if "saved_profile" not in st.session_state or submitted:
    st.session_state.saved_profile = {
        "sex": sex, "age": int(age), "weight": int(weight), "height": int(height),
        "goal": goal, "activity": activity, "level": level, "days": int(days),
        "diets": list(diets), "likes": likes.strip(), "medical": bool(medical),
        "equipment": list(gear), "sore": list(sore),
    }
p = st.session_state.saved_profile
if p["age"] < 18 or p["medical"]:
    st.info("Personalized calorie and exercise plans are unavailable for this profile. "
            "Please discuss an appropriate plan with a qualified healthcare professional.")
    st.stop()
if not p["equipment"]:
    st.warning("Pick at least one kind of equipment and build the plan again.")
    st.stop()
remember(p)
goal_targets = engine.targets(p)
for note in goal_targets["notes"]:
    st.warning(note)
view = st.radio("View", ["🍽️ Meals", "🏋️ Training", "💬 Ask"], horizontal=True,
                label_visibility="collapsed", key="main_view")
if view == "🍽️ Meals":
    cols = st.columns(5)
    cols[0].metric("Calories", f"{goal_targets['kcal']} kcal")
    cols[1].metric("Protein", f"{goal_targets['protein']} g")
    cols[2].metric("Carbs", f"{goal_targets['carbs']} g")
    cols[3].metric("Fat", f"{goal_targets['fat']} g")
    cols[4].metric("Fiber", f"{goal_targets['fiber']} g")
    st.caption("Calories include your daily activity and how many days you train. Fat is a floor so the day does not drop too low.")
    week = st.session_state.week
    if st.button("Shuffle week"):
        st.session_state.nonce += 1
        for index in range(len(week)):
            engine.shuffle_day(p, week, index, st.session_state.nonce + index)
        st.rerun()
    for index, (tab, day) in enumerate(zip(st.tabs([f"Day {n}" for n in range(1, 8)]), week)):
        with tab:
            rows = [item for _, meal in day for item in meal]
            st.write(
                f"**This day:** {sum(item['kcal'] for item in rows)} kcal · "
                f"{sum(item['Protein g'] for item in rows):.0f} g protein · "
                f"{sum(item['Carbs g'] for item in rows):.0f} g carbs · "
                f"{sum(item['Fat g'] for item in rows):.0f} g fat · "
                f"{sum(item['Fiber g'] for item in rows):.0f} g fiber"
            )
            if st.button("Shuffle this day", key=f"shuffle-{index}"):
                st.session_state.nonce += 1
                engine.shuffle_day(p, week, index, st.session_state.nonce)
                st.rerun()
            for meal_index, (title, items) in enumerate(day):
                st.markdown(f"#### {title}")
                if not items:
                    st.caption("No foods matched this meal.")
                    continue
                st.dataframe(pd.DataFrame(items)[SHOW], hide_index=True, width="stretch")
                pick, action = st.columns([4, 1])
                food_name = pick.selectbox("Replace", [item["Food"] for item in items], key=f"swap-{st.session_state.nonce}-{index}-{meal_index}", label_visibility="collapsed")
                if action.button("Swap", key=f"swap-btn-{index}-{meal_index}"):
                    engine.swap(p, week, index, meal_index, food_name)
                    st.session_state.nonce += 1
                    st.rerun()
    if p["diets"]:
        st.info("Restrictions use tags inferred from food names and descriptions. Check ingredients yourself, especially for allergies.")
    with st.expander("Shopping list"):
        shop = pd.DataFrame(engine.shopping_list(week))
        st.dataframe(shop, hide_index=True, width="stretch")
        st.download_button("Download shopping list", shop.to_csv(index=False).encode("utf-8-sig"), "shopping_list.csv")
    flat = pd.DataFrame([{"Day": day_no, "Meal": title, **item} for day_no, day in enumerate(week, 1) for title, meal in day for item in meal])
    if "Role" in flat.columns:
        flat = flat.drop(columns=["Role"])
    st.download_button("Download week (CSV)", flat.to_csv(index=False).encode("utf-8-sig"), "meal_plan.csv")

if view == "🏋️ Training":
    training = st.session_state.training
    st.subheader(training["split"])
    st.caption("Example schedule · " + ", ".join(training["weekdays"]) +
               ". Days follow the plan below. Move them to suit recovery.")
    st.caption("For general health, adults can also build toward regular aerobic activity. "
               "Start at a manageable level and increase gradually.")
    st.caption(f"{training['intensity']} · {training['style']} · Working sets are allocated per exercise. See each row for reps and rest.")
    for note in training["notes"]:
        st.write(note)
    st.dataframe(pd.DataFrame(training["volume"])[["Muscle", "Sets", "Target"]], hide_index=True, width="stretch")
    with st.expander("Weekly set distribution"):
        distribution = pd.DataFrame([
            {"Muscle": row["Muscle"], "Day": f"Day {i}", "Sets": row["Sets"]}
            for i, day in enumerate(training["days"], 1) for row in day["rows"]
        ])
        if not distribution.empty:
            table = distribution.pivot_table(index="Muscle", columns="Day", values="Sets",
                                             aggfunc="sum", fill_value=0)
            table["Weekly total"] = table.sum(axis=1)
            st.dataframe(table, width="stretch")
    export_rows = []
    for day in training["days"]:
        with st.expander(day["title"], expanded=day is training["days"][0]):
            if not day["rows"]:
                st.caption("No exercises match this equipment and level.")
            else:
                st.dataframe(pd.DataFrame(day["rows"])[TRAIN_SHOW], hide_index=True, width="stretch")
        for row in day["rows"]:
            export_rows.append({"Day": day["title"], **{key: row[key] for key in TRAIN_SHOW}})
    if export_rows:
        st.download_button("Download training (CSV)", pd.DataFrame(export_rows).to_csv(index=False).encode("utf-8-sig"), "training_plan.csv")

if view == "💬 Ask":
    st.caption("Answers use your current plan plus matching rows from the food, exercise, and Gym Book data.")
    from src.groq_client import configured, connection_check
    with st.expander("Groq connection"):
        st.caption("Groq is configured." if configured() else "Groq is not configured. Local answers remain available.")
        if st.button("Check Groq connection", disabled=not configured()):
            with st.spinner("Checking Groq..."):
                ok, message = connection_check()
            (st.success if ok else st.error)(message)
    st.session_state.setdefault("messages", [])
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("sources"):
                st.caption("Sources: " + ", ".join(message["sources"]))
    question = st.chat_input("Ask about your plan, a food, or an exercise")
    if question:
        with st.chat_message("user"):
            st.write(question)
        with st.spinner("Looking through the data..."):
            text, hits, suggestion_state = agent_reply(engine, st.session_state.messages,
                question, p, st.session_state.week, st.session_state.training,
                st.session_state.get("suggestion_state"))
            st.session_state.suggestion_state = suggestion_state
        sources = list(dict.fromkeys(source for source, _ in hits))
        with st.chat_message("assistant"):
            st.markdown(text)
            if sources:
                st.caption("Sources: " + ", ".join(sources))
        if getattr(engine, "retrieval_note", None):
            st.caption(engine.retrieval_note)
        st.session_state.messages.append({"role": "user", "content": question})
        st.session_state.messages.append({"role": "assistant", "content": text, "sources": sources})
    if st.session_state.messages and st.button("Clear chat"):
        st.session_state.messages = []
        st.session_state.pop("suggestion_state", None)
        st.rerun()
