from voice_agent import speak_with_rachel
import streamlit as st

def customer_agent_contact(vehicle_id, message_text):
    st.write(f"🗣️ Contacting customer {vehicle_id}...")
    try:
        audio_path = speak_with_rachel(message_text)
        st.audio(audio_path)
    except Exception as e:
        st.error(f"TTS failed: {e}")
