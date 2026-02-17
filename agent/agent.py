import logging
import os

from dotenv import load_dotenv
from livekit import rtc

# Increase assignment timeout so LiveKit server has time to respond (default 7.5s can be tight)
import livekit.agents.worker as _worker
_worker.ASSIGNMENT_TIMEOUT = 20.0
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    RunContext,
    cli,
    function_tool,
    room_io,
)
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

# Default instruction suffix so the LLM uses the RAG tool when relevant
RAG_TOOL_INSTRUCTION = (
    " When the user asks about documents, uploaded files, or specific facts that might be "
    "in the knowledge base, use the query_knowledge_base tool to search before answering. "
    "Answer in a short, voice-friendly way."
)


class RAGAssistant(Agent):
    """Voice agent with RAG via function tool.
    Follows the query_engine pattern from:
    https://github.com/livekit/agents/tree/main/examples/voice_agents/llamaindex-rag
    """

    def __init__(self, instructions: str) -> None:
        full_instructions = (instructions.strip() + RAG_TOOL_INSTRUCTION).strip()
        super().__init__(instructions=full_instructions)

    @function_tool()
    async def query_knowledge_base(self, context: RunContext, query: str) -> str:
        """Search the knowledge base for information about a topic. Use this when the user asks about documents, uploaded files, or anything that might be in the knowledge base.
        Args:
            query: The search query or question to look up in the knowledge base.
        """
        logger.info("RAG tool called: query=%s", query[:80])
        result = await retrieve_context(query.strip(), top_k=5)
        if not result:
            return "No relevant information found in the knowledge base."
        return result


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
