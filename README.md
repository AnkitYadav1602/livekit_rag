# Real-Time Voice AI with RAG (LiveKit)

End-to-end real-time voice agent: talk over WebRTC (LiveKit), agent answers using a configurable system prompt and RAG over uploaded documents.

## Architecture

- **Backend** (FastAPI): Document upload → chunking + **Sentence Transformers** embeddings → ChromaDB; prompt get/set; LiveKit token endpoint; RAG retrieve for the agent.
- **Agent** (Python, LiveKit Agents): **Deepgram** STT → **Azure OpenAI** LLM → **ElevenLabs** TTS. Fetches system prompt from the backend. RAG is exposed as a **function tool** (`query_knowledge_base`): the LLM calls it when the user asks about documents or the knowledge base (same pattern as [LiveKit’s LlamaIndex RAG example](https://github.com/livekit/agents/tree/main/examples/voice_agents/llamaindex-rag)).
- **Frontend** (React + Vite): Connect to LiveKit room (mic controls), edit system prompt, upload/delete documents for the knowledge base.

## Prerequisites

- Python 3.10+
- Node.js 18+
- [LiveKit Cloud](https://cloud.livekit.io/) account (or self-hosted LiveKit server)
- **Deepgram** API key (STT)
- **Azure OpenAI** resource with a chat model deployment (LLM)
- **ElevenLabs** API key (TTS)
- No API key needed for RAG embeddings (Sentence Transformers runs locally).

## Environment variables

### Backend (`backend/`)

Create `backend/.env` or set:

| Variable | Description |
|----------|-------------|
| `LIVEKIT_URL` | LiveKit server URL (e.g. `wss://your-project.livekit.cloud`) |
| `LIVEKIT_API_KEY` | LiveKit API key |
| `LIVEKIT_API_SECRET` | LiveKit API secret |
| `SENTENCE_TRANSFORMER_MODEL` | (Optional) Model for embeddings; default `all-MiniLM-L6-v2` |
| `DATA_DIR` | (Optional) Directory for ChromaDB and uploads; default `./data` |

### Agent (`agent/`)

Create `agent/.env.local`. Required:

| Variable | Description |
|----------|-------------|
| `LIVEKIT_URL` | Same as backend |
| `LIVEKIT_API_KEY` | Same as backend |
| `LIVEKIT_API_SECRET` | Same as backend |
| `BACKEND_URL` | Backend base URL (e.g. `http://127.0.0.1:8000`) |
| `DEEPGRAM_API_KEY` | Deepgram API key (STT) |
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI endpoint (e.g. `https://your-resource.openai.azure.com`) |
| `AZURE_OPENAI_API_KEY` | Azure OpenAI API key |
| `AZURE_OPENAI_DEPLOYMENT` | Deployment name (e.g. `gpt-4o-mini`) |
| `OPENAI_API_VERSION` | Azure API version (e.g. `2024-08-01-preview`) |
| `ELEVEN_API_KEY` | ElevenLabs API key (TTS) |
| `ELEVEN_VOICE_ID` | (Optional) ElevenLabs voice ID; default Rachel |
| `ELEVEN_MODEL` | (Optional) ElevenLabs model; default `eleven_multilingual_v2` |

### Frontend (`frontend/`)

Create `frontend/.env` (optional):

| Variable | Description |
|----------|-------------|
| `VITE_API_URL` | Backend URL for API calls (e.g. `http://localhost:8000`). Default: same origin; use when backend is on another host. |

For local dev, the Vite proxy forwards `/api` to `http://127.0.0.1:8000`, so you can leave `VITE_API_URL` unset.

## Setup and run

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Agent

```bash
cd agent
python -m venv .venv
.venv\Scripts\activate
pip install -e .
python agent.py download-files   # first time: download VAD etc.
python agent.py dev              # run agent worker
```

Keep this running so the agent joins rooms when users connect.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

### 4. LiveKit (local alternative)

To run LiveKit locally instead of LiveKit Cloud:

- Install and run [LiveKit server](https://docs.livekit.io/home/self-hosting/) (e.g. with Docker).
- Set `LIVEKIT_URL` to your local URL (e.g. `ws://localhost:7880`).
- The agent already uses **plugins** (Deepgram, Azure OpenAI, ElevenLabs), so it works with self-hosted LiveKit.

## Usage

1. **Prompt**: In the UI, edit the system prompt and click **Save prompt**. The agent uses this on the next call.
2. **Documents**: Upload PDF or TXT files. They are chunked, embedded, and stored in ChromaDB. The agent retrieves relevant chunks during the call and uses them in the LLM context.
3. **Call**: Click **Start call**. You get a LiveKit token and join a room. The agent joins the same room. Speak; the agent answers via voice. Use **Mute** / **Unmute** and **End call** as needed.

## Demo checklist (for submission)

- [ ] Tweak the agent prompt in the UI and save.
- [ ] Upload at least one document (e.g. a PDF with facts).
- [ ] Start a call.
- [ ] Ask a question that is clearly answered from the uploaded document; agent answers via voice.

## Project layout

```
livekit rag/
├── backend/           # FastAPI: RAG, prompt, token API
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   └── rag/
│   └── requirements.txt
├── agent/              # LiveKit voice agent (STT → LLM+RAG → TTS)
│   └── src/
│       ├── agent.py
│       └── rag_client.py
├── frontend/           # React app: room connect, prompt, docs
│   └── src/
└── README.md
```

## Limitations / tradeoffs

- **Prompt and KB are global**: One system prompt and one knowledge base for all users/rooms. Per-room or per-user prompt/KB would require storing state keyed by room or identity and passing it (e.g. via job metadata) to the agent.
- **Agent uses plugins**: Deepgram (STT), Azure OpenAI (LLM), ElevenLabs (TTS). Works with LiveKit Cloud or self-hosted LiveKit.
- **No transcript / RAG sources in UI**: Optional “live transcript” and “RAG sources used” panels are not implemented; can be added via LiveKit transcript events and by exposing retrieved chunks (e.g. from agent to frontend via RPC or a small API).
