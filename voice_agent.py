import os
import requests
import random
from dotenv import load_dotenv
import streamlit as st
from datetime import datetime

load_dotenv()
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")

RACHEL_VOICE_ID = "pMsXgVXv3BLzUgSXRplE"  # pre-defined Rachel voice

def customer_agent_contact_tts(vehicle_id, message_text):
    agent_id = "customer_agent_v1"
    
    # Log action in UEBA (optional: integrate with your existing UEBA)
    st.session_state.ueba_log.append({
        "timestamp": str(st.time()),
        "agent_id": agent_id,
        "action": "initiate_contact",
        "resource": f"customer:{vehicle_id}",
        "status": "ok"
    })
    
    # Call ElevenLabs API to generate speech
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{RACHEL_VOICE_ID}"
    headers = {
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
        "xi-api-key": ELEVENLABS_API_KEY
    }
    data = {
        "text": message_text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.6,
            "similarity_boost": 0.85
        }
    }
    # quick check for API key
    if not ELEVENLABS_API_KEY:
        st.error("ELEVENLABS_API_KEY is not set in environment. TTS will fail.")
        return None

    try:
        response = requests.post(url, json=data, headers=headers)
        if response.status_code == 200:
            audio_path = "customer_msg.mp3"
            with open(audio_path, "wb") as f:
                f.write(response.content)
            # Play audio in Streamlit
            st.audio(audio_path, format="audio/mp3")
            # Simulate customer reply
            if random.random() < 0.8:
                reply = "Yes, please schedule the service."
            else:
                reply = "Not right now."
            st.session_state.ueba_log.append({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "agent_id": agent_id,
                "action": "receive_reply",
                "params": {"reply": reply}
            })
            return reply
        else:
            st.error(f"TTS API error: {response.text}")
            return None
    except Exception as e:
        st.error(f"TTS request failed: {e}")
        return None


def speak_with_rachel(text, output_path="customer_msg.mp3"):
    """Convenience wrapper: generate speech for arbitrary text and return audio path."""
    # Reuse the same TTS logic but without vehicle_id context
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{RACHEL_VOICE_ID}"
    headers = {
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
        "xi-api-key": ELEVENLABS_API_KEY
    }
    data = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.6, "similarity_boost": 0.85}
    }
    if not ELEVENLABS_API_KEY:
        raise RuntimeError("ELEVENLABS_API_KEY not set")
    try:
        resp = requests.post(url, json=data, headers=headers)
        if resp.status_code == 200:
            with open(output_path, "wb") as f:
                f.write(resp.content)
            return output_path
        else:
            raise RuntimeError(f"TTS error: {resp.status_code} {resp.text}")
    except Exception:
        raise


