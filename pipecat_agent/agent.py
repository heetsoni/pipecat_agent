import asyncio
import logging

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask

from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from pipecat.services.openai.stt import OpenAISTTService
from pipecat.services.openai.llm import OpenAILLMService

from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.services.llm_service import FunctionCallParams

from config.env import (
    OPENAI_API_KEY,
    AZURE_SPEECH_KEY,
    AZURE_SPEECH_ENDPOINT,
    AZURE_CUSTOM_ENDPOINT_ID,
    AZURE_CUSTOM_VOICE_NAME,
)

from pipecat_agent.prompts import system_prompt
from orchestrator.sheets import update_row
from pipecat_agent.custom_azure_tts import CustomAzureTTSSynth
from pipecat_agent.tts_processor import CustomTTSToAudioProcessor

logger = logging.getLogger(__name__)


def build_transport(webrtc_connection):
    logger.info("agent: building SmallWebRTCTransport")
    transport = SmallWebRTCTransport(
        params=TransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            vad_analyzer=SileroVADAnalyzer(),
        ),
        webrtc_connection=webrtc_connection,
    )
    logger.info("agent: SmallWebRTCTransport created successfully")
    return transport


async def run_call(contact: dict, webrtc_connection):
    """
    Runs one web call session and updates Google Sheets when done.
    """
    logger.info(
        "agent: run_call start row=%s name=%s phone=%s event=%s",
        contact.get("row_index"),
        contact.get("name"),
        contact.get("phone"),
        contact.get("event_title"),
    )

    logger.info("agent: building transport")
    transport = build_transport(webrtc_connection)

    logger.info("agent: initializing STT service")
    stt = OpenAISTTService(model="gpt-4o-transcribe")
    logger.info("agent: STT service ready (gpt-4o-transcribe)")

    logger.info("agent: initializing LLM service")
    llm = OpenAILLMService(
        model="gpt-4o",
        api_key=OPENAI_API_KEY,
    )
    logger.info("agent: LLM service ready (gpt-4o)")

    # Your custom Azure voice synth (Speech SDK)
    logger.info("agent: initializing custom Azure TTS")
    custom_synth = CustomAzureTTSSynth(
        speech_key=AZURE_SPEECH_KEY,
        endpoint_url=AZURE_SPEECH_ENDPOINT,
        endpoint_id=AZURE_CUSTOM_ENDPOINT_ID,
        voice_name=AZURE_CUSTOM_VOICE_NAME,
    )
    custom_tts = CustomTTSToAudioProcessor(custom_synth, sample_rate=16000, channels=1)
    logger.info("agent: Custom TTS processor ready (voice=%s)", AZURE_CUSTOM_VOICE_NAME)

    # LLM context - let the LLM follow its own prompt flow
    logger.info("agent: preparing LLM context")
    context = OpenAILLMContext(
        messages=[
            {"role": "system", "content": system_prompt()},
            {"role": "user", "content": "Start the call now. Begin with your greeting and introduction."},
        ]
    )
    context_agg = llm.create_context_aggregator(context)
    logger.info("agent: context prepared - LLM will follow its own conversation flow")

    # We stop the pipeline after tool call
    task_ref = {"task": None}
    logger.info("agent: task reference initialized")

    async def record_answers_handler(params: FunctionCallParams):
        args = dict(params.arguments or {})
        print("✅ TOOL CALLED:", args)

        q1 = str(args.get("q1_interested", "")).strip().upper()
        q2 = str(args.get("q2_attending", "")).strip().upper()
        notes = str(args.get("notes", "")).strip()

        logger.info("agent: record_answers args: q1=%s q2=%s notes=%s", q1, q2, notes[:50])

        # Normalize
        q1 = "YES" if q1 == "YES" else "NO"
        q2 = "YES" if q2 == "YES" else "NO"

        logger.info("agent: updating Google Sheet with results")
        # Update sheet
        update_row(
            contact["ws"],
            contact["row_index"],
            {
                "status": "DONE",
                "q1_interested": q1,
                "q2_attending": q2,
                "notes": notes,
            },
        )
        logger.info("agent: Google Sheet updated successfully")

        # Stop pipeline -> ends session
        if task_ref["task"]:
            logger.info("agent: stopping pipeline task")
            await task_ref["task"].stop()
            logger.info("agent: pipeline task stopped")

        return {"ok": True}

    logger.info("agent: registering record_answers function")
    llm.register_function("record_answers", record_answers_handler)
    logger.info("agent: function registered successfully")

    logger.info("agent: assembling pipeline")
    logger.info("agent: Pipeline order: transport.input() -> stt -> context_agg.user() -> llm -> custom_tts -> transport.output()")
    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            context_agg.user(),
            llm,
            # convert assistant text -> custom Azure voice audio
            custom_tts,
            transport.output(),
        ]
    )
    logger.info("agent: pipeline assembled successfully")
    
    # Add frame observers to track LLM output
    def log_llm_frame(frame):
        frame_type = type(frame).__name__
        if hasattr(frame, 'text'):
            logger.info("LLM OUTPUT: %s - text='%s'", frame_type, frame.text[:100] if frame.text else "None")
        else:
            logger.info("LLM OUTPUT: %s (no text attribute)", frame_type)
    
    # Try to add observer to LLM service if it supports it
    try:
        if hasattr(llm, 'add_frame_processor'):
            logger.info("agent: Adding frame observer to LLM service")
            # Note: This might not work depending on Pipecat version, but worth trying
    except Exception as e:
        logger.debug("agent: Could not add LLM frame observer: %s", e)

    logger.info("agent: creating pipeline task")
    task = PipelineTask(pipeline)
    task_ref["task"] = task
    logger.info("agent: pipeline task created")

    logger.info("agent: creating pipeline runner")
    runner = PipelineRunner()
    logger.info("agent: starting pipeline execution")
    logger.info("agent: System prompt length: %d chars", len(system_prompt()))
    logger.info("agent: User message: 'Start the call now. Begin with your greeting and introduction.'")
    logger.info("agent: Waiting for LLM to generate response...")

    try:
        await runner.run(task)
        logger.info("agent: pipeline execution completed successfully")
    except Exception as e:
        logger.error("agent: pipeline execution failed: %s", e, exc_info=True)
        raise
    finally:
        logger.info("agent: run_call finished")
        logger.info("agent: Final TTS buffer state: buffer_length=%d", len(custom_tts.text_buffer) if hasattr(custom_tts, 'text_buffer') else "N/A")
