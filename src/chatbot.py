import google.generativeai as genai
import pandas as pd
import os
from dotenv import load_dotenv
from typing import Dict, List, Any, Optional
import logging
import random
import re
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

class GymChatBot:
    def __init__(self, data_dir: str = "data"):
        try:
            self.data_dir = data_dir
            # Configure Gemini
            api_key = os.getenv('GOOGLE_API_KEY')
            if not api_key:
                raise ValueError("GOOGLE_API_KEY not found in environment variables")
            
            logger.info("🔧 Configuring Gemini AI...")
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('models/gemini-2.0-flash')
            logger.info("✅ Using model: gemini-2.0-flash")
            
            # Initialize data processor
            logger.info("📊 Loading fitness data...")
            from src.data_processor import GymDataProcessor
            self.processor = GymDataProcessor(data_dir)
            self.processor.load_all_data()
            
            # Initialize meal planner
            logger.info("🍽️ Initializing meal planner...")
            from src.meal_planner import MealPlanner
            self.meal_planner = MealPlanner(self.processor.food_df)
			
            # Initialize simple RAG over CSV data
            logger.info("🧠 Building RAG indices from CSV data...")
            from src.simple_rag import SimpleRAG
            self.rag = SimpleRAG(self.processor.food_df, self.processor.workout_df, self.processor)
            
            # Optionally load Gym Book PDF text for notes
            self.gymbook_text: Optional[str] = None
            try:
                self.gymbook_text = self._load_gymbook_text()
                if self.gymbook_text:
                    logger.info("📘 Loaded Gym Book PDF text")
            except Exception:
                self.gymbook_text = None
            
            logger.info("🎉 GymChatBot initialized successfully!")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize GymChatBot: {e}")
            raise

    def calculate_tdee(self, user_profile: Dict) -> float:
        """Calculate Total Daily Energy Expenditure"""
        try:
            weight = user_profile['weight']
            height = user_profile['height']
            age = user_profile['age']
            gender = user_profile['gender'].lower()
            
            if gender == "male":
                bmr = 10 * weight + 6.25 * height - 5 * age + 5
            else:
                bmr = 10 * weight + 6.25 * height - 5 * age - 161
            
            return bmr * 1.55
        except Exception as e:
            logger.error(f"Error calculating TDEE: {e}")
            return 2500  # Default fallback

    def generate_personalized_plan(self, user_profile: Dict) -> str:
        """Generate a complete plan (workout + nutrition) using CSV data and profile"""
        try:
            # Nutrition target
            nutrition_text = ""
            goal_str = str(user_profile.get('goal', ''))

            try:
                # Check for explicit calorie goal
                if any(str(cal) in goal_str for cal in [2000, 2500, 3000, 3500, 4000]):
                    nutrition_text = self._generate_calorie_specific_plan(user_profile)
                else:
                    # Calculate TDEE and adjust based on goal
                    tdee = self.calculate_tdee(user_profile)
                    goal_lower = goal_str.lower()

                    if goal_lower in ['muscle gain', 'strength']:
                        daily_calories = tdee + 300
                        protein_needs = user_profile['weight'] * 2.0
                    elif goal_lower == 'weight loss':
                        daily_calories = tdee - 500
                        protein_needs = user_profile['weight'] * 1.8
                    else:
                        daily_calories = tdee
                        protein_needs = user_profile['weight'] * 1.5

                    nutrition_text = self._generate_meal_plan_with_calories(
                        daily_calories, protein_needs, user_profile
                    )
            except Exception as e:
                logger.warning(f"Nutrition plan generation failed: {e}")
                nutrition_text = self._create_fallback_plan(user_profile)

            # Workout text
            try:
                workout_text = self._generate_workout_plan_text(user_profile)
            except Exception as e:
                logger.warning(f"Workout plan generation failed: {e}")
                workout_text = "تعذر إنشاء خطة التمرين من البيانات."

            # Final formatted plan
            final_plan = (
                "🏋️ خطة التمرين الأسبوعية\n\n" + workout_text.strip() + "\n\n" +
                "🍽️ الخطة الغذائية\n\n" + nutrition_text.strip()
            )
            return final_plan

        except Exception as e:
            logger.error(f"Error generating full plan: {e}")
            return self._create_fallback_plan(user_profile)



    def _generate_calorie_specific_plan(self, user_profile: Dict) -> str:
        """Generate plan for specific calorie targets"""
        goal = user_profile.get('goal', '')
        
        if '3000' in goal:
            meal_plan = self.meal_planner.create_3000_calorie_plan()
            return meal_plan['daily_summary']
        elif '2500' in goal:
            return self._generate_meal_plan_with_calories(2500, 125, user_profile)
        elif '2000' in goal:
            return self._generate_meal_plan_with_calories(2000, 100, user_profile)
        elif '3500' in goal:
            return self._generate_meal_plan_with_calories(3500, 175, user_profile)
        else:
            return self._generate_meal_plan_with_calories(3000, 150, user_profile)

    def _generate_meal_plan_with_calories(self, calories: float, protein: float, user_profile: Dict) -> str:
        """Generate meal plan with specific calorie target using food.csv with calculated serving sizes."""
        try:
            df = self.processor.food_df
            if df is None or len(df) == 0:
                return "لا توجد بيانات أطعمة."

            target_kcal = float(max(1200, min(5000, calories)))
            protein_target = float(max(60, min(300, protein)))
            
            # Realistic meal distribution
            meal_budgets = {
                'breakfast': target_kcal * 0.25,  # 25%
                'lunch': target_kcal * 0.50,      # 50% - main meal
                'dinner': target_kcal * 0.20,     # 20%
                'snacks': target_kcal * 0.05,     # 5% - minimal snacks
            }
            
            protein_budgets = {
                'breakfast': protein_target * 0.25,
                'lunch': protein_target * 0.50,
                'dinner': protein_target * 0.20,
                'snacks': protein_target * 0.05,  # Minimal protein in snacks
            }

            # Helper function to calculate serving size needed (rounded, realistic)
            def calculate_serving_size(food_row, target_kcal_meal, target_pro_meal, current_kcal, current_pro):
                food_kcal = float(food_row['calories'])
                food_pro = float(food_row['protein_g'])
                
                if food_kcal <= 0:
                    return 0
                
                # Calculate how much we need
                needed_kcal = target_kcal_meal - current_kcal
                needed_pro = target_pro_meal - current_pro
                
                # Calculate serving size based on calories first
                serving_by_kcal = needed_kcal / food_kcal if food_kcal > 0 else 0
                # Calculate serving size based on protein
                serving_by_pro = needed_pro / food_pro if food_pro > 0 else 0
                
                # Use the smaller serving size to avoid overshooting; clamp
                raw_serving = min(serving_by_kcal if serving_by_kcal > 0 else 0, serving_by_pro if serving_by_pro > 0 else 0) if food_pro > 0 else serving_by_kcal
                # Round to realistic 0.5x steps
                serving_size = max(0.5, min(3.0, round(raw_serving * 2) / 2))
                
                return serving_size

            # Randomness for variety that changes per request/profile
            rng = random.Random(time.time())
            global_used_foods: set = set()

            def build_meal(meal_name: str, categories: List[str], target_kcal: float, target_pro: float):
                # Filter foods by category
                if categories:
                    meal_foods = df[df['category'].isin(categories)].copy()
                else:
                    meal_foods = df.copy()
                
                if meal_foods.empty:
                    meal_foods = df.copy()
                
                # Rank by blended score: protein density with random jitter for variety
                meal_foods['protein_density'] = meal_foods['protein_g'] / meal_foods['calories'].replace(0, 1)
                # Add random jitter per row
                jitter = [rng.random() * 0.15 for _ in range(len(meal_foods))]
                meal_foods = meal_foods.assign(_jitter=jitter)
                meal_foods['score'] = meal_foods['protein_density'] * 0.85 + meal_foods['_jitter']
                # Prefer not-yet-used foods by giving them a small boost
                lower_used = {n.lower() for n in global_used_foods}
                meal_foods['not_used_boost'] = meal_foods['food_name'].str.lower().apply(lambda n: 0.1 if n not in lower_used else 0.0)
                meal_foods['score'] = meal_foods['score'] + meal_foods['not_used_boost']
                meal_foods = meal_foods.sort_values('score', ascending=False)
                
                items = []
                current_kcal = 0
                current_pro = 0
                
                # Add realistic items per meal
                if meal_name == 'snacks':
                    max_items = 1  # Only 1 snack item
                elif 'staple' in meal_name:
                    max_items = 1  # Only 1 staple per meal
                else:
                    max_items = 2  # 2 main items per meal
                    
                for _, row in meal_foods.iterrows():
                    if len(items) >= max_items:
                        break
                        
                    food_name = str(row['food_name'])
                    if food_name.lower() in {f.lower() for f in global_used_foods}:
                        continue
                    
                    # Calculate serving size needed
                    serving_size = calculate_serving_size(row, target_kcal, target_pro, current_kcal, current_pro)
                    # Enforce minimum 1.0x for main items (not snacks/staple)
                    if meal_name not in ('snacks',) and 'staple' not in meal_name:
                        serving_size = max(1.0, serving_size)

                    # Clamp unrealistic servings by category/name
                    food_cat = str(row.get('category', ''))
                    food_name_l = str(row.get('food_name', '')).lower()
                    max_cap = 2.0
                    if 'staple' in meal_name:
                        # cut down staple cap when cutting
                        max_cap = 2.0 if target_kcal <= 2200 else 3.0
                    if 'lentil' in food_name_l or 'عدس' in food_name_l:
                        max_cap = 1.0
                    serving_size = min(serving_size, max_cap)
                    
                    if serving_size > 0:
                        item_kcal = float(row['calories']) * serving_size
                        item_pro = float(row['protein_g']) * serving_size
                        
                        # Check if adding this item would overshoot too much
                        if current_kcal + item_kcal <= target_kcal * 1.1:  # Allow 10% overshoot
                            items.append({
                                'food_name': str(row['food_name']),
                                'servings': serving_size,
                                'calories': item_kcal,
                                'protein': item_pro,
                                'serving_size': row.get('serving_size', '100g')
                            })
                            current_kcal += item_kcal
                            current_pro += item_pro
                            global_used_foods.add(str(row['food_name']))
                
                return items

            def build_staple_by_regex(meal_name: str, name_regex: str, target_kcal: float, target_pro: float):
                pattern = re.compile(name_regex, flags=re.IGNORECASE)
                staple_df = df[(df['category'] == 'Staple') & (df['food_name'].str.contains(pattern))].copy()
                if staple_df.empty:
                    # Fallback to any staple
                    staple_df = df[df['category'] == 'Staple'].copy()
                # Use same scoring with a small randomness
                staple_df['protein_density'] = staple_df['protein_g'] / staple_df['calories'].replace(0, 1)
                jitter = [rng.random() * 0.1 for _ in range(len(staple_df))]
                staple_df = staple_df.assign(_jitter=jitter)
                lower_used = {n.lower() for n in global_used_foods}
                staple_df['not_used_boost'] = staple_df['food_name'].str.lower().apply(lambda n: 0.1 if n not in lower_used else 0.0)
                staple_df['score'] = staple_df['protein_density'] * 0.7 + staple_df['_jitter'] + staple_df['not_used_boost']
                staple_df = staple_df.sort_values('score', ascending=False)
                items: List[Dict] = []
                current_kcal = 0.0
                current_pro = 0.0
                for _, row in staple_df.iterrows():
                    # only one staple item
                    food_name = str(row['food_name'])
                    if food_name.lower() in {f.lower() for f in global_used_foods}:
                        continue
                    serving_size = calculate_serving_size(row, target_kcal, target_pro, current_kcal, current_pro)
                    serving_size = max(0.5, min(3.0, serving_size))
                    item_kcal = float(row['calories']) * serving_size
                    if item_kcal <= target_kcal * 1.1:
                        items.append({
                            'food_name': food_name,
                            'servings': serving_size,
                            'calories': item_kcal,
                            'protein': float(row['protein_g']) * serving_size,
                            'serving_size': row.get('serving_size', '100g')
                        })
                        global_used_foods.add(food_name)
                        break
                return items

            # Build realistic meal combinations
            day_items = {}
            
            # Breakfast: Simple combination
            day_items['breakfast'] = build_meal('breakfast', ['Breakfast', 'Dairy'], meal_budgets['breakfast'], protein_budgets['breakfast'])
            
            # Lunch: Main dish + staple (force rice/pasta as main staple)
            lunch_items = build_meal('lunch', ['Main Dish', 'Soup'], meal_budgets['lunch'] * 0.6, protein_budgets['lunch'] * 0.6)
            rice_pasta_regex = r"Rice|Roz|Pasta|Macarona|Vermicelli|Couscous|Bulgur|Boiled Macaroni|Plain White Pasta|White Rice|Basmati"
            lunch_main_staple = build_staple_by_regex('lunch_staple', rice_pasta_regex, meal_budgets['lunch'] * 0.4, protein_budgets['lunch'] * 0.4)
            day_items['lunch'] = lunch_items + lunch_main_staple
            
            # Dinner: Main dish + staple (prefer bread as staple)
            dinner_items = build_meal('dinner', ['Main Dish', 'Appetizer', 'Soup'], meal_budgets['dinner'] * 0.7, protein_budgets['dinner'] * 0.7)
            bread_regex = r"Bread|Aish|Pita"
            dinner_bread = build_staple_by_regex('dinner_staple', bread_regex, meal_budgets['dinner'] * 0.3, protein_budgets['dinner'] * 0.3)
            day_items['dinner'] = dinner_items + dinner_bread

            # Breakfast: add a small bread staple only if not an aggressive cut (avoid excess carbs)
            if target_kcal >= 2200:
                breakfast_bread = build_staple_by_regex('breakfast_staple', bread_regex, meal_budgets['breakfast'] * 0.15, protein_budgets['breakfast'] * 0.15)
                day_items['breakfast'].extend(breakfast_bread)
            
            # Snacks: Only 1 simple, low-protein item
            snacks_df = df[df['category'].isin(['Snack', 'Dessert', 'Drink'])].copy()
            if not snacks_df.empty:
                snacks_df = snacks_df[snacks_df['protein_g'] <= 8] if 'protein_g' in snacks_df else snacks_df
            day_items['snacks'] = build_meal('snacks', ['Snack', 'Dessert', 'Drink'], meal_budgets['snacks'], protein_budgets['snacks'])

            # Calculate totals
            total_kcal = sum(it['calories'] for m in day_items.values() for it in m)
            total_pro = sum(it['protein'] for m in day_items.values() for it in m)

            # If calories are short, top up ONLY staples (rice/bread/pasta) in 0.5x steps
            def find_or_add_staple(meal_key: str):
                staple_names_lower = set(df[df['category'] == 'Staple']['food_name'].str.lower().values)
                staples = [it for it in day_items[meal_key] if str(it['food_name']).lower() in staple_names_lower]
                if staples:
                    return staples[0]
                # add a common staple (prefer rice or bread)
                staple_df = df[df['category'] == 'Staple']
                preferred = staple_df[staple_df['food_name'].str.contains('Rice|Roz|Bread|Pasta', case=False, regex=True)]
                pick = preferred.iloc[0] if len(preferred) else staple_df.iloc[0]
                item = {
                    'food_name': pick['food_name'],
                    'servings': 0.5,
                    'calories': float(pick['calories']) * 0.5,
                    'protein': float(pick['protein_g']) * 0.5,
                    'serving_size': pick.get('serving_size', '100g')
                }
                day_items[meal_key].append(item)
                global_used_foods.add(str(pick['food_name']))
                return item

            attempts = 0
            while total_kcal < target_kcal * 0.98 and attempts < 12:
                # Prefer topping up lunch, then dinner
                for meal_key in ('lunch', 'dinner'):
                    staple_item = find_or_add_staple(meal_key)
                    # increase by 0.5x
                    staple_row = df[df['food_name'] == staple_item['food_name']].iloc[0]
                    inc_serv = 0.5
                    staple_item['servings'] += inc_serv
                    staple_item['calories'] += float(staple_row['calories']) * inc_serv
                    staple_item['protein'] += float(staple_row['protein_g']) * inc_serv
                    total_kcal = sum(it['calories'] for m in day_items.values() for it in m)
                    total_pro = sum(it['protein'] for m in day_items.values() for it in m)
                    if total_kcal >= target_kcal * 0.98:
                        break
                attempts += 1

            # If protein overshoots > +15%, reduce a protein main by 0.5x
            if total_pro > protein_target * 1.15:
                for meal_key in ('lunch', 'dinner'):
                    staple_names_lower = set(df[df['category'] == 'Staple']['food_name'].str.lower().values)
                    mains = [it for it in day_items[meal_key] if str(it['food_name']).lower() not in staple_names_lower]
                    if mains:
                        main = mains[0]
                        if main['servings'] > 1.0:
                            # reduce by 0.5x
                            main_row = df[df['food_name'] == main['food_name']].iloc[0]
                            main['servings'] -= 0.5
                            main['calories'] -= float(main_row['calories']) * 0.5
                            main['protein'] -= float(main_row['protein_g']) * 0.5
                            break
                total_kcal = sum(it['calories'] for m in day_items.values() for it in m)
                total_pro = sum(it['protein'] for m in day_items.values() for it in m)

            # Build output
            def summarize(meal_title: str, items: List[Dict]) -> str:
                lines = [meal_title]
                for it in items:
                    serving_text = f"({it['servings']:.1f}x {it.get('serving_size','100g')})" if it['servings'] != 1.0 else f"({it.get('serving_size','100g')})"
                    lines.append(f"- {it['food_name']} {serving_text}: {it['calories']:.0f} kcal, {it['protein']:.1f}g P")
                return "\n".join(lines)

            out = [
                f"🎯 خطة غذائية شاملة - {target_kcal:.0f} سعرة حرارية", 
                "", 
                f"👤 مخصصة ل: {user_profile.get('height','N/A')}سم, {user_profile.get('weight','N/A')}كجم", 
                f"🎯 الهدف: {user_profile.get('goal','تغذية متوازنة')}", 
                "", 
                "📊 الأهداف اليومية:", 
                f"- السعرات الحرارية: {target_kcal:.0f}", 
                f"- البروتين: {protein_target:.0f} جرام", 
                "", 
                "🍽️ الوجبات:"
            ]
            
            out.append(summarize("🌅 الفطور", day_items['breakfast']))
            out.append("")
            out.append(summarize("🍗 الغداء", day_items['lunch']))
            out.append("")
            out.append(summarize("🌙 العشاء", day_items['dinner']))
            out.append("")
            out.append(summarize("🥜 وجبات خفيفة", day_items['snacks']))

            # Final totals
            final_kcal = sum(it['calories'] for m in day_items.values() for it in m)
            final_pro = sum(it['protein'] for m in day_items.values() for it in m)
            
            out += [
                "", 
                f"إجمالي السعرات: {final_kcal:.0f} سعرة", 
                f"إجمالي البروتين: {final_pro:.1f} جرام",
                f"نسبة الوصول للهدف: {(final_kcal/target_kcal)*100:.1f}% سعرات، {(final_pro/protein_target)*100:.1f}% بروتين",
                "", 
                f"💡 إجمالي الأطباق المتاحة: {len(df)} طبق مصري", 
                "✅ جميع الاقتراحات من الأطعمة المصرية التقليدية"
            ]

            return "\n".join(out)
        except Exception as e:
            logger.error(f"Error building dynamic meal plan: {e}")
            return "تعذر إنشاء خطة الغذاء من البيانات."

    def _generate_workout_plan_text(self, user_profile: Dict) -> str:
        """Generate a weekly workout plan based purely on CSV data (no LLM), leveraging structured split days when present."""
        try:
            experience = user_profile.get('experience', 'Beginner')
            days_per_week = int(user_profile.get('available_days', 3))
            equipment = user_profile.get('available_equipment', 'Bodyweight')
            goal = user_profile.get('goal', 'Muscle Gain')
            intensity = None
            if hasattr(self, '_pending_intensity_override') and self._pending_intensity_override:
                intensity = self._pending_intensity_override

            # Choose split based on days per week (force correct selection)
            if days_per_week <= 3:
                split_name = 'Full Body'
            elif days_per_week == 4:
                split_name = 'Upper Lower'
            elif days_per_week == 5:
                split_name = 'Bro Split'
            elif days_per_week == 6:
                split_name = 'Push Pull Legs'
            else:
                split_name = 'Arnold Split'
            
            logger.info(f"Selected split: {split_name} for {days_per_week} days")
            # Normalize aliases to existing plan names
            alias_map = {
                'Upper Lower 2': 'Upper Lower',
                'Full Body 2': 'Full Body',
                '5 Day Split': 'Bro Split',
            }
            if split_name in alias_map:
                split_name = alias_map[split_name]

            # Filter exercises by difficulty/equipment
            exercises_df = self.processor.get_exercises_by_criteria(
                difficulty=experience,
                equipment=None if equipment == 'Bodyweight' else equipment
            )
            if exercises_df is None or len(exercises_df) == 0:
                exercises_df = self.processor.workout_df if self.processor.workout_df is not None else None
            if exercises_df is None or len(exercises_df) == 0:
                return "لا توجد بيانات تمارين متاحة في ملف CSV."

            plan_lines: List[str] = []
            used_structured = False
            try:
                # Use structured workout_plan_day when available
                # Note: In the combined CSV, the structured sections reuse the original exercise headers.
                if getattr(self.processor, 'workout_plans_df', None) is not None and split_name is not None:
                    plan_df = self.processor.workout_plans_df
                    cols_lower = {c.lower(): c for c in plan_df.columns}
                    # Resolve column names dynamically (handles stray spaces/casing)
                    split_col = cols_lower.get('split_name') or next((c for c in plan_df.columns if 'split' in c.lower()), None)
                    day_col = cols_lower.get('day_number') or next((c for c in plan_df.columns if 'day' in c.lower()), None)
                    focus_col = cols_lower.get('focus') or next((c for c in plan_df.columns if 'focus' in c.lower()), None)
                    exercises_col = cols_lower.get('exercises') or cols_lower.get('sets_beginner') or next((c for c in plan_df.columns if 'exercise' in c.lower()), None)
                    if split_col and day_col and focus_col and exercises_col and split_col in plan_df.columns:
                        plan_days = plan_df[plan_df[split_col].astype(str).str.strip() == split_name].copy()
                        if len(plan_days) == 0:
                            # Fallback to appropriate split based on days
                            if days_per_week <= 3:
                                fallback_choice = 'Full Body'
                            elif days_per_week == 4:
                                fallback_choice = 'Upper Lower'
                            elif days_per_week == 5:
                                fallback_choice = 'Bro Split'
                            else:
                                fallback_choice = 'Push Pull Legs'
                            plan_days = plan_df[plan_df[split_col].astype(str).str.strip() == fallback_choice].copy()
                            logger.info(f"Using fallback split: {fallback_choice}")
                        if len(plan_days) > 0:
                            used_structured = True
                            # Sort days
                            plan_days['_day_num'] = pd.to_numeric(plan_days[day_col], errors='coerce').fillna(0).astype(int)
                            plan_days = plan_days.sort_values('_day_num').head(days_per_week)
                            logger.info(f"Using {len(plan_days)} days from {split_name} plan")
                            master_df = self.processor.workout_df if self.processor.workout_df is not None else pd.DataFrame()
                            for _, row in plan_days.iterrows():
                                day_num = int(row.get('_day_num', 1))
                                focus = str(row.get(focus_col, '')).strip()
                                exercises_line = str(row.get(exercises_col, '')).strip()
                                plan_lines.append(f"اليوم {day_num} - تركيز: {focus}")
                                matched = []
                                if not master_df.empty and exercises_line:
                                    try:
                                        tokens = [t for t in exercises_line.split(' ') if len(t) > 2]
                                        for _, ex in master_df.iterrows():
                                            ex_name = str(ex.get('exercise_name', '')).strip()
                                            if not ex_name:
                                                continue
                                            if ex_name in exercises_line or any(tok in ex_name for tok in tokens):
                                                matched.append(ex)
                                    except Exception:
                                        matched = []
                                if matched:
                                    for ex in matched[:6]:
                                        name = ex.get('exercise_name', 'Exercise')
                                        reps = ex.get('reps_range', '8-12')
                                        sets = ex.get('sets_beginner', 3) if experience.lower() == 'beginner' else ex.get('sets_intermediate', ex.get('sets_beginner', 4))
                                        plan_lines.append(f"- {name}: {sets} مجموعات × {reps} تكرارات")
                                elif exercises_line:
                                    plan_lines.append(f"- {exercises_line}")
                                plan_lines.append("")
            except Exception:
                used_structured = False

            if not used_structured:
                # Try extracting plan from Gym Book PDF for men/women keywords
                pdf_plan = self._extract_gymbook_plan(user_profile)
                if pdf_plan:
                    return pdf_plan
                # Balanced fallback by muscle group
                days = max(2, min(6, days_per_week))
                muscle_groups = ['Chest','Back','Legs','Shoulders','Arms','Core']
                for day in range(1, days + 1):
                    day_focus = muscle_groups[(day - 1) % len(muscle_groups)]
                    day_exercises = exercises_df.copy()
                    try:
                        day_exercises = day_exercises[day_exercises['muscle_group'] == day_focus]
                    except Exception:
                        pass
                    if len(day_exercises) == 0:
                        day_exercises = exercises_df.head(10)
                    selected = day_exercises.head(6).to_dict('records')
                    plan_lines.append(f"اليوم {day} - تركيز: {day_focus}")
                    for ex in selected:
                        name = ex.get('exercise_name', 'Exercise')
                        reps = ex.get('reps_range', '8-12')
                        sets = ex.get('sets_beginner', 3) if experience.lower() == 'beginner' else ex.get('sets_intermediate', ex.get('sets_beginner', 4))
                        if intensity:
                            # Override with intensity ranges exactly from CSV
                            reps = intensity.get('reps_range', reps)
                            # choose the upper bound of sets_range if available
                            sets_s = str(intensity.get('sets_range', '')).strip()
                            if '-' in sets_s:
                                try:
                                    a,b = sets_s.split('-')
                                    sets = int(b)
                                except Exception:
                                    pass
                        plan_lines.append(f"- {name}: {sets} مجموعات × {reps} تكرارات")
                    plan_lines.append("")

            # Add plan summary
            footer = f"الخطة: {split_name} • الأيام/الأسبوع: {days_per_week}"
            if intensity:
                footer += f" • الشدة: {intensity.get('intensity_level','')}"
            plan_lines.append(footer)

            # Optional notes from Gym Book
            if getattr(self, 'gymbook_text', None):
                plan_lines.append("\n📘 ملاحظات مختصرة من Gym Book:")
                snippet = self.gymbook_text.strip().splitlines()
                snippet = [s.strip() for s in snippet if len(s.strip()) > 30][:3]
                for s in snippet:
                    plan_lines.append(f"- {s}")

            plan_lines.append("نصائح: سخّن 10 دقائق، حافظ على تكنيك صحيح، وزّع مجهودك.")
            return "\n".join(plan_lines)
        except Exception as e:
            logger.error(f"Error generating workout plan: {e}")
            return "تعذر إنشاء خطة التمرين من البيانات." 

    def _load_gymbook_text(self) -> Optional[str]:
        """Best-effort extraction of a short text snippet from Gym Book PDF in data/."""
        try:
            candidates = [
                os.path.join(self.data_dir, 'Gym Book.pdf'),
                os.path.join(self.data_dir, 'GymBook.pdf'),
                os.path.join(self.data_dir, 'gymbook.pdf')
            ]
            pdf_path = next((p for p in candidates if os.path.exists(p)), None)
            if not pdf_path:
                return None
            try:
                from PyPDF2 import PdfReader
                reader = PdfReader(pdf_path)
                texts: List[str] = []
                for page in reader.pages[:5]:
                    try:
                        texts.append(page.extract_text() or '')
                    except Exception:
                        pass
                merged = "\n".join(texts)
                return merged if merged.strip() else None
            except Exception:
                return None
        except Exception:
            return None

    def _extract_gymbook_plan(self, user_profile: Dict) -> Optional[str]:
        """Very simple extraction: find lines mentioning men/women and day blocks to form a plan."""
        try:
            if not self.gymbook_text:
                return None
            gender = str(user_profile.get('gender', 'Male')).lower()
            want = 'women' if gender.startswith('f') else 'men'
            lines = [l.strip() for l in self.gymbook_text.splitlines() if l.strip()]
            # pick lines containing target and day keywords
            selected: List[str] = []
            for ln in lines:
                lower = ln.lower()
                if want in lower or ('day' in lower and any(k in lower for k in ['push','pull','legs','upper','lower','full'])):
                    selected.append(ln)
                if len(selected) >= 40:
                    break
            if not selected:
                return None
            out = ["خطة مستخرجة من Gym Book:"]
            out.extend([f"- {s}" for s in selected[:30]])
            return "\n".join(out)
        except Exception:
            return None

    def _parse_intensity_from_question(self, question_lower: str) -> Optional[Dict]:
        """Parse and return intensity dict from CSV matching the question (e.g., very high, high, moderate, low)."""
        try:
            df = getattr(self.processor, 'intensity_df', None)
            if df is None or df.empty:
                return None
            wanted = None
            if 'very high' in question_lower or 'very-high' in question_lower:
                wanted = 'Very High Intensity'
            elif 'high' in question_lower or 'عالي' in question_lower:
                wanted = 'High Intensity'
            elif 'moderate' in question_lower or 'متوسط' in question_lower:
                wanted = 'Moderate Intensity'
            elif 'low' in question_lower or 'منخفض' in question_lower:
                wanted = 'Low Intensity'
            # Prefer matching by guideline name (e.g., 'Very High Intensity')
            if wanted and 'intensity_guideline' in df.columns:
                hit = df[df['intensity_guideline'].astype(str).str.strip().str.lower() == wanted.lower()]
                if not hit.empty:
                    return hit.iloc[0].to_dict()
            # Fallbacks: match level word (high/moderate/low) inside guideline or level
            key = None
            if 'very high' in question_lower or 'very-high' in question_lower:
                key = 'very high'
            elif 'high' in question_lower or 'عالي' in question_lower:
                key = 'high'
            elif 'moderate' in question_lower or 'متوسط' in question_lower:
                key = 'moderate'
            elif 'low' in question_lower or 'منخفض' in question_lower:
                key = 'low'
            if key and 'intensity_guideline' in df.columns:
                hit = df[df['intensity_guideline'].astype(str).str.contains(key, case=False, na=False)]
                if not hit.empty:
                    return hit.iloc[0].to_dict()
            if key and 'intensity_level' in df.columns:
                hit = df[df['intensity_level'].astype(str).str.contains(key, case=False, na=False)]
                if not hit.empty:
                    return hit.iloc[0].to_dict()
            return None
        except Exception:
            return None

    def answer_fitness_question(self, question: str, user_context: Dict = None) -> str:
        """Answer fitness questions using data from CSV files"""
        try:
            question_lower = question.lower()
            
            # If the question likely targets a specific exercise name, route directly
            try:
                ex_df = getattr(self.processor, 'workout_df', None)
                if ex_df is not None and not ex_df.empty:
                    names_lower = set(ex_df['exercise_name'].astype(str).str.lower().values)
                    # Strip common prefixes like 'what is', 'ما هو', 'ايه هو'
                    cleaned_q = re.sub(r"^(what\s+is|what's|whats|tell\s+me\s+about|define)\s+","", question_lower).strip()
                    cleaned_q = re.sub(r"^(ما\s*هو|ايه\s*هو|ما\s*هي)\s+","", cleaned_q).strip()
                    cleaned_q = cleaned_q.rstrip('؟?!.').strip()
                    # direct match or token-based containment
                    if question_lower.strip() in names_lower or cleaned_q in names_lower:
                        return self._answer_workout_question(question)
                    tokens = [t for t in re.split(r"[^\w]+", cleaned_q) if len(t) > 2]
                    if tokens:
                        maybe = [n for n in names_lower if all(t in n for t in tokens[:2])]  # loose heuristic
                        if maybe:
                            return self._answer_workout_question(question)
            except Exception:
                pass

            # Explicit routing for intensity guidelines
            wants_intensity = any(k in question_lower for k in ['intensity','intinsity','شدة','شده'])
            if wants_intensity and not any(k in question_lower for k in ['split','upper','lower','ppl','push','pull','routine','rotine','روتين']):
                return self._answer_intensity_question(question_lower)

            # Explicit routing for specific splits
            if any(k in question_lower for k in ['ppl','push pull legs','push-pull-legs','push pull','pushpulllegs']):
                sample_profile = {
                    'experience': 'Intermediate',
                    'available_days': 6,
                    'goal': 'Muscle Gain'
                }
                # Combine with intensity if requested
                if wants_intensity:
                    intensity = self._parse_intensity_from_question(question_lower)
                    return self._generate_workout_plan_for_split('Push Pull Legs', days=6, profile=sample_profile, intensity_override=intensity)
                return self._generate_workout_plan_for_split('Push Pull Legs', days=6, profile=sample_profile)

            if any(k in question_lower for k in ['upper lower','upper-lower','upper/lower','upper lower 4','upper lower routine']):
                sample_profile = {
                    'experience': 'Intermediate',
                    'available_days': 4,
                    'goal': 'Muscle Gain'
                }
                if wants_intensity:
                    intensity = self._parse_intensity_from_question(question_lower)
                    return self._generate_workout_plan_for_split('Upper Lower', days=4, profile=sample_profile, intensity_override=intensity)
                return self._generate_workout_plan_for_split('Upper Lower', days=4, profile=sample_profile)

            if any(k in question_lower for k in ['arnold split','arnold']):
                sample_profile = {
                    'experience': 'Intermediate',
                    'available_days': 6,
                    'goal': 'Muscle Gain'
                }
                intensity = self._parse_intensity_from_question(question_lower) if wants_intensity else None
                return self._generate_workout_plan_for_split('Arnold Split', days=6, profile=sample_profile, intensity_override=intensity)

            # Check if it's a meal plan request
            if any(phrase in question_lower for phrase in ['نظام غذائي', 'خطة غذائية', 'meal plan', 'nutrition plan', 'calorie plan', 'سعرات']):
                # Extract calorie number if present
                cal_match = re.search(r"(\d{3,4})", question_lower)
                target_cal = None
                if cal_match:
                    try:
                        target_cal = int(cal_match.group(1))
                    except Exception:
                        target_cal = None
                # If specific 3000 keyword, use the prebuilt variant
                if target_cal == 3000 or ('3000' in question_lower and target_cal is None):
                    meal_plan = self.meal_planner.create_3000_calorie_plan()
                    return meal_plan['daily_summary']
                # Decide protein target: prefer context; if weight loss is mentioned, set slightly higher protein per kg
                protein_target = None
                if user_context and 'weight' in user_context:
                    goal_lower = str(user_context.get('goal','')).lower()
                    if 'weight' in question_lower or 'loss' in question_lower or 'cut' in question_lower or 'خساره' in question_lower or 'نقص' in question_lower or 'خفض' in question_lower or 'weight loss' in goal_lower:
                        protein_target = float(user_context['weight']) * 1.8
                    else:
                        protein_target = float(user_context['weight']) * 1.6
                # Fallback protein target if no context
                if protein_target is None:
                    if 'weight' in question_lower and ('loss' in question_lower or 'cut' in question_lower or 'خفض' in question_lower or 'نقص' in question_lower):
                        protein_target = 120.0
                    else:
                        protein_target = 110.0
                # Default calories if none parsed
                if target_cal is None:
                    target_cal = 2500
                return self._generate_meal_plan_with_calories(target_cal, protein_target, user_context or {})
            
            # Check if it's asking about specific foods
            if any(phrase in question_lower for phrase in ['طعام', 'أكل', 'غذاء', 'food', 'meal', 'calories', 'protein', 'سعرات', 'بروتين']):
                return self._answer_food_question(question)
            
            # Check if it's asking about workout plans specifically (handle typos/variants)
            if any(phrase in question_lower for phrase in [
                'خطة تمرين','workout plan','day workout','يوم تمرين','split','routine','rotine','روتين','workout routine','workout rotine'
            ]):
                return self._answer_workout_plan_question(question)
            
            # Check if it's asking about workouts/exercises
            if any(phrase in question_lower for phrase in ['تمرين', 'تمرينات', 'workout', 'exercise', 'gym', 'جيم', 'عضلات', 'muscle']):
                return self._answer_workout_question(question)
            
            # Strict RAG-only answers: if no hits in data, reply that info is not in dataset
            relevant_foods = self.rag.search_food(question, n_results=5)
            relevant_exercises = self.rag.search_workouts(question, n_results=5)
            
            if not relevant_foods and not relevant_exercises:
                return "المعلومة المطلوبة غير متوفرة في قاعدة بياناتنا الحالية. اسأل عن تمارين، خطط، أو أطعمة موجودة في البيانات."
            
            parts = []
            if relevant_foods:
                parts.append("أطعمة ذات صلة:")
                for food in relevant_foods:
                    parts.append(f"- {food['food_name']}: {food['calories']} سعرة، {food['protein_g']}g بروتين")
            if relevant_exercises:
                parts.append("تمارين ذات صلة:")
                for exercise in relevant_exercises:
                    parts.append(f"- {exercise['exercise_name']}: {exercise.get('muscle_group','N/A')} • {exercise.get('difficulty','N/A')}")
            return "\n".join(parts)
            
        except Exception as e:
            logger.error(f"Error answering question: {e}")
            return "عذراً، حدث خطأ في الإجابة."

    def _answer_food_question(self, question: str) -> str:
        """Answer questions about food using the food database"""
        try:
            # Search for relevant foods
            relevant_foods = self.rag.search_food(question, n_results=5)
            
            if not relevant_foods:
                return "لم أجد أطعمة ذات صلة بسؤالك في قاعدة البيانات."
            
            # Build detailed food information
            food_info = []
            for food in relevant_foods:
                food_info.append(f"🍽️ {food['food_name']}")
                food_info.append(f"   📊 السعرات: {food['calories']} سعرة حرارية")
                food_info.append(f"   🥩 البروتين: {food['protein_g']} جرام")
                food_info.append(f"   📦 الحجم: {food.get('serving_size', '100g')}")
                food_info.append(f"   🏷️ الفئة: {food.get('category', 'غير محدد')}")
                food_info.append("")
            
            # Get AI explanation
            prompt = f"""
            السؤال: {question}
            
            الأطعمة المتاحة:
            {chr(10).join([f"- {f['food_name']}: {f['calories']} سعرة، {f['protein_g']}g بروتين" for f in relevant_foods])}
            
            أجب على السؤال باستخدام هذه المعلومات من قاعدة البيانات.
            """
            
            ai_response = self.model.generate_content(prompt)
            
            return f"{ai_response.text}\n\n📋 تفاصيل الأطعمة:\n{chr(10).join(food_info)}"
            
        except Exception as e:
            logger.error(f"Error answering food question: {e}")
            return "عذراً، حدث خطأ في الإجابة عن سؤال الطعام."

    def _answer_intensity_question(self, question_lower: str) -> str:
        """Return intensity guideline details from CSV only."""
        try:
            df = getattr(self.processor, 'intensity_df', None)
            if df is None or df.empty:
                return "لا توجد بيانات مستويات الشدة في CSV."

            # Try to match by level keyword (e.g., high, moderate, low)
            level_map = {
                'very high': 'Very High Intensity',
                'high': 'High Intensity',
                'moderate': 'Moderate Intensity',
                'low': 'Low Intensity'
            }
            chosen = None
            for key, val in level_map.items():
                if key in question_lower:
                    chosen = val
                    break
            # Fallback: pick by Arabic or general word
            if chosen is None:
                chosen = 'High Intensity' if 'عالي' in question_lower else None

            row = None
            if chosen and 'intensity_level' in df.columns:
                hit = df[df['intensity_level'].astype(str).str.strip().str.lower() == chosen.lower()]
                if not hit.empty:
                    row = hit.iloc[0]
            if row is None and 'intensity_guideline' in df.columns:
                # Try to match words like 'High Intensity'
                key = 'high' if 'high' in question_lower or 'عالي' in question_lower else (
                    'moderate' if 'moderate' in question_lower or 'متوسط' in question_lower else (
                    'low' if 'low' in question_lower or 'منخفض' in question_lower else ''))
                if key:
                    hit = df[df['intensity_guideline'].astype(str).str.contains(key, case=False, na=False)]
                else:
                    hit = df[df['intensity_guideline'].astype(str).str.contains('intensity', case=False, na=False)]
                if not hit.empty:
                    row = hit.iloc[0]
            if row is None:
                row = df.iloc[0]

            def g(col, default='N/A'):
                return str(row.get(col, default))

            return ("دليل الشدة (من CSV):\n"
                    f"- المستوى: {g('intensity_level')}\n"
                    f"- الاستراحة بين المجموعات: {g('rest_between_sets')} ثانية\n"
                    f"- التيمبو: {g('tempo')}\n"
                    f"- التكرارات: {g('reps_range')}\n"
                    f"- المجموعات: {g('sets_range')}\n"
                    f"- الأسلوب: {g('training_style')}\n"
                    f"- الوصف: {g('description')}")
        except Exception as e:
            logger.error(f"Error answering intensity question: {e}")
            return "تعذر قراءة دليل الشدة من CSV."

    def _answer_workout_plan_question(self, question: str) -> str:
        """Answer questions about workout plans using the workout plan database"""
        try:
            question_lower = question.lower()
            
            # Extract number of days if mentioned
            days = 3  # default
            if '6' in question_lower or 'ستة' in question_lower:
                days = 6
            elif '5' in question_lower or 'خمسة' in question_lower:
                days = 5
            elif '4' in question_lower or 'أربعة' in question_lower:
                days = 4
            elif '3' in question_lower or 'ثلاثة' in question_lower:
                days = 3
            
            # Map days to typical split if not explicitly provided
            split = None
            if any(k in question_lower for k in ['ppl','push pull legs','push-pull-legs','push pull','pushpulllegs']):
                split = 'Push Pull Legs'
                days = max(days, 6)
            elif any(k in question_lower for k in ['upper lower','upper-lower','upper/lower']):
                split = 'Upper Lower'
                days = 4 if days < 3 else days
            elif any(k in question_lower for k in ['arnold split','arnold']):
                split = 'Arnold Split'
                days = max(days, 6)
            elif any(k in question_lower for k in ['bro split','bro']):
                split = 'Bro Split'
                days = max(days, 5)
            else:
                # Infer by days
                if days <= 3:
                    split = 'Full Body'
                elif days == 4:
                    split = 'Upper Lower'
                elif days == 5:
                    split = 'Bro Split'
                else:
                    split = 'Push Pull Legs'
            
            # Generate a sample workout plan
            sample_profile = {
                'experience': 'Intermediate',
                'available_days': days,
                'weight': 70,
                'height': 175,
                'goal': 'Muscle Gain'
            }
            
            intensity = self._parse_intensity_from_question(question_lower)
            workout_plan = self._generate_workout_plan_for_split(split, days, sample_profile, intensity_override=intensity)
            
            return f"🎯 خطة تمرين لـ {days} أيام:\n\n{workout_plan}"
            
        except Exception as e:
            logger.error(f"Error answering workout plan question: {e}")
            return "عذراً، حدث خطأ في الإجابة عن سؤال خطة التمرين."

    def _answer_workout_question(self, question: str) -> str:
        """Answer questions about workouts using the exercise database"""
        try:
            df = getattr(self.processor, 'workout_df', None)
            if df is None or df.empty:
                return "لا توجد بيانات تمارين متاحة في ملف CSV."

            q = question.strip().lower()
            # Normalize: remove trailing punctuation and question marks
            q_clean = re.sub(r"[\?\!\.]$","", q).strip()
            # Exact name match first
            exact = df[df['exercise_name'].astype(str).str.lower() == q_clean]
            if exact.empty:
                # Token scoring: require at least 2 tokens present in name to accept
                tokens = [t for t in re.split(r"[^\w]+", q_clean) if len(t) > 2]
                if tokens:
                    def score_name(n: str) -> int:
                        nlow = str(n).lower()
                        return sum(1 for t in tokens if t in nlow)
                    df = df.copy()
                    df['_score'] = df['exercise_name'].apply(score_name)
                    best = df[df['_score'] >= max(2, len(tokens)//2)].sort_values('_score', ascending=False)
                    exact = best
            if exact.empty:
                # Fallback to RAG search then map back to CSV rows by name
                relevant_exercises = self.rag.search_workouts(question, n_results=5) or []
                names = [e.get('exercise_name','') for e in relevant_exercises]
                exact = df[df['exercise_name'].isin(names)]
            if exact.empty:
                return "لم أجد تمارين مطابقة في قاعدة البيانات."

            # Build output from CSV only
            lines: List[str] = []
            for _, row in exact.head(1).iterrows():
                name = str(row.get('exercise_name','Exercise'))
                lines.append(f"🏋️ {name}")
                lines.append(f"- العضلة: {row.get('muscle_group','N/A')} • المستوى: {row.get('difficulty','N/A')} • المعدات: {row.get('equipment','N/A')}")
                # sets/reps
                sr = []
                if 'sets_beginner' in row and pd.notna(row['sets_beginner']):
                    sr.append(f"مبتدئ: {int(row['sets_beginner'])} مجموعات")
                if 'sets_intermediate' in row and pd.notna(row['sets_intermediate']):
                    sr.append(f"متوسط: {int(row['sets_intermediate'])} مجموعات")
                if 'sets_advanced' in row and pd.notna(row['sets_advanced']):
                    sr.append(f"متقدم: {int(row['sets_advanced'])} مجموعات")
                if 'reps_range' in row and pd.notna(row['reps_range']):
                    sr.append(f"التكرارات: {row['reps_range']}")
                if sr:
                    lines.append("- " + ", ".join(sr))
                instr = str(row.get('instructions','')).strip()
                if instr:
                    lines.append(f"- التعليمات: {instr}")
                lines.append("")

            return "\n".join(lines).strip()
            
        except Exception as e:
            logger.error(f"Error answering workout question: {e}")
            return "عذراً، حدث خطأ في الإجابة عن سؤال التمارين."

    def _generate_workout_plan_for_split(self, split_name: str, days: int, profile: Dict, intensity_override: Dict = None) -> str:
        """Generate a plan for a specific split using workout_plan_days.csv when available."""
        try:
            plan_df = getattr(self.processor, 'workout_plans_df', None)
            if plan_df is None or plan_df.empty:
                # Fallback to generic generator
                return self._generate_workout_plan_text(profile)

            cols_lower = {c.lower(): c for c in plan_df.columns}
            split_col = cols_lower.get('split_name') or next((c for c in plan_df.columns if 'split' in c.lower()), None)
            day_col = cols_lower.get('day_number') or next((c for c in plan_df.columns if 'day' in c.lower()), None)
            focus_col = cols_lower.get('focus') or next((c for c in plan_df.columns if 'focus' in c.lower()), None)
            exercises_col = cols_lower.get('exercises') or next((c for c in plan_df.columns if 'exercise' in c.lower()), None)
            if not all([split_col, day_col, exercises_col]):
                return self._generate_workout_plan_text(profile)

            plan_days = plan_df[plan_df[split_col].astype(str).str.strip().str.lower() == split_name.lower()].copy()
            if plan_days.empty:
                return self._generate_workout_plan_text(profile)
            plan_days['_day_num'] = pd.to_numeric(plan_days[day_col], errors='coerce').fillna(0).astype(int)
            plan_days = plan_days.sort_values('_day_num').head(days)

            master_df = getattr(self.processor, 'workout_df', None)
            lines: List[str] = []
            for _, row in plan_days.iterrows():
                day_num = int(row.get('_day_num', 1))
                focus = str(row.get(focus_col, '')).strip() if focus_col in row else ''
                exercises_line = str(row.get(exercises_col, '')).strip()
                lines.append(f"اليوم {day_num} - تركيز: {focus}")
                matched = []
                if master_df is not None and not master_df.empty and exercises_line:
                    try:
                        tokens = [t for t in exercises_line.split(' ') if len(t) > 2]
                        for _, ex in master_df.iterrows():
                            ex_name = str(ex.get('exercise_name', '')).strip()
                            if not ex_name:
                                continue
                            if ex_name in exercises_line or any(tok in ex_name for tok in tokens):
                                matched.append(ex)
                    except Exception:
                        matched = []
                if matched:
                    for ex in matched[:6]:
                        name = ex.get('exercise_name', 'Exercise')
                        if intensity_override:
                            reps = intensity_override.get('reps_range', ex.get('reps_range', '8-12'))
                            # choose sets range: pick upper bound if exists
                            sets_s = str(intensity_override.get('sets_range', '')).strip()
                            sets_val = None
                            if '-' in sets_s:
                                try:
                                    parts = [int(p) for p in sets_s.split('-') if p.strip().isdigit()]
                                    if parts:
                                        sets_val = max(parts)
                                except Exception:
                                    sets_val = None
                            if sets_val is None:
                                sets_val = ex.get('sets_intermediate', ex.get('sets_beginner', 4))
                            lines.append(f"- {name}: {sets_val} مجموعات × {reps} تكرارات")
                        else:
                            reps = ex.get('reps_range', '8-12')
                            sets = ex.get('sets_beginner', 3) if profile.get('experience','').lower() == 'beginner' else ex.get('sets_intermediate', ex.get('sets_beginner', 4))
                            lines.append(f"- {name}: {sets} مجموعات × {reps} تكرارات")
                elif exercises_line:
                    lines.append(f"- {exercises_line}")
                lines.append("")
            footer = f"الخطة: {split_name} • الأيام/الأسبوع: {days}"
            if intensity_override:
                footer += f" • الشدة: {intensity_override.get('intensity_level','')}"
            lines.append(footer)
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"Error generating split plan: {e}")
            return self._generate_workout_plan_text(profile)

    def _create_fallback_plan(self, user_profile: Dict) -> str:
        """Create fallback meal plan"""
        return self._generate_meal_plan_with_calories(3000, 150, user_profile)

    def get_quick_recommendations(self, user_profile: Dict) -> Dict:
        """Get quick exercise and food recommendations"""
        try:
            recommendations = {}
            
            if self.processor.workout_df is not None:
                filtered_workouts = self.processor.workout_df[
                    self.processor.workout_df['difficulty'] == user_profile['experience']
                ]
                recommendations['exercises'] = filtered_workouts.head(6).to_dict('records')
            
            if self.processor.food_df is not None:
                recommendations['foods'] = self.processor.food_df.nlargest(6, 'protein_g').to_dict('records')
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error getting recommendations: {e}")
            return {"exercises": [], "foods": []}