"""Tool-calling chat agent. The model understands and words; Python supplies every figure."""
import json, os, re
from .groq_client import configured
from .smart import PAIN, CRASH, ALLERGY

SYSTEM = """You are GymBot Egypt, a friendly fitness and nutrition coach. Reply in the user's language
(Egyptian Arabic if they write it). Use the conversation to resolve follow-ups. Call tools before stating
any food, exercise or plan fact; tool data is in English, so search in English. Copy numbers exactly from
tools (use find_food with grams or servings instead of doing arithmetic). If the data does not cover it,
say so. Ask one short question if the request is unclear. No diagnosis, supplements dosing or crash diets.
For medical conditions, pregnancy or eating problems, refer to a professional. Stay on fitness and food."""


def _tool(fn, about, /, **props):
    return {"type": "function", "function": {"name": fn, "description": about,
            "parameters": {"type": "object", "properties": {k: {"type": v} for k, v in props.items()}}}}


TOOLS = [
    _tool("find_food", "Foods matching a name, optionally scaled to grams or servings", name="string", grams="number", servings="number"),
    _tool("top_protein", "Highest protein-per-calorie foods allowed by the user's restrictions", max_kcal="number"),
    _tool("find_exercises", "Exercises for a muscle group that fit the user's equipment and limits", muscle="string"),
    _tool("my_profile_and_targets", "The user's profile, calories and macros"),
    _tool("my_meal_plan", "The user's saved 7-day meal plan"),
    _tool("my_workout_plan", "The user's saved training plan"),
    _tool("search_book", "Search the Gym Book and all project data", query="string"),
]


def run_tool(engine, name, args, p, week, training):
    food = engine.food
    blocked = engine._forbidden(p.get("diets", []))
    if blocked:
        food = food[~food.tags.map(lambda tags: bool(set(tags) & blocked))]
    cols = ["food_name", "serving_size", "calories", "protein_g", "carbs_g", "fat_g"]
    if name == "find_food":
        words = re.findall(r"\w+", str(args.get("name", "")).lower())
        hits = food[food.food_name.map(lambda n: all(w.rstrip("s") in n.lower() for w in words))] if words else food.iloc[:0]
        rows = hits.sort_values("food_name", key=lambda s: s.str.len()).head(6)[cols].to_dict("records")
        for r in rows:
            size = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*g\s*", str(r["serving_size"]))
            factor = args["grams"] / float(size[1]) if args.get("grams") and size else args.get("servings") or 1
            if factor != 1:
                r.update({k: round(float(r[k]) * factor, 1) for k in cols[2:]}, scaled_by=round(factor, 2))
        return rows
    if name == "top_protein":
        rows = food[(food.calories > 40) & (food.calories <= (args.get("max_kcal") or 600)) & (food.protein_g >= 8)]
        return rows.assign(d=rows.protein_g / rows.calories).nlargest(8, "d")[cols].to_dict("records")
    if name == "find_exercises":
        ex = engine._allowed(p)
        ex = ex[ex.muscle_group.str.lower() == str(args.get("muscle", "")).lower()]
        return ex.head(8)[["exercise_name", "equipment", "difficulty", "instructions"]].to_dict("records")
    if name == "my_profile_and_targets":
        return {"profile": p, "targets": engine.targets(p)}
    if name == "my_meal_plan":
        return week
    if name == "my_workout_plan":
        return [{"day": d["title"], "rows": [[r["Exercise"], r["Sets"], r["Reps"]] for r in d["rows"]]} for d in training["days"]]
    if name == "search_book":
        return engine.retrieve(str(args.get("query", "")), 5)
    return {"error": "unknown tool"}


def grounded(text, evidence):
    """Every kcal or gram figure in the reply must appear in the tool data or the conversation."""
    known = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", evidence)]
    claims = re.findall(r"(\d+(?:\.\d+)?)\s*(?:kcal|calories|g\b|grams|سعر|جرام|جم)", text.replace(",", ""))
    return all(any(abs(float(c) - k) <= 1 for k in known) for c in claims)


def _client():
    from openai import OpenAI
    return OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1", timeout=25, max_retries=1)


def agent_reply(engine, history, question, p, week, training, previous=None, client=None):
    fallback = lambda: engine.answer_with_context(question, p, week, training, previous)
    if re.search(PAIN + "|" + CRASH + "|" + ALLERGY + r"|\bsore\b", question, re.I) or not (client or configured()):
        return fallback()
    # Keep precise catalog answers and conversational filters deterministic.
    # Reserve tool calling for questions the local handlers cannot resolve.
    if client is None:
        local = fallback()
        multi_part = bool(re.search(r'\b(?:compare|difference between|explain|how)\b', question, re.I)
                          and re.search(r'\b(?:and|versus|vs)\b', question, re.I))
        if (local[1] or local[2]) and not multi_part:
            return local
    else:
        local = None
    messages = [{"role": "system", "content": SYSTEM}]
    messages += [{"role": m["role"], "content": m["content"][:1500]} for m in history[-6:]]
    messages.append({"role": "user", "content": question})
    evidence, used = " ".join(m["content"] for m in messages[1:]), []
    try:
        client = client or _client()
        for _ in range(5):
            msg = client.chat.completions.create(model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                                                 messages=messages, tools=TOOLS, temperature=0.2, max_tokens=900).choices[0].message
            if not msg.tool_calls:
                if msg.content and used and grounded(msg.content, evidence):
                    return msg.content, [(n, "") for n in dict.fromkeys(used)], None
                break
            messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}} for c in msg.tool_calls]})
            for call in msg.tool_calls:
                result = run_tool(engine, call.function.name, json.loads(call.function.arguments or "{}") or {}, p, week, training)
                payload = json.dumps(result, ensure_ascii=False, default=str)[:6000]
                evidence += " " + payload
                used.append({"search_book": "Gym Book and data", "find_exercises": "Exercise catalog", "find_food": "Food catalog",
                             "top_protein": "Food catalog"}.get(call.function.name, "Your saved plan"))
                messages.append({"role": "tool", "tool_call_id": call.id, "content": payload})
    except Exception as exc:
        print("Agent fallback:", type(exc).__name__, exc)
    return local if local is not None else fallback()
