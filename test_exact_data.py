import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.data_processor import GymDataProcessor
from src.nutrition_calculator import NutritionCalculator

# Test with exact data
processor = GymDataProcessor().load_all_data()
calculator = NutritionCalculator(processor.food_df)

# Test for your specific case (186cm, 73kg)
user_profile = {
    'weight': 73,
    'height': 186, 
    'age': 25,
    'gender': 'Male',
    'goal': 'Muscle Gain'
}

tdee = calculator.calculate_tdee(73, 186, 25, 'Male')
daily_calories = tdee + 300
protein_needs = 73 * 2.0

print(f"📊 الحسابات الدقيقة:")
print(f"الوزن: 73kg, الطول: 186cm")
print(f"TDEE: {tdee:.0f} سعرة")
print(f"الهدف: {daily_calories:.0f} سعرة, {protein_needs:.0f} جرام بروتين")

# Create meal plan
meal_plan = calculator.create_meal_plan(daily_calories, protein_needs)

print(f"\n🍽️ الخطة المقترحة:")
for meal in meal_plan['meals']:
    print(f"\n{meal['meal']}:")
    for food in meal['foods']:
        print(f"  - {food['food_name']}: {food['calories']} سعرة, {food['protein_g']}g بروتين")

print(f"\n📈 الإجمالي: {meal_plan['total_calories']:.0f} سعرة, {meal_plan['total_protein']:.1f} جرام بروتين")