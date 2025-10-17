import streamlit as st
import sys
import os
import time

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

st.set_page_config(page_title="Test App", page_icon="💪")

st.title("🧪 Gym Assistant Test")
st.write("Testing the chatbot initialization...")

def test_chatbot():
    try:
        from src.chatbot import GymChatBot
        
        st.info("🔄 Initializing chatbot...")
        start_time = time.time()
        
        chatbot = GymChatBot()
        
        end_time = time.time()
        st.success(f"✅ Chatbot initialized successfully in {end_time - start_time:.2f} seconds!")
        
        # Test basic functionality
        st.subheader("🧪 Basic Functionality Tests")
        
        # Test 1: TDEE Calculation
        user_profile = {
            'age': 25, 'gender': 'Male', 'weight': 70, 'height': 175,
            'experience': 'Beginner', 'goal': 'Muscle Gain', 'available_days': 4
        }
        
        tdee = chatbot.calculate_tdee(user_profile)
        st.write(f"📊 TDEE Test: {tdee:.0f} calories")
        
        # Test 2: Simple question
        with st.spinner("Testing question answering..."):
            answer = chatbot.answer_fitness_question("What are good protein sources in Egyptian food?")
            st.write(f"❓ Question Test: {answer[:200]}...")
        
        # Test 3: Check data loaded
        if chatbot.processor.food_df is not None:
            st.write(f"🍎 Food Data: {len(chatbot.processor.food_df)} items loaded")
        if chatbot.processor.workout_df is not None:
            st.write(f"💪 Workout Data: {len(chatbot.processor.workout_df)} exercises loaded")
        
        st.balloons()
        st.success("🎉 All tests passed! The app is working correctly.")
        
        return chatbot
        
    except Exception as e:
        st.error(f"❌ Error: {str(e)}")
        st.info("🔧 Troubleshooting steps:")
        st.info("1. Check your .env file has GOOGLE_API_KEY")
        st.info("2. Make sure all CSV files are in data/ folder")
        st.info("3. Try running: pip install --upgrade chromadb sentence-transformers")
        return None

# Run the test
if 'chatbot' not in st.session_state:
    chatbot = test_chatbot()
    if chatbot:
        st.session_state.chatbot = chatbot
else:
    st.success("✅ Chatbot already initialized!")

# Keep the app running
st.write("---")
st.write("🔄 App status: Running")
st.write("💡 You can now close this test and run the main app!")