import re
import logging
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.frames.frames import TextFrame, TTSAudioRawFrame, TTSStoppedFrame, EndFrame, LLMMessagesFrame

logger = logging.getLogger(__name__)

class CustomTTSToAudioProcessor(FrameProcessor):
    """
    Converts assistant TextFrame -> AudioRawFrame using a custom synth (Azure Speech SDK).
    Buffers text to avoid synthesizing punctuation-only or very short fragments.
    """
    def __init__(self, synth, sample_rate=16000, channels=1):
        super().__init__()
        self.synth = synth
        self.sample_rate = sample_rate
        self.channels = channels
        self.text_buffer = ""
        self.is_synthesizing = False  # Track if we're currently synthesizing/playing audio
        logger.info("TTS Processor initialized: sample_rate=%d, channels=%d", sample_rate, channels)

    def _is_punctuation_only(self, text: str) -> bool:
        """Check if text contains only punctuation/whitespace."""
        stripped = text.strip()
        if not stripped:
            return True
        # Check if it's only punctuation marks
        return bool(re.match(r'^[^\w\s]+$', stripped))

    def _should_synthesize_now(self, text: str, is_complete: bool = False) -> bool:
        """Determine if we should synthesize the current buffer."""
        # If explicitly marked as complete, always synthesize
        if is_complete:
            return True
        
        # Don't synthesize mid-stream - only wait for completion signals
        # This prevents mixing old and new text when LLM starts new responses
        return False

    async def _synthesize_buffer(self, direction):
        """Synthesize the current text buffer and play complete audio."""
        logger.info("TTS Processor: _synthesize_buffer called, buffer_length=%d, is_synthesizing=%s", 
                   len(self.text_buffer), self.is_synthesizing)
        
        if not self.text_buffer.strip():
            logger.warning("TTS Processor: Buffer is empty, skipping synthesis")
            return

        # Don't interrupt if we're already synthesizing
        if self.is_synthesizing:
            logger.warning("TTS Processor: Already synthesizing, skipping duplicate call")
            return

        # CRITICAL: Extract and clear buffer atomically to prevent race conditions
        text_to_synthesize = self.text_buffer.strip()
        logger.info("TTS Processor: Synthesizing text (length=%d): '%s'", 
                   len(text_to_synthesize), text_to_synthesize[:100] + "..." if len(text_to_synthesize) > 100 else text_to_synthesize)
        # Clear buffer IMMEDIATELY before any async operations
        self.text_buffer = ""

        # Skip if it's just punctuation (like the console app logic)
        if self._is_punctuation_only(text_to_synthesize):
            logger.warning("TTS Processor: Text is punctuation-only, skipping: '%s'", text_to_synthesize)
            return

        try:
            self.is_synthesizing = True
            logger.info("TTS Processor: Calling synth.synth_pcm()")
            
            # Synthesize the complete text - this will generate full audio
            pcm_bytes = self.synth.synth_pcm(text_to_synthesize)

            logger.info("TTS Processor: Received PCM audio, size=%d bytes", len(pcm_bytes) if pcm_bytes else 0)

            if not pcm_bytes or len(pcm_bytes) == 0:
                logger.error("TTS Processor: Empty audio response for text: '%s'", text_to_synthesize)
                self.is_synthesizing = False
                return

            # Send complete audio to output using TTSAudioRawFrame
            # This will play the full audio without time-based interruptions
            audio = TTSAudioRawFrame(
                audio=pcm_bytes,
                sample_rate=self.sample_rate,
                num_channels=self.channels,
            )
            logger.info("TTS Processor: Pushing TTSAudioRawFrame (size=%d bytes)", len(pcm_bytes))
            await self.push_frame(audio, direction)
            logger.info("TTS Processor: Successfully pushed audio frame")
            
            self.is_synthesizing = False
        except Exception as e:
            logger.error("TTS Processor: Error synthesizing audio for text '%s': %s", text_to_synthesize, e, exc_info=True)
            self.is_synthesizing = False
            # Don't re-raise the exception to avoid crashing the pipeline
            return

    async def process_frame(self, frame, direction):
        frame_type = type(frame).__name__
        logger.debug("TTS Processor: Received frame type=%s, direction=%s, buffer_length=%d", 
                    frame_type, direction, len(self.text_buffer))
        
        # Always call super().process_frame() first to handle start frames
        await super().process_frame(frame, direction)

        # Flush buffer on end/stop frames - these indicate complete responses
        if isinstance(frame, (TTSStoppedFrame, EndFrame)):
            logger.info("TTS Processor: Received %s frame, buffer_length=%d", frame_type, len(self.text_buffer))
            if self.text_buffer.strip():
                logger.info("TTS Processor: Flushing buffer on %s", frame_type)
                await self._synthesize_buffer(direction)
            await self.push_frame(frame, direction)
            return

        # Check for LLM message completion - LLMMessagesFrame indicates a new message is starting
        # Clear any old buffer and synthesize any remaining text from previous message
        if isinstance(frame, LLMMessagesFrame):
            logger.info("TTS Processor: Received LLMMessagesFrame, buffer_length=%d", len(self.text_buffer))
            # If we have buffered text from previous message, synthesize it first
            if self.text_buffer.strip():
                logger.info("TTS Processor: Flushing buffer on LLMMessagesFrame (new message starting)")
                await self._synthesize_buffer(direction)
            # Clear buffer for new message (in case synthesis didn't clear it)
            self.text_buffer = ""
            logger.info("TTS Processor: Buffer cleared for new LLM message")
            await self.push_frame(frame, direction)
            return

        # Pass through non-text frames
        if not isinstance(frame, TextFrame):
            await self.push_frame(frame, direction)
            return

        text = (frame.text or "").strip()
        logger.info("TTS Processor: Received TextFrame: '%s' (length=%d)", 
                   text[:50] + "..." if len(text) > 50 else text, len(text))
        
        if not text:
            return

        # Skip punctuation-only frames completely (they cause empty responses from Azure TTS)
        if self._is_punctuation_only(text):
            # Just append punctuation to buffer for next synthesis, but don't synthesize yet
            self.text_buffer += text
            logger.debug("TTS Processor: Punctuation appended to buffer: '%s'", text)
            return

        # Don't add text to buffer if we're currently synthesizing - wait for it to finish
        if self.is_synthesizing:
            logger.warning("TTS Processor: Currently synthesizing, buffering text for later: '%s'", text)
            # Store in a temporary buffer that will be processed after synthesis
            if not hasattr(self, '_pending_buffer'):
                self._pending_buffer = ""
            if self._pending_buffer and not self._pending_buffer[-1].isspace() and not text[0].isspace():
                self._pending_buffer += " " + text
            else:
                self._pending_buffer += text
            return

        # Add text to buffer (with space if buffer already has content)
        old_buffer_length = len(self.text_buffer)
        if self.text_buffer and not self.text_buffer[-1].isspace() and not text[0].isspace():
            self.text_buffer += " " + text
        else:
            self.text_buffer += text
        
        logger.info("TTS Processor: Added text to buffer: old_length=%d, new_length=%d, buffer='%s'", 
                   old_buffer_length, len(self.text_buffer), 
                   self.text_buffer[:150] + "..." if len(self.text_buffer) > 150 else self.text_buffer)

        # Fallback: Synthesize if buffer is extremely long (300+ chars) to prevent excessive delay
        # This is a safety mechanism in case completion signals don't arrive
        if len(self.text_buffer) >= 300:
            # Only synthesize if we have a complete sentence ending
            if re.search(r'[.!?]\s*$', self.text_buffer):
                word_count = len([w for w in self.text_buffer.split() if w.strip()])
                if word_count >= 10:  # Ensure it's a substantial sentence
                    logger.info("TTS Processor: Buffer is very long (%d chars) with complete sentence, synthesizing as fallback", len(self.text_buffer))
                    await self._synthesize_buffer(direction)
                    # After synthesis, check if there's pending text to add to buffer
                    if hasattr(self, '_pending_buffer') and self._pending_buffer:
                        logger.info("TTS Processor: Adding pending text to buffer after synthesis: '%s'", self._pending_buffer[:50])
                        self.text_buffer = self._pending_buffer
                        self._pending_buffer = ""
