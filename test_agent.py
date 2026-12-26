"""Offline checks with a scripted model."""
import json
from types import SimpleNamespace as N
from src.agent import agent_reply, run_tool, TOOLS
from src.smart import SmartEngine

e = SmartEngine()
p = dict(sex="Male", age=25, weight=75, height=175, goal="Build muscle", activity="Somewhat active", level="Beginner",
         days=3, diets=["Vegan"], likes="", medical=False, equipment=["Bodyweight"])
week, train = e.meals(p, 2), e.workouts(p)
for t in TOOLS:
    run_tool(e, t["function"]["name"], {"name": "rice", "muscle": "Legs", "query": "warm up"}, p, week, train)

def fake(*replies):
    it = iter(replies)
    return N(chat=N(completions=N(create=lambda **k: N(choices=[N(message=next(it))]))))

call = N(content=None, tool_calls=[N(id="1", function=N(name="find_food", arguments=json.dumps({"name": "rice"})))])
rows = run_tool(e, "find_food", {"name": "rice"}, p, week, train)
good = N(content=f"{rows[0]['food_name']}: {rows[0]['calories']} kcal", tool_calls=None)
bad = N(content="It has 9999 kcal", tool_calls=None)
assert agent_reply(e, [], "rice?", p, week, train, client=fake(call, good))[0] == good.content
assert "9999" not in agent_reply(e, [], "rice?", p, week, train, client=fake(call, bad))[0]
assert "9999" not in agent_reply(e, [], "my knee hurts", p, week, train, client=fake(bad))[0]
print("agent checks passed")
