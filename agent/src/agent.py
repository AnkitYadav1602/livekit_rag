import logging
import os

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    cli,
    room_io,
)
from livekit.agents.llm import ChatContext, ChatMessage
from livekit.plugins import deepgram, elevenlabs, noise_cancellation, openai, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from rag_client import fetch_system_prompt, retrieve_context

logger = logging.getLogger("agent")

load_dotenv(".env.local")
load_dotenv()

# Azure OpenAI (from env)
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")
OPENAI_API_VERSION = os.getenv("OPENAI_API_VERSION", "2024-08-01-preview")

# ElevenLabs
ELEVEN_VOICE_ID = os.getenv("ELEVEN_VOICE_ID", "EXAVITQu4vr4xnSDxMaL")
ELEVEN_MODEL = os.getenv("ELEVEN_MODEL", "eleven_multilingual_v2")


class RAGAssistant(Agent):
    """Voice agent that uses backend for system prompt and RAG context."""

    def __init__(self, instructions: str) -> None:
        super().__init__(instructions=instructions)

    async def on_user_turn_completed(
        self,
        turn_ctx: ChatContext,
        new_message: ChatMessage,
    ) -> None:
        """Before LLM responds, retrieve RAG context and inject into conversation."""
        text = getattr(new_message, "text_content", None)
        if callable(text):
            text = text()
        if not text or not str(text).strip():
            return
        rag_context = await retrieve_context(str(text).strip(), top_k=5)
        if rag_context:
            turn_ctx.add_message(
                role="assistant",
                content=f"Relevant information from the knowledge base:\n{rag_context}\n\nUse this context to answer the user if it is relevant. Otherwise answer from general knowledge.",
            )


server = AgentServer()


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


def _make_llm():
    if AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY:
        return openai.LLM.with_azure(
            azure_deployment=AZURE_OPENAI_DEPLOYMENT,
            azure_endpoint=AZURE_OPENAI_ENDPOINT.rstrip("/"),
            api_key=AZURE_OPENAI_API_KEY,
            api_version=OPENAI_API_VERSION,
        )
    raise RuntimeError("Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY for the agent LLM.")


@server.rtc_session()
async def voice_agent(ctx: JobContext):
    ctx.log_context_fields = {"room": ctx.room.name}

    instructions = await fetch_system_prompt()

    session = AgentSession(
        stt=deepgram.STT(model="nova-3", language="en"),
        llm=_make_llm(),
        tts=elevenlabs.TTS(
            voice_id=ELEVEN_VOICE_ID,
            model=ELEVEN_MODEL,
        ),
        turn_detection=MultilingualModel(),
        vad=ctx.proc.userdata["vad"],
        preemptive_generation=True,
    )

    await session.start(
        agent=RAGAssistant(instructions=instructions),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: (
                    noise_cancellation.BVCTelephony()
                    if params.participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                    else noise_cancellation.BVC()
                ),
            ),
        ),
    )

    await ctx.connect()


if __name__ == "__main__":
    cli.run_app(server)
