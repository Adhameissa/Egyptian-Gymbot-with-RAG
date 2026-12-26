"""Explicit live Groq check. Loads .env from the project root."""
from dotenv import load_dotenv
load_dotenv()
from src.groq_client import connection_check, complete
from src.food_recommendations import SuggestedFoodIntent

ok, message = connection_check()
print(message)
if not ok:
    raise SystemExit(1)
result = complete([
    ('system', 'Identify the requested food suggestion preferences.'),
    ('user', 'Suggest high protein breakfast options.'),
], schema=SuggestedFoodIntent)
assert result.request and result.meal == 'breakfast' and result.high_protein, result
print('Groq structured food intent passed.')
