import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import logging
from typing import List, Dict, Any
import re

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SimpleRAG:
    def __init__(self, food_df: pd.DataFrame, workout_df: pd.DataFrame, processor):
        self.food_df = food_df
        self.workout_df = workout_df
        self.processor = processor
        self.food_vectorizer = None
        self.workout_vectorizer = None
        self.food_tfidf = None
        self.workout_tfidf = None
        
        self._build_indices()
    
    def _build_indices(self):
        """Build TF-IDF indices for food and workout data"""
        try:
            # Food index
            if self.food_df is not None:
                food_texts = []
                for _, row in self.food_df.iterrows():
                    text = f"{row['food_name']} {row['category']} {row['description']} {row['calories']} calories {row['protein_g']} protein {row['carbs_g']} carbs {row['fat_g']} fat"
                    food_texts.append(self._clean_text(text))
                
                self.food_vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
                self.food_tfidf = self.food_vectorizer.fit_transform(food_texts)
                logger.info(f"Built food index with {len(food_texts)} items")
            
            # Workout index
            if self.workout_df is not None:
                workout_texts = []
                for _, row in self.workout_df.iterrows():
                    text = f"{row['exercise_name']} {row['muscle_group']} {row['equipment']} {row['instructions']} {row['difficulty']} {row['exercise_type']}"
                    workout_texts.append(self._clean_text(text))
                
                self.workout_vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
                self.workout_tfidf = self.workout_vectorizer.fit_transform(workout_texts)
                logger.info(f"Built workout index with {len(workout_texts)} exercises")
                
        except Exception as e:
            logger.error(f"Error building indices: {e}")
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        text = re.sub(r'\s+', ' ', text)
        text = text.lower().strip()
        return text
    
    def search_food(self, query: str, n_results: int = 5) -> List[Dict]:
        """Search food data using TF-IDF cosine similarity"""
        if self.food_vectorizer is None or self.food_tfidf is None:
            return []
        
        try:
            query_vec = self.food_vectorizer.transform([self._clean_text(query)])
            similarities = cosine_similarity(query_vec, self.food_tfidf).flatten()
            
            top_indices = similarities.argsort()[-n_results:][::-1]
            
            results = []
            for idx in top_indices:
                if similarities[idx] > 0.1:
                    row = self.food_df.iloc[idx]
                    results.append({
                        'food_name': row['food_name'],
                        'category': row['category'],
                        'serving_size': row['serving_size'],
                        'calories': row['calories'],
                        'protein_g': row['protein_g'],
                        'carbs_g': row['carbs_g'],
                        'fat_g': row['fat_g'],
                        'description': row['description'],
                        'score': float(similarities[idx])
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Error searching food: {e}")
            return []
    
    def search_workouts(self, query: str, n_results: int = 5) -> List[Dict]:
        """Search workout data using TF-IDF cosine similarity"""
        if self.workout_vectorizer is None or self.workout_tfidf is None:
            return []
        
        try:
            query_vec = self.workout_vectorizer.transform([self._clean_text(query)])
            similarities = cosine_similarity(query_vec, self.workout_tfidf).flatten()
            
            top_indices = similarities.argsort()[-n_results:][::-1]
            
            results = []
            for idx in top_indices:
                if similarities[idx] > 0.1:
                    row = self.workout_df.iloc[idx]
                    results.append({
                        'exercise_name': row['exercise_name'],
                        'muscle_group': row['muscle_group'],
                        'equipment': row['equipment'],
                        'difficulty': row['difficulty'],
                        'sets_beginner': row['sets_beginner'],
                        'reps_range': row['reps_range'],
                        'instructions': row['instructions'],
                        'score': float(similarities[idx])
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Error searching workouts: {e}")
            return []
    
    def get_workout_plan(self, experience_level: str, days_per_week: int, goal: str) -> Dict:
        """Get a complete workout plan based on user parameters"""
        plan = self.processor.get_workout_plan_for_level(experience_level, days_per_week)
        
        if plan:
            # Get appropriate exercises for the level
            suitable_exercises = self.processor.get_exercises_by_criteria(
                difficulty=experience_level
            )
            
            plan['sample_exercises'] = suitable_exercises.head(10).to_dict('records')
        
        return plan
    
    def get_muscle_gain_nutrition_plan(self, daily_calories: float, protein_needs: float) -> Dict:
        """Create a muscle gain nutrition plan using Egyptian foods"""
        if self.food_df is None:
            return {}
        
        # Get high protein foods
        high_protein_foods = self.food_df.nlargest(10, 'protein_g')
        
        # Categorize foods
        breakfast_foods = self.food_df[self.food_df['category'].isin(['Breakfast', 'Dairy'])]
        main_dishes = self.food_df[self.food_df['category'] == 'Main Dish']
        protein_sources = self.food_df[self.food_df['protein_g'] > 15]
        
        return {
            'daily_calories': daily_calories,
            'daily_protein': protein_needs,
            'high_protein_foods': high_protein_foods.to_dict('records'),
            'breakfast_options': breakfast_foods.to_dict('records'),
            'main_dish_options': main_dishes.to_dict('records'),
            'protein_sources': protein_sources.to_dict('records')
        }