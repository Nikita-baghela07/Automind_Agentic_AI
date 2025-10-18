import streamlit as st
import time
import random
from collections import deque, defaultdict
from datetime import datetime, timedelta
import pandas as pd
import matplotlib.pyplot as plt
import json
from voice_agent import speak_with_rachel
import random
import os
import requests
from dotenv import load_dotenv
import os
import pathlib
import streamlit as st

# ---- FIXED ENV LOADER (works with Streamlit) ----

env_path = pathlib.Path(__file__).parent.resolve() / ".env"
if not env_path.exists():
    st.error(f".env file not found at: {env_path}")
else:
    load_dotenv(dotenv_path=env_path, override=True)
    key_loaded = os.getenv("ELEVENLABS_API_KEY")
    if not key_loaded:
        st.warning("⚠️ ELEVENLABS_API_KEY not loaded. Check your .env formatting.")


# ---- ElevenLabs Voice Config ----
load_dotenv()
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
RACHEL_VOICE_ID = "pMsXgVXv3BLzUgSXRplE"  # Rachel’s default voice ID

def speak_with_rachel(text, output_path="customer_msg.mp3"):
    """Generate speech from text using ElevenLabs (Rachel voice)."""
    if not ELEVENLABS_API_KEY:
        st.warning("No ElevenLabs API key found in .env file. Skipping voice output.")
        return None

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

    try:
        response = requests.post(url, json=data, headers=headers)
        print("DEBUG: TTS Response Code =", response.status_code)

        if response.status_code == 200:
            with open(output_path, "wb") as f:
                f.write(response.content)
            return output_path
        else:
            st.error(f"TTS Error: {response.text}")
            return None
    except Exception as e:
        st.error(f"TTS Request failed: {e}")
        return None



st.set_page_config(page_title='AutoMind Demo', layout='wide')

# ------- Config -------
VEHICLE_ID = "VIN12345"
ANOMALY_TEMP_THRESHOLD = 95.0
VIBRATION_THRESHOLD = 0.12

# ------- Helpers & State init -------
if 'telemetry' not in st.session_state:
    st.session_state.telemetry = []  # list of dicts with timestamp and telemetry
if 'events' not in st.session_state:
    st.session_state.events = []  # recorded diagnosis events
if 'ueba_log' not in st.session_state:
    st.session_state.ueba_log = []  # UEBA alerts and action logs
if 'service_centers' not in st.session_state:
    st.session_state.service_centers = [
        {"center_id": "SC001", "name": "Metro Service Hub", "slots": deque([
            "2025-10-20 10:00", "2025-10-20 11:00", "2025-10-20 14:00"] )},
        {"center_id": "SC002", "name": "Tier-2 QuickFix", "slots": deque([
            "2025-10-21 09:00", "2025-10-21 13:00"] )},
    ]
if 'running' not in st.session_state:
    st.session_state.running = False
if 'manual_force_anomaly' not in st.session_state:
    st.session_state.manual_force_anomaly = False
if 'blocked_agents' not in st.session_state:
    st.session_state.blocked_agents = set()
if 'action_counts' not in st.session_state:
    st.session_state.action_counts = defaultdict(int)
if 'last_diagnosis' not in st.session_state:
    st.session_state.last_diagnosis = {}

# ------- UEBA Functions -------
ACTION_RATE_WINDOW = 10  # seconds tolerance for UI demo
ACTION_RATE_THRESHOLD = 6  # num actions in window for demo

def log_action(agent_id, action, resource=None, params=None, status="ok"):
    ts = datetime.utcnow().isoformat() + "Z"
    entry = {"timestamp": ts, "agent_id": agent_id, "action": action, "resource": resource, "params": params, "status": status}
    st.session_state.ueba_log.append(entry)
    # increment simple counter for demo (not time-windowed here for simplicity)
    st.session_state.action_counts[agent_id] += 1
    # quick-rate alert demo: if over threshold, append alert
    if st.session_state.action_counts[agent_id] > ACTION_RATE_THRESHOLD:
        alert = {"timestamp": ts, "agent_id": agent_id, "alert": f"High action rate by {agent_id}"}
        st.session_state.ueba_log.append(alert)

def flag_unauthorized(agent_id, action, details="unauthorized access attempted"):
    ts = datetime.utcnow().isoformat() + "Z"
    alert = {"timestamp": ts, "agent_id": agent_id, "action": action, "alert": details}
    st.session_state.ueba_log.append(alert)
    # also mark as blocked for demo
    st.session_state.blocked_agents.add(agent_id)

