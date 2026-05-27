# 🎙️ MeetingMind AI — Meeting Minutes Generation System

> AI-powered system that converts meeting recordings into structured, actionable documentation using Whisper transcription, LLM extraction, and RAG (Retrieval-Augmented Generation).

---

## ✨ Features

- **Multi-provider transcription** — OpenAI Whisper API, AssemblyAI (with speaker diarization), or local Whisper
- **Speaker diarization** — "Who said what" identification (via AssemblyAI)
- **Structured LLM extraction** — Action items (with owner + deadline + priority), decisions, risks, open questions — all grounded in source quotes
- **RAG pipeline** — Past meeting context retrieved from ChromaDB to enrich new minutes
- **Hallucination prevention** — `instructor` library enforces Pydantic output schema + confidence scoring
- **Export** — DOCX, Markdown, JSON formats
- **Premium Streamlit UI** — Dark mode, real-time pipeline progress, speaker-colored transcript viewer, knowledge base browser

---

## 🚀 Quick Start (Windows)

### 1. Set up Python environment
```bash
# Requires Python 3.10+
python -m venv venv
venv\Scripts\activate
```

### 2. Configure API keys
```bash
copy .env.example .env
# Edit .env and add your OPENAI_API_KEY (minimum requirement)
notepad .env
```

### 3. Run the app
```bash
run.bat
```
Or manually:
```bash
pip install -r requirements.txt
streamlit run app.py
```

Open **http://localhost:8501** in your browser.

---

## ⚙️ Configuration

All configuration is via environment variables in `.env`. Key settings:

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | — | **Required**. Used for Whisper API + LLM + embeddings |
| `TRANSCRIPTION_PROVIDER` | `openai_whisper` | `openai_whisper` \| `assemblyai` \| `local_whisper` |
| `ASSEMBLYAI_API_KEY` | — | Required if using AssemblyAI (recommended for diarization) |
| `LLM_MODEL` | `gpt-4o-mini` | Any OpenAI chat model |
| `RAG_ENABLED` | `true` | Enable/disable RAG context retrieval |
| `RAG_SIMILARITY_THRESHOLD` | `0.65` | Below this score, past context is not used |

---

## 🏗️ Architecture

```
Upload Audio
     │
     ▼
┌─────────────────────────────────────┐
│      Transcription Pipeline         │
│  OpenAI Whisper / AssemblyAI /      │
│  Local Whisper                      │
└─────────────────┬───────────────────┘
                  │ TranscriptionResult
                  ▼
┌─────────────────────────────────────┐
│        RAG Retrieval                │
│  ChromaDB → semantic search →       │
│  similarity threshold filter        │
└─────────────────┬───────────────────┘
                  │ RetrievedContext
                  ▼
┌─────────────────────────────────────┐
│      LLM Extraction (instructor)    │
│  GPT-4o-mini + Pydantic schema      │
│  → MeetingMinutes structured output │
└─────────────────┬───────────────────┘
                  │
          ┌───────┴────────┐
          ▼                ▼
   Index in ChromaDB    Return to UI
   (for future RAG)     DOCX/MD/JSON
```

---

## 📁 Project Structure

```
Jio/
├── app.py                   # Streamlit frontend (main entry point)
├── config.py                # Centralised settings (pydantic-settings)
├── requirements.txt
├── .env.example             # Environment template
├── run.bat                  # Windows one-click startup
│
├── pipeline/
│   ├── models.py            # All Pydantic data models
│   ├── transcription.py     # Multi-provider transcription
│   ├── extraction.py        # LLM structured extraction
│   └── rag.py               # RAG coordinator
│
├── vector_store/
│   └── chroma_store.py      # ChromaDB wrapper (chunking + retrieval)
│
├── api/
│   └── main.py              # FastAPI REST API (optional)
│
├── utils/
│   ├── audio_utils.py       # File validation, temp management
│   └── export_utils.py      # DOCX + Markdown export
│
└── data/
    └── chroma_db/           # Persistent vector store (auto-created)
```

---

## 🔌 Running the FastAPI Backend (Optional)

If you want REST API access alongside the Streamlit UI:

```bash
# Terminal 1 — Streamlit
streamlit run app.py

# Terminal 2 — FastAPI
python -m uvicorn api.main:app --reload --port 8000
```

API docs available at: **http://localhost:8000/docs**

---

## 🧠 RAG Pipeline Details

1. **Indexing**: After each meeting, transcript chunks (speaker-turn windows) and extracted minutes (summary, action items, decisions) are embedded and stored in ChromaDB
2. **Retrieval**: For each new meeting, a composite query is built from the first N speaker turns
3. **Filtering**: Only chunks with cosine similarity ≥ `RAG_SIMILARITY_THRESHOLD` are passed to the LLM
4. **Context injection**: Retrieved context is injected into the LLM prompt with clear attribution (meeting date, title)

---

## 📊 Supported Audio Formats

MP3, MP4, WAV, M4A, OGG, FLAC, WEBM, WMA (max 500MB)

---

## 🗺️ Roadmap

**v1.0 (MVP — current)**
- [x] Audio upload + transcription
- [x] Structured extraction with Pydantic
- [x] ChromaDB RAG pipeline
- [x] Streamlit UI + DOCX/MD export
- [x] FastAPI backend

**v1.1 (planned)**
- [ ] Email delivery of minutes
- [ ] Zoom/Teams recording integration
- [ ] Multi-user authentication
- [ ] Jira/Notion action item sync

**v2.0 (future)**
- [ ] Real-time transcription + live summaries
- [ ] Multi-language support
- [ ] Custom fine-tuned extraction models
- [ ] Analytics dashboard

---

## 📄 License

MIT
