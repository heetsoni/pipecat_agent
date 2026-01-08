import os
from dotenv import load_dotenv
from config.env import AZURE_SPEECH_KEY, AZURE_SPEECH_ENDPOINT, AZURE_CUSTOM_VOICE_NAME
from pipecat_agent.custom_azure_tts import CustomAzureTTSSynth

# Load environment variables from .env file
load_dotenv()

# Initialize custom Azure TTS synthesizer (using the working HTTP approach)
custom_synth = CustomAzureTTSSynth(
    speech_key=AZURE_SPEECH_KEY,
    endpoint_url=AZURE_SPEECH_ENDPOINT,
    endpoint_id="",  # Not needed for basic synthesis
    voice_name=AZURE_CUSTOM_VOICE_NAME,
)

def synthesize_text(text: str):
    """Synthesize text to speech using custom Azure TTS with HTTP API."""
    print(f"Synthesizing: '{text}'")

    try:
        # Get PCM audio data
        pcm_data = custom_synth.synth_pcm(text)

        if pcm_data and len(pcm_data) > 0:
            print(f"✅ Speech synthesized successfully for: '{text}' ({len(pcm_data)} bytes)")
            # Note: In a real console app, you'd play this audio
            # For now, we just confirm synthesis worked
            return True
        else:
            print(f"❌ Empty audio response for: '{text}'")
            return False

    except Exception as e:
        print(f"❌ Speech synthesis failed: {e}")
        return False

def test_voice_agent_script():
    """Test the voice agent conversation flow."""
    print("🎤 Testing Voice Agent Custom Voice Synthesis")
    print("=" * 50)

    # Introduction script (similar to what your voice agent says)
    intro_lines = [
        "Hi there, I'm calling to share a quick update about our event.",
        "It's happening soon in your city.",
        "It's a short session with key highlights and networking.",
        "Are you interested in this event?"
    ]

    for line in intro_lines:
        if not synthesize_text(line):
            print("❌ Failed to synthesize line, stopping...")
            break

    print("\n🎉 Voice agent synthesis test completed!")

if __name__ == "__main__":
    # Check environment variables (loaded via config.env)
    try:
        # These will raise exceptions if missing
        _ = AZURE_SPEECH_KEY
        _ = AZURE_SPEECH_ENDPOINT
        _ = AZURE_CUSTOM_VOICE_NAME
        print("✅ All environment variables found")
    except RuntimeError as e:
        print(f"❌ {e}")
        print("Please set the required environment variables in your .env file")
        exit(1)

    # Test with interactive input or automated script
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--test-agent":
        test_voice_agent_script()
    else:
        # Interactive mode
        try:
            print("Enter some text that you want to speak >")
            text = input()
        except EOFError:
            # Non-interactive environment, use default text
            print("Non-interactive environment detected, using default text...")
            text = "Hello, this is a test of the custom Azure voice synthesis."

        synthesize_text(text)