# ------- Telemetry generator -------
def generate_telemetry_tick(base_temp=85.0):
    spike = 0.0
    if random.random() < 0.12 or st.session_state.manual_force_anomaly:
        spike = random.uniform(12.0, 25.0)
    engine_temp = round(base_temp + random.uniform(-2.0, 3.0) + spike, 2)
    oil_pressure = round(random.uniform(1.5, 2.5), 2)
    vibration = round(random.uniform(0.03, 0.15), 3)
    mileage = random.randint(20000, 80000)
    return {
        "vehicle_id": VEHICLE_ID,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "telemetry": {
            "engine_temp": engine_temp,
            "oil_pressure": oil_pressure,
            "vibration_rms": vibration,
            "mileage": mileage
        }
    }

# ------- Agents (simplified) -------
def data_agent_analyze(telemetry_event):
    log_action("data_agent_v1", "analyze_telemetry", resource=f"vehicle:{telemetry_event['vehicle_id']}")
    telemetry = telemetry_event["telemetry"]
    anomalies = []
    if telemetry["engine_temp"] > ANOMALY_TEMP_THRESHOLD:
        anomalies.append({"type": "engine_temp_high", "value": telemetry["engine_temp"]})
    if telemetry["vibration_rms"] > VIBRATION_THRESHOLD:
        anomalies.append({"type": "vibration_high", "value": telemetry["vibration_rms"]})
    return {"vehicle_id": telemetry_event["vehicle_id"], "timestamp": telemetry_event["timestamp"], "anomalies": anomalies}

def diagnosis_agent_diagnose(analysis_result):
    agent_id = "diagnosis_agent_v1"
    # check blocked
    if agent_id in st.session_state.blocked_agents:
        log_action(agent_id, "attempted_action_blocked", status="blocked")
        return {"vehicle_id": analysis_result["vehicle_id"], "prediction": None, "confidence": 0.0, "note": "blocked"}
    log_action(agent_id, "read_maintenance_history", resource=f"maintenance_db:{analysis_result['vehicle_id']}")
    # simulate occasional unauthorized attempt
    if random.random() < 0.12:
        flag_unauthorized(agent_id, "read_customer_pii", "attempted access to PII (blocked)")
        return {"vehicle_id": analysis_result["vehicle_id"], "prediction": None, "confidence": 0.0, "note": "blocked"}
    log_action(agent_id, "run_prediction")
    anomalies = analysis_result["anomalies"]
    if not anomalies:
        return {"vehicle_id": analysis_result["vehicle_id"], "prediction": "no_issue", "confidence": 0.05}
    if any(a["type"] == "engine_temp_high" for a in anomalies):
        pred = "cooling_system_failure"
        conf = min(0.9, 0.5 + (anomalies[0]["value"] - ANOMALY_TEMP_THRESHOLD) / 50)
    elif any(a["type"] == "vibration_high" for a in anomalies):
        pred = "bearing_or_mount_issue"
        conf = 0.6
    else:
        pred = "unknown"
        conf = 0.4
    return {"vehicle_id": analysis_result["vehicle_id"], "prediction": pred, "confidence": round(conf,2)}

def customer_agent_contact(vehicle_id, message):
    agent_id = "customer_agent_v1"
    if agent_id in st.session_state.blocked_agents:
        log_action(agent_id, "initiate_contact_blocked", status="blocked")
        return "blocked"

    log_action(agent_id, "initiate_contact", resource=f"customer:{vehicle_id}")

    # --- Voice Output Integration (Rachel) ---
    st.write("🗣️ **Rachel (Voice Agent):**")
    audio_path = speak_with_rachel(message)
    if audio_path:
        st.audio(audio_path, format="audio/mp3")
    else:
        st.info(message)  # fallback if TTS fails

    # --- Simulated Customer Reply ---
    if random.random() < 0.8:
        reply = "Yes, please schedule the service."
    else:
        reply = "Not right now."

    st.write(f"👤 **Customer:** {reply}")
    log_action(agent_id, "receive_reply", params={"reply": reply})
    return reply


