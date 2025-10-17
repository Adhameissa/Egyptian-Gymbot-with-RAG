import pandas as pd
import logging
from typing import Dict, List, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class NutritionCalculator:
    def __init__(self, food_df: pd.DataFrame):
        self.food_df = food_df
    
    def calculate_tdee(self, weight: float, height: float, age: int, gender: str, activity_level: str = 'moderate') -> float:
        """Calculate TDEE using Mifflin-St Jeor equation"""
        if gender.lower() == 'male':
            bmr = 10 * weight + 6.25 * height - 5 * age + 5
        else:
            bmr = 10 * weight + 6.25 * height - 5 * age - 161
        
        activity_multipliers = {
            'sedentary': 1.2,
            'light': 1.375,
            'moderate': 1.55,
            'active': 1.725,
            'very_active': 1.9
        }
        
        return bmr * activity_multipliers.get(activity_level, 1.55)
    
    def create_meal_plan(self, target_calories: float, target_protein: float) -> Dict:
        """Create a meal plan using ONLY the available Egyptian food data"""
        if self.food_df is None:
            return {}
        
        # Categorize foods
        breakfast_foods = self.food_df[self.food_df['category'].isin(['Breakfast', 'Dairy'])]
        main_dishes = self.food_df[self.food_df['category'] == 'Main Dish']
        high_protein_foods = self.food_df.nlargest(15, 'protein_g')
        
        # Create meal combinations
        meal_plan = {
            'total_calories': 0,
            'total_protein': 0,
            'meals': [],
            'foods_used': []
        }
        
        # Breakfast (25% of calories)
        breakfast_cals = target_calories * 0.25
        breakfast_protein = target_protein * 0.25
        
        breakfast = self._select_food_combination(breakfast_foods, breakfast_cals, breakfast_protein)
        if breakfast:
            meal_plan['meals'].append({
                'meal': 'الفطور',
                'foods': breakfast,
                'calories': sum(f['calories'] for f in breakfast),
                'protein': sum(f['protein_g'] for f in breakfast)
            })
            meal_plan['total_calories'] += sum(f['calories'] for f in breakfast)
            meal_plan['total_protein'] += sum(f['protein_g'] for f in breakfast)
            meal_plan['foods_used'].extend([f['food_name'] for f in breakfast])
        
        # Lunch (35% of calories)
        lunch_cals = target_calories * 0.35
        lunch_protein = target_protein * 0.35
        
        lunch = self._select_food_combination(main_dishes, lunch_cals, lunch_protein)
        if lunch:
            meal_plan['meals'].append({
                'meal': 'الغداء',
                'foods': lunch,
                'calories': sum(f['calories'] for f in lunch),
                'protein': sum(f['protein_g'] for f in lunch)
            })
            meal_plan['total_calories'] += sum(f['calories'] for f in lunch)
            meal_plan['total_protein'] += sum(f['protein_g'] for f in lunch)
            meal_plan['foods_used'].extend([f['food_name'] for f in lunch])
        
        # Dinner (25% of calories)
        dinner_cals = target_calories * 0.25
        dinner_protein = target_protein * 0.25
        
        dinner = self._select_food_combination(self.food_df, dinner_cals, dinner_protein)
        if dinner:
            meal_plan['meals'].append({
                'meal': 'العشاء',
                'foods': dinner,
                'calories': sum(f['calories'] for f in dinner),
                'protein': sum(f['protein_g'] for f in dinner)
            })
            meal_plan['total_calories'] += sum(f['calories'] for f in dinner)
            meal_plan['total_protein'] += sum(f['protein_g'] for f in dinner)
            meal_plan['foods_used'].extend([f['food_name'] for f in dinner])
        
        # Snacks (15% of calories)
        snacks_cals = target_calories * 0.15
        snacks_protein = target_protein * 0.15
        
        snacks = self._select_food_combination(self.food_df, snacks_cals, snacks_protein)
        if snacks:
            meal_plan['meals'].append({
                'meal': 'وجبات خفيفة',
                'foods': snacks,
                'calories': sum(f['calories'] for f in snacks),
                'protein': sum(f['protein_g'] for f in snacks)
            })
            meal_plan['total_calories'] += sum(f['calories'] for f in snacks)
            meal_plan['total_protein'] += sum(f['protein_g'] for f in snacks)
            meal_plan['foods_used'].extend([f['food_name'] for f in snacks])
        
        return meal_plan
    
    def _select_food_combination(self, food_subset: pd.DataFrame, target_calories: float, target_protein: float) -> List[Dict]:
        """Select food combination that meets calorie and protein targets"""
        foods = food_subset.to_dict('records')
        best_combination = []
        best_calorie_diff = float('inf')
        
        # Simple greedy selection
        current_calories = 0
        current_protein = 0
        selected_foods = []
        
        # Sort by protein efficiency (protein per calorie)
        foods_sorted = sorted(foods, key=lambda x: x['protein_g'] / max(x['calories'], 1), reverse=True)
        
        for food in foods_sorted:
            if (current_calories + food['calories'] <= target_calories * 1.2 and 
                current_protein + food['protein_g'] <= target_protein * 1.2):
                selected_foods.append(food)
                current_calories += food['calories']
                current_protein += food['protein_g']
            
            if current_calories >= target_calories * 0.8 and current_protein >= target_protein * 0.8:
                break
        
        return selected_foods if selected_foods else foods_sorted[:2]