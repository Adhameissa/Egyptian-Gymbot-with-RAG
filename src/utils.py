import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

def create_nutrition_chart(food_df: pd.DataFrame, selected_foods: list) -> go.Figure:
    """Create a nutrition chart for selected foods"""
    if not selected_foods:
        # Return empty chart
        fig = go.Figure()
        fig.update_layout(title="Select foods to see nutrition chart")
        return fig
    
    filtered_df = food_df[food_df['food_name'].isin(selected_foods)]
    
    # Create subplots
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=('Calories', 'Protein', 'Carbs', 'Fat'),
        specs=[[{"type": "bar"}, {"type": "bar"}],
               [{"type": "bar"}, {"type": "bar"}]]
    )
    
    # Add traces
    fig.add_trace(
        go.Bar(x=filtered_df['food_name'], y=filtered_df['calories'], name='Calories'),
        row=1, col=1
    )
    
    fig.add_trace(
        go.Bar(x=filtered_df['food_name'], y=filtered_df['protein_g'], name='Protein (g)'),
        row=1, col=2
    )
    
    fig.add_trace(
        go.Bar(x=filtered_df['food_name'], y=filtered_df['carbs_g'], name='Carbs (g)'),
        row=2, col=1
    )
    
    fig.add_trace(
        go.Bar(x=filtered_df['food_name'], y=filtered_df['fat_g'], name='Fat (g)'),
        row=2, col=2
    )
    
    fig.update_layout(height=600, showlegend=False, title_text="Nutrition Breakdown")
    return fig

def create_workout_progress_chart(workout_data: dict) -> go.Figure:
    """Create workout progress chart"""
    # This is a placeholder - you can expand this based on your tracking needs
    fig = go.Figure()
    
    # Example data structure
    if workout_data:
        weeks = list(workout_data.keys())
        strength = list(workout_data.values())
        
        fig.add_trace(go.Scatter(
            x=weeks, y=strength,
            mode='lines+markers',
            name='Strength Progress'
        ))
        
        fig.update_layout(
            title='Workout Progress Over Time',
            xaxis_title='Week',
            yaxis_title='Strength Metric'
        )
    
    return fig

def calculate_meal_totals(food_df: pd.DataFrame, selected_foods: list) -> dict:
    """Calculate total nutrition for selected foods"""
    if not selected_foods:
        return {}
    
    filtered_df = food_df[food_df['food_name'].isin(selected_foods)]
    
    totals = {
        'calories': filtered_df['calories'].sum(),
        'protein': filtered_df['protein_g'].sum(),
        'carbs': filtered_df['carbs_g'].sum(),
        'fat': filtered_df['fat_g'].sum(),
        'fiber': filtered_df['fiber_g'].sum()
    }
    
    return totals