def scheduling_agent_book():
    agent_id = "scheduling_agent_v1"
    if agent_id in st.session_state.blocked_agents:
        log_action(agent_id, "book_slot_blocked", status="blocked")
        return None
    log_action(agent_id, "check_availability")
    for center in st.session_state.service_centers:
        if center["slots"]:
            slot = center["slots"].popleft()
            confirmation = {"center_id": center["center_id"], "center_name": center["name"], "slot": slot}
            log_action(agent_id, "book_slot", resource=f"service_center:{center['center_id']}", params=confirmation)
            return confirmation
    log_action(agent_id, "no_slots_available")
    return None

def insights_agent_record(vehicle_id, prediction, confidence, telemetry_snapshot):
    agent_id = "insights_agent_v1"
    log_action(agent_id, "record_event", resource=f"insights:{vehicle_id}")
    st.session_state.events.append({"vehicle_id": vehicle_id, "prediction": prediction, "confidence": confidence, "telemetry": telemetry_snapshot, "timestamp": datetime.utcnow().isoformat()+"Z"})

def generate_rca_summary():
    if not st.session_state.events:
        return []
    df = pd.DataFrame(st.session_state.events)
    grouped = df.groupby("prediction").size().reset_index(name="count").sort_values("count", ascending=False)
    return grouped.to_dict(orient="records")

# ------- Layout -------
st.title("AutoMind — Agentic AI Demo (Streamlit)")
st.markdown("Master Agent orchestrates Worker Agents for predictive maintenance, scheduling, customer engagement, and UEBA security. Use controls to start/stop the live simulation and force anomalies.")

col1, col2 = st.columns([2,1])

with col1:
    st.subheader("Live Telemetry Stream")
    placeholder_chart = st.empty()
    placeholder_text = st.empty()

with col2:
    st.subheader("Controls & Manual Overrides")
    start = st.button("Start Simulation")
    stop = st.button("Stop Simulation")
    force_anomaly = st.button("Force Anomaly (next tick)")
    block_diag = st.button("Block Diagnosis Agent (toggle)")
    reset = st.button("Reset Simulation")
    st.markdown("---")
    st.subheader("UEBA Alerts")
    ueba_box = st.empty()

# Control handlers
if start:
    st.session_state.running = True
if stop:
    st.session_state.running = False
if force_anomaly:
    st.session_state.manual_force_anomaly = True
if block_diag:
    if "diagnosis_agent_v1" in st.session_state.blocked_agents:
        st.session_state.blocked_agents.remove("diagnosis_agent_v1")
        st.warning("Diagnosis agent unblocked.")
    else:
        st.session_state.blocked_agents.add("diagnosis_agent_v1")
        st.error("Diagnosis agent blocked.")
if reset:
    st.session_state.telemetry = []
    st.session_state.events = []
    st.session_state.ueba_log = []
    st.session_state.service_centers = [
        {"center_id": "SC001", "name": "Metro Service Hub", "slots": deque([
            "2025-10-20 10:00", "2025-10-20 11:00", "2025-10-20 14:00"] )},
        {"center_id": "SC002", "name": "Tier-2 QuickFix", "slots": deque([
            "2025-10-21 09:00", "2025-10-21 13:00"] )},
    ]
    st.session_state.blocked_agents = set()
    st.session_state.action_counts = defaultdict(int)
    st.session_state.last_diagnosis = {}
    st.session_state.manual_force_anomaly = False
    st.success("Simulation reset.")

