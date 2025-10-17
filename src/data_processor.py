import pandas as pd
import os
from typing import Dict, List, Any
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GymDataProcessor:
    def __init__(self, data_dir: str = "data"):
        self.data_dir = data_dir
        self.food_df = None
        self.workout_df = None
        self.workout_splits_df = None
        self.workout_plans_df = None
        self.intensity_df = None
        self.volume_df = None
        self.frequency_df = None
        
    def load_all_data(self) -> 'GymDataProcessor':
        """Load all CSV data from the data directory"""
        try:
            # Load food data
            food_path = os.path.join(self.data_dir, "food.csv")
            if os.path.exists(food_path):
                try:
                    # Try with error handling for malformed CSV
                    self.food_df = pd.read_csv(food_path, on_bad_lines='skip', quoting=1)
                    logger.info(f"Loaded food data with {len(self.food_df)} items")
                except Exception as e:
                    logger.warning(f"Error reading food CSV, trying with different settings: {e}")
                    # Fallback: read with more lenient settings
                    self.food_df = pd.read_csv(food_path, on_bad_lines='skip', engine='python')
                    logger.info(f"Loaded food data with {len(self.food_df)} items (fallback)")
            else:
                logger.warning(f"Food data file not found at {food_path}")
            
            # Load workout data (prefer split CSVs if present)
            exercises_path = os.path.join(self.data_dir, "exercises.csv")
            splits_path = os.path.join(self.data_dir, "workout_splits.csv")
            plans_path = os.path.join(self.data_dir, "workout_plan_days.csv")
            intensity_path = os.path.join(self.data_dir, "intensity_guidelines.csv")
            volume_path = os.path.join(self.data_dir, "muscle_group_volume.csv")
            freq_path = os.path.join(self.data_dir, "training_frequency.csv")

            if os.path.exists(exercises_path):
                self.workout_df = pd.read_csv(exercises_path)
                logger.info(f"Loaded workout data with {len(self.workout_df)} exercises")
                if os.path.exists(splits_path):
                    self.workout_splits_df = pd.read_csv(splits_path)
                    logger.info(f"Loaded workout splits with {len(self.workout_splits_df)} splits")
                if os.path.exists(plans_path):
                    self.workout_plans_df = pd.read_csv(plans_path)
                    logger.info(f"Loaded workout plans with {len(self.workout_plans_df)} plans")
                if os.path.exists(intensity_path):
                    self.intensity_df = pd.read_csv(intensity_path)
                    logger.info(f"Loaded intensity guidelines with {len(self.intensity_df)} levels")
                if os.path.exists(volume_path):
                    self.volume_df = pd.read_csv(volume_path)
                    logger.info(f"Loaded muscle volume data with {len(self.volume_df)} groups")
                if os.path.exists(freq_path):
                    self.frequency_df = pd.read_csv(freq_path)
                    logger.info(f"Loaded training frequency with {len(self.frequency_df)} levels")
            else:
                workout_path = os.path.join(self.data_dir, "gymworkout.csv")
                if os.path.exists(workout_path):
                    self.workout_df = pd.read_csv(workout_path)
                    logger.info(f"Loaded workout data with {len(self.workout_df)} exercises")
                
                # Load additional workout data from the same file
                try:
                    # Extract workout splits
                    splits_start = self.workout_df[self.workout_df['exercise_name'] == 'workout_split'].index[0] + 1
                    splits_end = self.workout_df[self.workout_df['exercise_name'] == 'workout_plan_day'].index[0]
                    self.workout_splits_df = self.workout_df.iloc[splits_start:splits_end].copy()
                    # Reheader splits section if first row contains headers
                    try:
                        header = self.workout_splits_df.iloc[0].tolist()
                        if len(header) == len(self.workout_splits_df.columns):
                            data = self.workout_splits_df.iloc[1:].copy()
                            data.columns = [str(c).strip() for c in header]
                            self.workout_splits_df = data.reset_index(drop=True)
                            # Normalize column names
                            if 'workout_split' in self.workout_splits_df.columns:
                                self.workout_splits_df = self.workout_splits_df.rename(columns={'workout_split':'split_name'})
                            if 'days_per_week' in self.workout_splits_df.columns:
                                self.workout_splits_df['days_per_week'] = pd.to_numeric(self.workout_splits_df['days_per_week'], errors='coerce')
                    except Exception:
                        pass
                    logger.info(f"Loaded workout splits with {len(self.workout_splits_df)} splits")
                    
                    # Extract workout plans
                    plans_start = self.workout_df[self.workout_df['exercise_name'] == 'workout_plan_day'].index[0] + 1
                    plans_end = self.workout_df[self.workout_df['exercise_name'] == 'intensity_guideline'].index[0]
                    self.workout_plans_df = self.workout_df.iloc[plans_start:plans_end].copy()
                    # Reheader workout plan days section
                    try:
                        header = self.workout_plans_df.iloc[0].tolist()
                        if len(header) == len(self.workout_plans_df.columns):
                            data = self.workout_plans_df.iloc[1:].copy()
                            data.columns = [str(c).strip() for c in header]
                            self.workout_plans_df = data.reset_index(drop=True)
                            # Ensure expected columns exist
                            # Prefer canonical names if present
                            # If not, keep as-is; the chatbot has alternate mapping fallback
                            if 'day_number' in self.workout_plans_df.columns:
                                self.workout_plans_df['day_number'] = pd.to_numeric(self.workout_plans_df['day_number'], errors='coerce')
                    except Exception:
                        pass
                    logger.info(f"Loaded workout plans with {len(self.workout_plans_df)} plans")
                    
                    # Extract intensity guidelines
                    intensity_start = self.workout_df[self.workout_df['exercise_name'] == 'intensity_guideline'].index[0] + 1
                    intensity_end = self.workout_df[self.workout_df['exercise_name'] == 'muscle_group_volume'].index[0]
                    self.intensity_df = self.workout_df.iloc[intensity_start:intensity_end].copy()
                    try:
                        header = self.intensity_df.iloc[0].tolist()
                        if len(header) == len(self.intensity_df.columns):
                            data = self.intensity_df.iloc[1:].copy()
                            data.columns = [str(c).strip() for c in header]
                            self.intensity_df = data.reset_index(drop=True)
                    except Exception:
                        pass
                    logger.info(f"Loaded intensity guidelines with {len(self.intensity_df)} levels")
                    
                    # Extract muscle group volume
                    volume_start = self.workout_df[self.workout_df['exercise_name'] == 'muscle_group_volume'].index[0] + 1
                    volume_end = self.workout_df[self.workout_df['exercise_name'] == 'training_frequency'].index[0]
                    self.volume_df = self.workout_df.iloc[volume_start:volume_end].copy()
                    try:
                        header = self.volume_df.iloc[0].tolist()
                        if len(header) == len(self.volume_df.columns):
                            data = self.volume_df.iloc[1:].copy()
                            data.columns = [str(c).strip() for c in header]
                            self.volume_df = data.reset_index(drop=True)
                    except Exception:
                        pass
                    logger.info(f"Loaded muscle volume data with {len(self.volume_df)} groups")
                    
                    # Extract training frequency
                    frequency_start = self.workout_df[self.workout_df['exercise_name'] == 'training_frequency'].index[0] + 1
                    self.frequency_df = self.workout_df.iloc[frequency_start:].copy()
                    try:
                        header = self.frequency_df.iloc[0].tolist()
                        if len(header) == len(self.frequency_df.columns):
                            data = self.frequency_df.iloc[1:].copy()
                            data.columns = [str(c).strip() for c in header]
                            self.frequency_df = data.reset_index(drop=True)
                    except Exception:
                        pass
                    logger.info(f"Loaded training frequency with {len(self.frequency_df)} levels")
                    
                except Exception as e:
                    logger.warning(f"Could not parse structured workout data: {e}")
                    # Create basic workout splits based on available data
                    self._create_basic_workout_splits()
                    
                else:
                    logger.warning("No workout CSVs found; using defaults")
                    self._create_basic_workout_splits()
            
            return self
            
        except Exception as e:
            logger.error(f"Error loading data: {e}")
            raise
    
    def _create_basic_workout_splits(self):
        """Create basic workout splits if structured data is not available"""
        logger.info("Creating basic workout splits from exercise data")
        
        # Create basic splits based on muscle groups
        self.workout_splits_df = pd.DataFrame({
            'split_name': ['Upper Lower', 'Push Pull Legs', 'Full Body'],
            'days_per_week': [4, 6, 3],
            'difficulty': ['Beginner', 'Intermediate', 'Beginner'],
            'focus': ['Balanced strength', 'Hypertrophy volume', 'Total body strength']
        })
        
        self.workout_plans_df = pd.DataFrame({
            'split_name': ['Upper Lower', 'Upper Lower', 'Full Body', 'Full Body'],
            'day_number': [1, 2, 1, 2],
            'focus': ['Upper Body', 'Lower Body', 'Total Body', 'Total Body'],
            'exercises': [
                'Barbell Bench Press Barbell Row Overhead Press',
                'Barbell Squat Romanian Deadlift Leg Press',
                'Barbell Squat Barbell Bench Press Barbell Row',
                'Deadlift Incline Dumbbell Press Lat Pulldown'
            ]
        })

    def get_food_recommendations(self, max_calories: int = 500, min_protein: int = 0, category: str = None) -> pd.DataFrame:
        """Get food recommendations based on criteria"""
        if self.food_df is None:
            return pd.DataFrame()
        
        filtered_foods = self.food_df.copy()
        
        if max_calories:
            filtered_foods = filtered_foods[filtered_foods['calories'] <= max_calories]
        if min_protein:
            filtered_foods = filtered_foods[filtered_foods['protein_g'] >= min_protein]
        if category and category != "All":
            filtered_foods = filtered_foods[filtered_foods['category'] == category]
        
        return filtered_foods.sort_values('protein_g', ascending=False)

    def get_exercises_by_criteria(self, muscle_group: str = None, difficulty: str = None, equipment: str = None) -> pd.DataFrame:
        """Get exercises filtered by criteria"""
        if self.workout_df is None:
            return pd.DataFrame()
        
        filtered = self.workout_df.copy()
        
        if muscle_group and muscle_group != "All":
            filtered = filtered[filtered['muscle_group'] == muscle_group]
        if difficulty and difficulty != "All":
            filtered = filtered[filtered['difficulty'] == difficulty]
        if equipment and equipment != "All":
            filtered = filtered[filtered['equipment'] == equipment]
        
        return filtered
    
    def get_workout_plan_for_level(self, experience_level: str, days_per_week: int) -> Dict:
        """Get appropriate workout plan based on experience level and available days"""
        if self.workout_splits_df is None:
            return {}
        
        # Filter splits by experience level and days
        try:
            suitable_splits = self.workout_splits_df[
                (self.workout_splits_df['difficulty'].astype(str).str.contains(experience_level, case=False, na=False)) |
                (self.workout_splits_df['days_per_week'] == days_per_week)
            ]
        except Exception:
            suitable_splits = self.workout_splits_df
        
        if len(suitable_splits) > 0:
            best_split = suitable_splits.iloc[0]
            def resolve(col_candidates):
                for c in col_candidates:
                    if c in best_split.index:
                        return best_split[c]
                return None
            split_name = resolve(['split_name','workout_split','split','name'])
            focus = resolve(['focus','description'])
            dpp = resolve(['days_per_week','days','frequency'])
            return {
                'split_name': split_name or 'Custom Split',
                'days_per_week': int(pd.to_numeric(dpp, errors='coerce')) if dpp is not None else days_per_week,
                'focus': focus or 'Custom workout plan',
                'description': focus or 'Custom workout plan'
            }
        
        return {}