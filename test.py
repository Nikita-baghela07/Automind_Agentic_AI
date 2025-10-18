from dotenv import load_dotenv
import os
load_dotenv()
print("Key:", os.getenv("ELEVENLABS_API_KEY"))
