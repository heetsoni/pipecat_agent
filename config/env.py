import os
from dotenv import load_dotenv

load_dotenv()

def must_get(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise RuntimeError(f"Missing env var: {key}")
    return val

OPENAI_API_KEY = must_get("OPENAI_API_KEY")

GOOGLE_SERVICE_ACCOUNT_JSON = must_get("GOOGLE_SERVICE_ACCOUNT_JSON")
GOOGLE_SHEET_NAME = must_get("GOOGLE_SHEET_NAME")

AZURE_SPEECH_KEY = must_get("AZURE_SPEECH_KEY")
AZURE_SPEECH_REGION = must_get("AZURE_SPEECH_REGION")
AZURE_SPEECH_ENDPOINT = must_get("AZURE_SPEECH_ENDPOINT")
AZURE_CUSTOM_ENDPOINT_ID = must_get("AZURE_CUSTOM_ENDPOINT_ID")
AZURE_CUSTOM_VOICE_NAME = must_get("AZURE_CUSTOM_VOICE_NAME")