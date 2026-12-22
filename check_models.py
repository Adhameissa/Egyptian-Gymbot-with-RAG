"""Check local Groq configuration without printing the secret key."""
import os
from dotenv import load_dotenv

load_dotenv()
if os.getenv("GROQ_API_KEY"):
    print(f"Groq key found; configured model: {os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')}")
else:
    print("No Groq key found. Set GROQ_API_KEY in the project .env file.")
