import os
from dotenv import load_dotenv
from config.env import AZURE_SPEECH_KEY, AZURE_SPEECH_ENDPOINT, AZURE_CUSTOM_ENDPOINT_ID, AZURE_CUSTOM_VOICE_NAME
from pipecat_agent.custom_azure_tts import CustomAzureTTSSynth

load_dotenv()

# Check if all required environment variables are set
if not all([AZURE_SPEECH_KEY, AZURE_SPEECH_ENDPOINT, AZURE_CUSTOM_ENDPOINT_ID, AZURE_CUSTOM_VOICE_NAME]):
    print("Error: Missing required environment variables:")
    print(f"  AZURE_SPEECH_KEY: {'✓' if AZURE_SPEECH_KEY else '✗'}")
    print(f"  AZURE_SPEECH_ENDPOINT: {'✓' if AZURE_SPEECH_ENDPOINT else '✗'}")
    print(f"  AZURE_CUSTOM_ENDPOINT_ID: {'✓' if AZURE_CUSTOM_ENDPOINT_ID else '✗'}")
    print(f"  AZURE_CUSTOM_VOICE_NAME: {'✓' if AZURE_CUSTOM_VOICE_NAME else '✗'}")
    print("\nPlease set these in your .env file")
    exit(1)

print("Initializing Custom Azure TTS...")
print(f"Endpoint: {AZURE_SPEECH_ENDPOINT}")
print(f"Voice: {AZURE_CUSTOM_VOICE_NAME}")
print(f"Endpoint ID: {AZURE_CUSTOM_ENDPOINT_ID}")

tts = CustomAzureTTSSynth(
    speech_key=AZURE_SPEECH_KEY,
    endpoint_url=AZURE_SPEECH_ENDPOINT,
    endpoint_id=AZURE_CUSTOM_ENDPOINT_ID,
    voice_name=AZURE_CUSTOM_VOICE_NAME,
)

print("Synthesizing speech...")
pcm = tts.synth_pcm("Hi, this is my custom voice.")
print("PCM bytes:", len(pcm))
print("✅ Custom TTS test completed successfully!")

# Also test with a standard voice to verify basic connection
print("\nTesting with standard Azure voice...")
try:
    tts_standard = CustomAzureTTSSynth(
        speech_key=AZURE_SPEECH_KEY,
        endpoint_url=AZURE_SPEECH_ENDPOINT,
        endpoint_id="",  # No custom endpoint for standard voice
        voice_name="en-IN-NeerjaNeural",  # Standard Azure voice
    )
    pcm_standard = tts_standard.synth_pcm("Hello, this is a standard Azure voice.")
    print(f"Standard voice PCM bytes: {len(pcm_standard)}")
    print("✅ Standard voice test also successful!")
except Exception as e:
    print(f"❌ Standard voice test failed: {e}")
    print("This suggests the basic Azure TTS connection is not working.")
