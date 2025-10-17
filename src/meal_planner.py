import pandas as pd
import logging
from typing import Dict, List, Tuple
import random

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MealPlanner:
    def __init__(self, food_df: pd.DataFrame):
        self.food_df = food_df
        self.food_categories = {
            'breakfast': ['Breakfast', 'Dairy'],
            'lunch': ['Main Dish', 'Soup'],
            'dinner': ['Main Dish', 'Appetizer', 'Side Dish'],
            'snacks': ['Appetizer', 'Side Dish', 'Dessert']
        }
    
    def create_3000_calorie_plan(self) -> Dict:
        """Create a complete 3000 calorie meal plan using Egyptian foods"""
        target_calories = 3000
        target_protein = 150  # Reasonable protein target for 3000 calories
        
        meal_plan = {
            'total_calories': 0,
            'total_protein': 0,
            'meals': {},
            'daily_summary': ''
        }
        
        # Create meals
        breakfast = self._create_breakfast(600, 30)  # 600 calories, 30g protein
        lunch = self._create_lunch(1000, 50)         # 1000 calories, 50g protein
        dinner = self._create_dinner(800, 40)        # 800 calories, 40g protein
        snacks = self._create_snacks(600, 30)        # 600 calories, 30g protein
        
        # Combine all meals
        all_meals = {**breakfast, **lunch, **dinner, **snacks}
        
        # Calculate totals
        total_cals = sum(meal['calories'] for meal in all_meals.values())
        total_protein = sum(meal['protein'] for meal in all_meals.values())
        
        meal_plan['meals'] = all_meals
        meal_plan['total_calories'] = total_cals
        meal_plan['total_protein'] = total_protein
        
        # Create summary
        meal_plan['daily_summary'] = self._create_daily_summary(meal_plan)
        
        return meal_plan
    
    def _create_breakfast(self, target_calories: int, target_protein: int) -> Dict:
        """Create breakfast meal"""
        breakfast_foods = self.food_df[
            self.food_df['category'].isin(self.food_categories['breakfast'])
        ]
        
        # Common Egyptian breakfast combinations
        breakfast_options = [
            [
                {'food': 'Ful Medames', 'servings': 1},
                {'food': 'Baladi Bread', 'servings': 1},
                {'food': 'Gebna Beyda (White Cheese)', 'servings': 0.5}
            ],
            [
                {'food': 'Shakshouka', 'servings': 1},
                {'food': 'Baladi Bread', 'servings': 1}
            ],
            [
                {'food': 'Ful Medames', 'servings': 1},
                {'food': 'Taameya (Falafel)', 'servings': 2},
                {'food': 'Baladi Bread', 'servings': 1}
            ]
        ]
        
        selected_option = random.choice(breakfast_options)
        return self._build_meal('الفطور', selected_option, target_calories, target_protein)
    
    def _create_lunch(self, target_calories: int, target_protein: int) -> Dict:
        """Create lunch meal"""
        # Common Egyptian lunch combinations
        lunch_options = [
            [
                {'food': 'Koshari', 'servings': 1},
                {'food': 'Salata Baladi', 'servings': 1}
            ],
            [
                {'food': 'Molokhia with Rice', 'servings': 1},
                {'food': 'Chicken or meat (estimated)', 'servings': 1, 'calories': 300, 'protein': 25}
            ],
            [
                {'food': 'Hawawshi', 'servings': 1},
                {'food': 'Egyptian Salad', 'servings': 1}
            ],
            [
                {'food': 'Shawarma', 'servings': 1},
                {'food': 'Hummus', 'servings': 1}
            ],
            [
                {'food': 'Kofta', 'servings': 1.5},
                {'food': 'Roz Moammar (Baked Rice)', 'servings': 1},
                {'food': 'Tahini Salad', 'servings': 1}
            ]
        ]
        
        selected_option = random.choice(lunch_options)
        return self._build_meal('الغداء', selected_option, target_calories, target_protein)
    
    def _create_dinner(self, target_calories: int, target_protein: int) -> Dict:
        """Create dinner meal"""
        # Common Egyptian dinner combinations
        dinner_options = [
            [
                {'food': 'Samak Mashwi (Grilled Fish)', 'servings': 1},
                {'food': 'Roz Moammar (Baked Rice)', 'servings': 0.8},
                {'food': 'Salata Baladi', 'servings': 1}
            ],
            [
                {'food': 'Fattah', 'servings': 1},
                {'food': 'Egyptian Salad', 'servings': 1}
            ],
            [
                {'food': 'Kebda Eskandarani', 'servings': 1},
                {'food': 'Baladi Bread', 'servings': 1},
                {'food': 'Tahini Salad', 'servings': 1}
            ],
            [
                {'food': 'Macarona Bechamel', 'servings': 1},
                {'food': 'Egyptian Salad', 'servings': 1}
            ]
        ]
        
        selected_option = random.choice(dinner_options)
        return self._build_meal('العشاء', selected_option, target_calories, target_protein)
    
    def _create_snacks(self, target_calories: int, target_protein: int) -> Dict:
        """Create snacks for the day"""
        snacks = {}
        
        # Morning snack
        morning_snack_options = [
            [{'food': 'Zabadi (Yogurt)', 'servings': 1.5}],
            [{'food': 'Labneh', 'servings': 1}, {'food': 'Baladi Bread', 'servings': 0.5}],
            [{'food': 'Hummus', 'servings': 1}, {'food': 'Khobz Fino', 'servings': 1}]
        ]
        
        morning_snack = random.choice(morning_snack_options)
        snacks['وجبة خفيفة 1'] = self._build_meal('وجبة خفيفة 1', morning_snack, 300, 15)
        
        # Afternoon snack
        afternoon_snack_options = [
            [{'food': 'Fruit (estimated)', 'servings': 1, 'calories': 100, 'protein': 1}],
            [{'food': 'Nuts (estimated)', 'servings': 1, 'calories': 150, 'protein': 5}],
            [{'food': 'Basterma', 'servings': 1}, {'food': 'Khobz Fino', 'servings': 1}]
        ]
        
        afternoon_snack = random.choice(afternoon_snack_options)
        snacks['وجبة خفيفة 2'] = self._build_meal('وجبة خفيفة 2', afternoon_snack, 300, 15)
        
        return snacks
    
    def _build_meal(self, meal_name: str, food_items: List, target_calories: int, target_protein: int) -> Dict:
        """Build a meal from food items"""
        meal = {
            'name': meal_name,
            'foods': [],
            'calories': 0,
            'protein': 0,
            'description': ''
        }
        
        for item in food_items:
            if 'calories' in item:  # Estimated item
                food_info = item
            else:
                food_row = self.food_df[self.food_df['food_name'] == item['food']].iloc[0]
                food_info = {
                    'food_name': food_row['food_name'],
                    'servings': item['servings'],
                    'calories': food_row['calories'] * item['servings'],
                    'protein': food_row['protein_g'] * item['servings'],
                    'serving_size': food_row['serving_size']
                }
            
            meal['foods'].append(food_info)
            meal['calories'] += food_info['calories']
            meal['protein'] += food_info['protein']
        
        # Create description
        food_descriptions = []
        for food in meal['foods']:
            if 'serving_size' in food:
                food_descriptions.append(f"{food['food_name']} ({food['serving_size']})")
            else:
                food_descriptions.append(food['food_name'])
        
        meal['description'] = ' + '.join(food_descriptions)
        
        return meal
    
    def _create_daily_summary(self, meal_plan: Dict) -> str:
        """Create a daily summary of the meal plan"""
        summary = f"""🍽️ الخطة الغذائية اليومية - 3000 سعرة حرارية

إجمالي السعرات: {meal_plan['total_calories']:.0f} سعرة
إجمالي البروتين: {meal_plan['total_protein']:.1f} جرام

الوجبات:
"""
        
        for meal_name, meal in meal_plan['meals'].items():
            summary += f"\n{meal_name}:"
            summary += f"\n  - {meal['description']}"
            summary += f"\n  - السعرات: {meal['calories']:.0f}, البروتين: {meal['protein']:.1f} جرام"
        
        summary += "\n\n💡 ملاحظات:"
        summary += "\n- جميع الأطعمة من المطبخ المصري التقليدي"
        summary += "\n- الكميات قابلة للتعديل حسب الاحتياج"
        summary += "\n- اشرب 3 لتر ماء يومياً"
        
        return summary