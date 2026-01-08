import asyncio
import logging
import io
import re
import html
from typing import Optional
import requests
from pydub import AudioSegment

logger = logging.getLogger(__name__)

class CustomAzureTTSSynth:
    def __init__(self, speech_key: str, endpoint_url: str, endpoint_id: str, voice_name: str):
        self.speech_key = speech_key
        self.endpoint_url = endpoint_url.rstrip('/')
        self.endpoint_id = endpoint_id
        self.voice_name = voice_name
        self.headers = {
            'Ocp-Apim-Subscription-Key': speech_key,
            'Content-Type': 'application/ssml+xml',
            'X-Microsoft-OutputFormat': 'raw-16khz-16bit-mono-pcm',
        }

    def _add_natural_pauses(self, text: str) -> str:
        """Add natural pauses using SSML break tags only after full sentences."""
        # Only add breaks after sentence endings (periods, exclamation, question marks)
        # Longer pause (800ms) for much slower, more natural pacing
        text = re.sub(r'([.!?])\s+', r'\1 <break time="200ms"/> ', text)
        return text

    def synth_pcm(self, text: str) -> bytes:
        """Synthesize text to PCM audio bytes using Azure Custom Voice."""
        try:
            logger.info("Synthesizing text with custom voice: %s", text[:50] + "..." if len(text) > 50 else text)

            # XML escape text BEFORE processing to prevent XML injection issues
            safe_text = html.escape(text)
            
            # Add natural pauses for better pacing (only after sentence endings)
            text_with_pauses = self._add_natural_pauses(safe_text)

            # Create SSML with prosody controls for more natural, conversational sound
            # - Rate: 30% for much slower, clearer speech
            # - Pitch: default with slight variation for expressiveness
            # - Volume: medium for natural conversation
            ssml = f"""<speak version='1.0' xml:lang='en-US'>
    <voice xml:lang='en-US' name='{self.voice_name}'>
        <prosody rate="5%" pitch="medium" volume="medium">
            {text_with_pauses}
        </prosody>
    </voice>
</speak>"""

            # Use the endpoint URL as provided - custom voice endpoints may already include full path
            headers = self.headers.copy()
            headers['User-Agent'] = 'CustomVoiceApp'

            # Check if endpoint URL already has the full path
            if '/cognitiveservices/v1' in self.endpoint_url:
                url = self.endpoint_url
                logger.info("Using full custom endpoint URL: %s", url)
            else:
                # Construct standard endpoint
                base_url = self.endpoint_url.rstrip('/')
                url = f"{base_url}/cognitiveservices/v1"
                logger.info("Using constructed endpoint: %s", url)

            logger.info("Making request to: %s", url)
            logger.info("Using voice: %s", self.voice_name)
            logger.debug("SSML SENT:\n%s", ssml)
            logger.debug("Headers: %s", {k: v for k, v in headers.items() if k != 'Ocp-Apim-Subscription-Key'})

            response = requests.post(url, headers=headers, data=ssml.encode('utf-8'), timeout=30)

            logger.info("Response status: %d", response.status_code)

            if response.status_code != 200:
                error_msg = response.text[:500] if response.text else "No error details"
                logger.error("Azure TTS API error: %d - %s", response.status_code, error_msg)
                raise Exception(f"Azure TTS API error: {response.status_code} - {error_msg}")

            # Get audio data
            audio_data = response.content
            if not audio_data:
                raise Exception("Empty audio response from Azure TTS")

            logger.info("Successfully synthesized audio, size: %d bytes", len(audio_data))
            return audio_data

        except requests.exceptions.RequestException as e:
            logger.error("Network error during TTS synthesis: %s", e)
            raise Exception(f"Network error: {e}")
        except Exception as e:
            logger.error("Failed to synthesize audio: %s", e)
            raise
