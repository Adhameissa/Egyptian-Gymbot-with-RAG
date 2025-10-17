import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv('GOOGLE_API_KEY')
if not api_key:
    print("❌ GOOGLE_API_KEY not found in .env file")
else:
    print("✅ API Key found")
    genai.configure(api_key=api_key)
    
    # List available models
    print("🔍 Checking available models...")
    try:
        models = genai.list_models()
        for model in models:
            print(f"📋 Model: {model.name}")
            print(f"   Supported methods: {model.supported_generation_methods}")
            print()
    except Exception as e:
        print(f"❌ Error listing models: {e}")