# ------- Simulation Loop -------
if st.session_state.running:
    for i in range(200):  # run until stopped by user (streamlit rerun needed to stop reliably)
        try:
            telemetry = generate_telemetry_tick()
            st.session_state.telemetry.append(telemetry)
            # analysis
            analysis = data_agent_analyze(telemetry)
            diagnosis = diagnosis_agent_diagnose(analysis)
            if diagnosis.get("prediction") is None:
                # blocked or no diagnosis
                st.session_state.last_diagnosis = {"prediction": None, "confidence": 0.0, "note": "blocked or none"}
            else:
                st.session_state.last_diagnosis = {"prediction": diagnosis["prediction"], "confidence": diagnosis["confidence"]}
                insights_agent_record(telemetry["vehicle_id"], diagnosis["prediction"], diagnosis["confidence"], telemetry["telemetry"])
                # engage customer if confident
                if diagnosis["confidence"] >= 0.5:
                    msg = f"we detected {diagnosis['prediction']} (confidence {diagnosis['confidence']}). Schedule service?"
                    reply = customer_agent_contact(telemetry["vehicle_id"], msg)
                    if "yes" in reply.lower():
                        confirmation = scheduling_agent_book()
                        if confirmation:
                            st.success(f"Appointment booked: {confirmation['center_name']} at {confirmation['slot']}")
                        else:
                            st.warning("No slots available.")
            # reset manual anomaly flag after using it once
            if st.session_state.manual_force_anomaly:
                st.session_state.manual_force_anomaly = False
            # Update charts
            df = pd.DataFrame([{"ts": t["timestamp"], **t["telemetry"]} for t in st.session_state.telemetry[-60:]])
            if df.empty:
                time.sleep(0.5)
                continue
            # plot engine_temp and vibration over time using matplotlib (one figure per chart)
            fig1, ax1 = plt.subplots()
            ax1.plot(pd.to_datetime(df['ts']), df['engine_temp'])
            ax1.set_title('Engine Temp Over Time')
            ax1.set_ylabel('°C')
            ax1.grid(True)
            fig2, ax2 = plt.subplots()
            ax2.plot(pd.to_datetime(df['ts']), df['vibration_rms'])
            ax2.set_title('Vibration RMS Over Time')
            ax2.set_ylabel('g')
            ax2.grid(True)
            # display charts
            placeholder_chart.pyplot(fig1)
            placeholder_chart.pyplot(fig2)
            # display status and last diagnosis
            placeholder_text.markdown(f"**Last Telemetry:** {st.session_state.telemetry[-1]['telemetry']}\n\n**Last Diagnosis:** {st.session_state.last_diagnosis}")
            # display UEBA alerts
            ueba_box.write(st.session_state.ueba_log[-6:][::-1])  # show last 6 entries
            time.sleep(1.0)
            # allow stop via session_state change
            if not st.session_state.running:
                break
        except Exception as e:
            st.error(f"Simulation error: {e}")
            break
else:
    st.info("Simulation is stopped. Click Start Simulation to run live demo.")

# ------- RCA / Insights -------
st.markdown('---')
st.subheader('Manufacturing Insights (RCA-like)')
st.write(generate_rca_summary())

st.markdown('---')
st.subheader('Agent Action Log (UEBA)')
st.write(pd.DataFrame(st.session_state.ueba_log)[-20:][::-1] if st.session_state.ueba_log else 'No actions logged yet.')

st.markdown('---')


st.set_page_config(page_title="AutoMind Agentic AI", page_icon="🚗")
st.title("🚗 AutoMind – Agentic AI Maintenance Demo")

if "ueba_log" not in st.session_state:
    st.session_state.ueba_log = []

st.sidebar.header("⚙️ Agent Controls")
manual_text = st.sidebar.text_area("Manual override (optional)")
simulate_btn = st.sidebar.button("▶️ Run Simulation")

def log_action(agent, action, detail):
    st.session_state.ueba_log.append({
        "agent": agent,
        "action": action,
        "detail": detail
    })

def data_analysis_agent():
    health = random.choice(["Oil Pressure Low", "Brake Pad Wear", "Battery Degradation"])
    confidence = round(random.uniform(0.7, 0.95), 2)
    log_action("DataAgent", "predict", f"{health} ({confidence})")
    return health, confidence

def customer_engagement_agent(issue, conf):
    message = f"Hi, this is AutoMind. We detected a possible issue: {issue}, confidence {conf}. Would you like to schedule service?"
    if manual_text.strip():
        message = manual_text
    st.write("🗣️ Rachel says:")
    try:
        audio_file = speak_with_rachel(message)
        st.audio(audio_file)
        reply = random.choice(["Yes, please book it.", "Not right now."])
        st.write(f"👤 Customer: {reply}")
        log_action("CustomerAgent", "speak", message)
        return reply
    except Exception as e:
        st.error(str(e))
        return "error"

def scheduling_agent(reply):
    if "yes" in reply.lower():
        slot = random.choice(["10 AM tomorrow", "2 PM Friday"])
        st.success(f"✅ Appointment booked for {slot}")
        log_action("Scheduler", "book", slot)
    else:
        st.info("❌ No appointment booked")

if simulate_btn:
    issue, conf = data_analysis_agent()
    reply = customer_engagement_agent(issue, conf)
    scheduling_agent(reply)

st.subheader("🛡️ UEBA Logs")
st.json(st.session_state.ueba_log)

