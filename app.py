import streamlit as st
import pandas as pd
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

# Page configuration
st.set_page_config(
    page_title="Egyptian Gym Assistant",
    page_icon="💪",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        color: #FF6B35;
        text-align: center;
        margin-bottom: 2rem;
    }
    .sub-header {
        color: #2E86AB;
        border-bottom: 2px solid #FF6B35;
        padding-bottom: 0.5rem;
    }
    .plan-box {
        background-color: #f0f2f6;
        padding: 1.5rem;
        border-radius: 10px;
        border-left: 5px solid #FF6B35;
        margin: 1rem 0;
        white-space: pre-wrap;
    }
    .food-card {
        background: white;
        padding: 1rem;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        margin: 0.5rem 0;
    }
    .stSpinner > div > div {
        border-top-color: #FF6B35;
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource(show_spinner=False)
def initialize_chatbot():
    """Initialize the chatbot with caching to prevent reinitialization"""
    try:
        with st.spinner("🏋️ Loading your AI fitness assistant... This may take a few seconds."):
            from src.chatbot import GymChatBot
            chatbot = GymChatBot()
            return chatbot
    except Exception as e:
        st.error(f"❌ Failed to initialize chatbot: {str(e)}")
        st.info("🔧 Please make sure you have:")
        st.info("1. Added your Gemini API key to the .env file")
        st.info("2. Installed all required packages")
        st.info("3. Added your CSV files to the data folder")
        return None

def main():
    # Header
    st.markdown('<h1 class="main-header">🇪🇬 Egyptian Gym & Nutrition Assistant</h1>', unsafe_allow_html=True)
    st.markdown("### Your AI Personal Trainer with Traditional Egyptian Food Expertise")
    
    # Initialize chatbot with caching
    chatbot = initialize_chatbot()
    
    if chatbot is None:
        st.stop()
    
    # Sidebar - User Profile
    with st.sidebar:
        st.header("👤 Your Profile")
        
        # Initialize session state for user profile
        if 'user_profile' not in st.session_state:
            st.session_state.user_profile = {
                'age': 25,
                'gender': 'Male', 
                'weight': 70,
                'height': 175,
                'experience': 'Beginner',
                'goal': 'Muscle Gain',
                'available_equipment': 'Bodyweight',
                'diet_preference': 'Traditional Egyptian',
                'available_days': 4
            }
        
        with st.form("user_profile_form"):
            col1, col2 = st.columns(2)
            with col1:
                age = st.number_input("Age", min_value=15, max_value=80, 
                                    value=st.session_state.user_profile['age'])
                weight = st.number_input("Weight (kg)", min_value=40, max_value=150, 
                                       value=st.session_state.user_profile['weight'])
                experience = st.selectbox("Experience Level", 
                                        ["Beginner", "Intermediate", "Advanced"],
                                        index=["Beginner", "Intermediate", "Advanced"].index(st.session_state.user_profile['experience']))
            with col2:
                gender = st.selectbox("Gender", ["Male", "Female"],
                                    index=["Male", "Female"].index(st.session_state.user_profile['gender']))
                height = st.number_input("Height (cm)", min_value=140, max_value=220, 
                                       value=st.session_state.user_profile['height'])
                goal = st.selectbox("Primary Goal", 
                                  ["Weight Loss", "Muscle Gain", "Strength", "Endurance", "General Fitness"],
                                  index=["Weight Loss", "Muscle Gain", "Strength", "Endurance", "General Fitness"].index(st.session_state.user_profile['goal']))
            
            equipment = st.multiselect("Available Equipment", 
                                     ["Barbell", "Dumbbells", "Machine", "Bodyweight", 
                                      "Cable Machine", "Bench", "Pull-up Bar"],
                                     default=st.session_state.user_profile['available_equipment'].split(", ") if st.session_state.user_profile['available_equipment'] != 'Bodyweight' else ["Bodyweight"])
            
            diet_preference = st.selectbox("Diet Preference", 
                                         ["Traditional Egyptian", "Mixed", "High Protein", "Balanced", "Vegetarian"],
                                         index=["Traditional Egyptian", "Mixed", "High Protein", "Balanced", "Vegetarian"].index(st.session_state.user_profile['diet_preference']))
            
            available_days = st.slider("Days per week available", 2, 7, 
                                     value=st.session_state.user_profile['available_days'])
            
            submitted = st.form_submit_button("💾 Save Profile")
            
            if submitted:
                st.session_state.user_profile = {
                    'age': age, 'gender': gender, 'weight': weight, 'height': height,
                    'experience': experience, 'goal': goal, 
                    'available_equipment': ", ".join(equipment) if equipment else "Bodyweight",
                    'diet_preference': diet_preference, 
                    'available_days': available_days
                }
                st.success("Profile saved successfully!")
                st.rerun()
        
        # Quick stats
        st.divider()
        st.subheader("📊 Quick Stats")
        user = st.session_state.user_profile
        
        tdee = chatbot.calculate_tdee(user)
        protein_needs = user['weight'] * 1.8
        
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Daily Calories", f"{tdee:.0f}")
            st.metric("Training Days", f"{user['available_days']}/week")
        with col2:
            st.metric("Protein Target", f"{protein_needs:.0f}g")
            st.metric("BMI", f"{(user['weight'] / ((user['height']/100) ** 2)):.1f}")
    
    # Main content tabs
    tab1, tab2, tab3, tab4 = st.tabs(["🏠 Dashboard", "📋 Personalized Plan", "❓ Ask Questions", "🍎 Nutrition Center"])
    
    with tab1:
        st.markdown('<h2 class="sub-header">Dashboard</h2>', unsafe_allow_html=True)
        
        user = st.session_state.user_profile
        
        # Welcome message
        st.success(f"Welcome! Ready to help you achieve your **{user['goal']}** goals!")
        
        # Quick recommendations
        st.subheader("🚀 Quick Recommendations")
        if st.button("Get Quick Exercise & Food Tips", key="quick_recs"):
            with st.spinner("Finding the best recommendations..."):
                recommendations = chatbot.get_quick_recommendations(user)
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write("**💪 Top Exercises for You:**")
                    if 'exercises' in recommendations and recommendations['exercises']:
                        for exercise in recommendations['exercises'][:4]:
                            st.write(f"• **{exercise['exercise_name']}** - {exercise['muscle_group']}")
                    else:
                        st.write("• Focus on compound movements")
                        st.write("• Start with bodyweight exercises")
                
                with col2:
                    st.write("**🍎 Food Suggestions:**")
                    if 'foods' in recommendations and recommendations['foods']:
                        for food in recommendations['foods'][:4]:
                            st.write(f"• **{food['food_name']}** - {food['calories']} cal, {food['protein_g']}g protein")
                    else:
                        st.write("• High-protein Egyptian foods")
                        st.write("• Balanced traditional meals")
        
        # Progress tracking
        st.subheader("📈 Your Fitness Journey")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Goal", user['goal'])
        with col2:
            st.metric("Level", user['experience'])
        with col3:
            st.metric("Equipment", user['available_equipment'].split(",")[0] if "," in user['available_equipment'] else user['available_equipment'])
    
    with tab2:
        st.markdown('<h2 class="sub-header">Personalized Fitness Plan</h2>', unsafe_allow_html=True)
        
        user = st.session_state.user_profile
        
        st.info(f"Creating a custom plan for **{user['experience']}** level focusing on **{user['goal']}**")
        
        col1, col2 = st.columns([1, 3])
        with col1:
            if st.button("🎯 Generate Complete Plan", type="primary", width='stretch'):
                with st.spinner("🤖 AI is creating your personalized workout and nutrition plan..."):
                    plan = chatbot.generate_personalized_plan(user)
                    st.session_state.current_plan = plan
                    st.success("Plan generated successfully!")
                    st.rerun()
        
        if 'current_plan' in st.session_state and st.session_state.current_plan:
            st.markdown('<div class="plan-box">', unsafe_allow_html=True)
            st.markdown(st.session_state.current_plan)
            st.markdown('</div>', unsafe_allow_html=True)
            
            # Download button
            plan_text = st.session_state.current_plan
            st.download_button(
                label="📥 Download Plan as Text",
                data=plan_text,
                file_name=f"fitness_plan_{user['goal'].replace(' ', '_')}.txt",
                mime="text/plain",
                width='stretch'
            )
        else:
            st.info("Click the 'Generate Complete Plan' button to create your personalized fitness plan!")
    
    with tab3:
        st.markdown('<h2 class="sub-header">Ask Fitness Questions</h2>', unsafe_allow_html=True)
        
        # Initialize chat history
        if "messages" not in st.session_state:
            st.session_state.messages = []
        
        # Display chat messages from history on app rerun
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
        
        # Chat input
        if prompt := st.chat_input("Ask about exercises, nutrition, techniques, or Egyptian foods..."):
            # Add user message to chat history
            st.session_state.messages.append({"role": "user", "content": prompt})
            
            # Display user message in chat message container
            with st.chat_message("user"):
                st.markdown(prompt)
            
            # Display assistant response in chat message container
            with st.chat_message("assistant"):
                with st.spinner("💭 Thinking..."):
                    user_context = st.session_state.user_profile
                    response = chatbot.answer_fitness_question(prompt, user_context)
                    st.markdown(response)
            
            # Add assistant response to chat history
            st.session_state.messages.append({"role": "assistant", "content": response})
        
        # Clear chat button
        if st.session_state.messages:
            if st.button("Clear Chat History", width='stretch'):
                st.session_state.messages = []
                st.rerun()
    
    with tab4:
        st.markdown('<h2 class="sub-header">Nutrition Center</h2>', unsafe_allow_html=True)
        
        food_df = chatbot.processor.food_df
        
        if food_df is not None:
            # Food database explorer
            st.subheader("🔍 Egyptian Food Database")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                category_filter = st.selectbox("Filter by Category", 
                                             ["All"] + sorted(food_df['category'].unique()))
            with col2:
                max_calories = st.slider("Max Calories", 0, 1000, 500, key="cal_filter")
            with col3:
                min_protein = st.slider("Min Protein (g)", 0, 50, 0, key="protein_filter")
            
            # Filter data
            filtered_foods = food_df.copy()
            if category_filter != "All":
                filtered_foods = filtered_foods[filtered_foods['category'] == category_filter]
            filtered_foods = filtered_foods[
                (filtered_foods['calories'] <= max_calories) & 
                (filtered_foods['protein_g'] >= min_protein)
            ]
            
            # Display filtered foods
            st.dataframe(
                filtered_foods[['food_name', 'category', 'serving_size', 'calories', 'protein_g', 'carbs_g', 'fat_g']],
                use_container_width=True,
                height=300
            )
            
            # Nutrition calculator
            st.subheader("🍽️ Meal Nutrition Calculator")
            selected_foods = st.multiselect(
                "Select foods for your meal:", 
                food_df['food_name'].tolist(),
                placeholder="Choose foods to calculate nutrition..."
            )
            
            if selected_foods:
                # Calculate totals
                meal_totals = food_df[food_df['food_name'].isin(selected_foods)][
                    ['calories', 'protein_g', 'carbs_g', 'fat_g', 'fiber_g']
                ].sum()
                
                st.subheader("📊 Meal Nutrition Summary")
                col1, col2, col3, col4, col5 = st.columns(5)
                col1.metric("Total Calories", f"{meal_totals['calories']:.0f}")
                col2.metric("Protein", f"{meal_totals['protein_g']:.1f}g")
                col3.metric("Carbs", f"{meal_totals['carbs_g']:.1f}g")
                col4.metric("Fat", f"{meal_totals['fat_g']:.1f}g")
                col5.metric("Fiber", f"{meal_totals['fiber_g']:.1f}g")
            else:
                st.info("Select foods from the list above to see nutrition information")
        
        else:
            st.error("Food data not loaded. Please check your data files.")

# This ensures the app keeps running
if __name__ == "__main__":
    main()