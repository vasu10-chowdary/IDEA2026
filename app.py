"""
app.py — Streamlit frontend for the Meeting Minutes Generation System.

Premium dark-mode UI with:
  - Animated upload zone
  - Real-time pipeline progress steps
  - Structured minutes display with color-coded priority badges
  - Transcript viewer with speaker highlighting
  - RAG context inspector
  - DOCX / Markdown download
  - Knowledge base browser
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

import streamlit as st

# ── Page Config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="MeetingMind AI",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com",
        "About": "AI-powered Meeting Minutes Generation System",
    },
)

# ── Custom CSS (Premium Dark Theme) ───────────────────────────────────────────
st.markdown(
    """
<style>
/* ── Google Fonts ─────────────────────────────────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

/* ── Root Variables ───────────────────────────────────────────────────────── */
:root {
    --bg-primary:    #0a0a0f;
    --bg-secondary:  #111118;
    --bg-card:       #16161f;
    --bg-card-hover: #1c1c28;
    --border:        rgba(255,255,255,0.07);
    --border-focus:  rgba(139,92,246,0.5);
    --accent:        #8b5cf6;
    --accent-2:      #6366f1;
    --accent-glow:   rgba(139,92,246,0.2);
    --text-primary:  #f0f0f8;
    --text-secondary:#9090b0;
    --text-muted:    #5a5a7a;
    --success:       #10b981;
    --warning:       #f59e0b;
    --danger:        #ef4444;
    --info:          #3b82f6;
    --high:          #ef4444;
    --medium:        #f59e0b;
    --low:           #10b981;
}

/* ── Global Reset ─────────────────────────────────────────────────────────── */
html, body, [data-testid="stAppViewContainer"] {
    background: var(--bg-primary) !important;
    font-family: 'Inter', sans-serif !important;
    color: var(--text-primary) !important;
}

[data-testid="stSidebar"] {
    background: var(--bg-secondary) !important;
    border-right: 1px solid var(--border);
}

[data-testid="stHeader"] {
    background: transparent !important;
}

/* ── Typography ───────────────────────────────────────────────────────────── */
h1, h2, h3, h4, h5, h6 {
    font-family: 'Inter', sans-serif !important;
    color: var(--text-primary) !important;
    letter-spacing: -0.02em;
}

p, span, div, label {
    font-family: 'Inter', sans-serif !important;
    color: var(--text-primary) !important;
}

/* ── Buttons ──────────────────────────────────────────────────────────────── */
.stButton > button {
    background: linear-gradient(135deg, var(--accent), var(--accent-2)) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.6rem 1.4rem !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    letter-spacing: 0.01em !important;
    transition: all 0.2s ease !important;
    box-shadow: 0 4px 15px var(--accent-glow) !important;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 25px var(--accent-glow) !important;
    filter: brightness(1.1) !important;
}
.stButton > button:active {
    transform: translateY(0) !important;
}

/* ── Inputs ───────────────────────────────────────────────────────────────── */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div,
.stNumberInput > div > div > input {
    background: var(--bg-card) !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', sans-serif !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: var(--border-focus) !important;
    box-shadow: 0 0 0 3px var(--accent-glow) !important;
}

/* ── File uploader ────────────────────────────────────────────────────────── */
[data-testid="stFileUploader"] {
    background: var(--bg-card) !important;
    border: 2px dashed rgba(139,92,246,0.3) !important;
    border-radius: 16px !important;
    transition: all 0.3s ease !important;
}
[data-testid="stFileUploader"]:hover {
    border-color: var(--accent) !important;
    background: var(--bg-card-hover) !important;
    box-shadow: 0 0 30px var(--accent-glow) !important;
}

/* ── Tabs ─────────────────────────────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    background: var(--bg-card) !important;
    border-radius: 12px !important;
    padding: 4px !important;
    border: 1px solid var(--border) !important;
    gap: 4px !important;
}
.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    color: var(--text-secondary) !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    border: none !important;
    transition: all 0.2s !important;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, var(--accent), var(--accent-2)) !important;
    color: #fff !important;
    box-shadow: 0 4px 12px var(--accent-glow) !important;
}

/* ── Expanders ────────────────────────────────────────────────────────────── */
.streamlit-expanderHeader {
    background: var(--bg-card) !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
    color: var(--text-primary) !important;
    font-weight: 500 !important;
}
.streamlit-expanderContent {
    background: var(--bg-secondary) !important;
    border: 1px solid var(--border) !important;
    border-top: none !important;
    border-radius: 0 0 10px 10px !important;
}

/* ── Metrics ──────────────────────────────────────────────────────────────── */
[data-testid="stMetric"] {
    background: var(--bg-card) !important;
    border: 1px solid var(--border) !important;
    border-radius: 12px !important;
    padding: 1rem 1.2rem !important;
    transition: all 0.2s !important;
}
[data-testid="stMetric"]:hover {
    border-color: rgba(139,92,246,0.3) !important;
    transform: translateY(-2px) !important;
}
[data-testid="stMetricLabel"] {
    color: var(--text-secondary) !important;
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.05em !important;
}
[data-testid="stMetricValue"] {
    color: var(--text-primary) !important;
    font-size: 1.8rem !important;
    font-weight: 700 !important;
}

/* ── Alerts / Info boxes ─────────────────────────────────────────────────── */
.stAlert {
    border-radius: 10px !important;
    border: 1px solid !important;
}

/* ── Progress bar ─────────────────────────────────────────────────────────── */
.stProgress > div > div {
    background: linear-gradient(90deg, var(--accent), var(--accent-2)) !important;
    border-radius: 10px !important;
}
.stProgress > div {
    background: var(--bg-card) !important;
    border-radius: 10px !important;
}

/* ── Scrollbar ────────────────────────────────────────────────────────────── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: var(--bg-secondary); }
::-webkit-scrollbar-thumb { background: rgba(139,92,246,0.4); border-radius: 10px; }
::-webkit-scrollbar-thumb:hover { background: var(--accent); }

/* ── Custom component classes ─────────────────────────────────────────────── */
.card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 1.5rem;
    margin-bottom: 1rem;
    transition: all 0.2s ease;
}
.card:hover { border-color: rgba(139,92,246,0.25); }

.badge {
    display: inline-flex;
    align-items: center;
    padding: 0.2rem 0.65rem;
    border-radius: 20px;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
}
.badge-high   { background: rgba(239,68,68,0.15);  color: #ef4444; border: 1px solid rgba(239,68,68,0.3); }
.badge-medium { background: rgba(245,158,11,0.15); color: #f59e0b; border: 1px solid rgba(245,158,11,0.3); }
.badge-low    { background: rgba(16,185,129,0.15); color: #10b981; border: 1px solid rgba(16,185,129,0.3); }
.badge-info   { background: rgba(59,130,246,0.15); color: #3b82f6; border: 1px solid rgba(59,130,246,0.3); }
.badge-accent { background: rgba(139,92,246,0.15); color: #8b5cf6; border: 1px solid rgba(139,92,246,0.3); }

.hero-title {
    font-size: 3rem;
    font-weight: 800;
    background: linear-gradient(135deg, #f0f0f8 0%, #8b5cf6 50%, #6366f1 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    letter-spacing: -0.04em;
    line-height: 1.1;
}
.hero-sub {
    font-size: 1.1rem;
    color: var(--text-secondary) !important;
    font-weight: 400;
    line-height: 1.6;
}

.step-indicator {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.7rem 1rem;
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 10px;
    margin-bottom: 0.5rem;
    font-size: 0.9rem;
    font-weight: 500;
}
.step-done    { border-color: rgba(16,185,129,0.4);  background: rgba(16,185,129,0.05); }
.step-active  { border-color: rgba(139,92,246,0.5);  background: rgba(139,92,246,0.08);
                animation: pulse-border 1.5s infinite; }
.step-pending { opacity: 0.45; }

@keyframes pulse-border {
    0%, 100% { border-color: rgba(139,92,246,0.5); }
    50%       { border-color: rgba(139,92,246,0.9); box-shadow: 0 0 12px rgba(139,92,246,0.3); }
}

.speaker-turn {
    padding: 0.8rem 1rem;
    border-radius: 10px;
    margin-bottom: 0.6rem;
    border-left: 3px solid;
    font-size: 0.9rem;
    line-height: 1.6;
}

.action-item-row {
    display: grid;
    grid-template-columns: 1fr auto auto auto;
    gap: 1rem;
    align-items: start;
    padding: 1rem 1.2rem;
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    margin-bottom: 0.6rem;
    transition: all 0.2s;
}
.action-item-row:hover {
    border-color: rgba(139,92,246,0.25);
    background: var(--bg-card-hover);
}

.stat-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.8rem;
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 20px;
    font-size: 0.82rem;
    font-weight: 500;
    color: var(--text-secondary) !important;
}

.confidence-bar {
    height: 6px;
    border-radius: 3px;
    background: var(--bg-secondary);
    overflow: hidden;
    margin-top: 4px;
}
.confidence-fill {
    height: 100%;
    border-radius: 3px;
    background: linear-gradient(90deg, var(--accent), var(--accent-2));
    transition: width 0.8s ease;
}

.rag-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.3rem 0.75rem;
    background: rgba(139,92,246,0.1);
    border: 1px solid rgba(139,92,246,0.3);
    border-radius: 20px;
    font-size: 0.78rem;
    font-weight: 600;
    color: #8b5cf6 !important;
}
</style>
""",
    unsafe_allow_html=True,
)


# ── Speaker color palette ─────────────────────────────────────────────────────
SPEAKER_COLORS = [
    ("#8b5cf6", "rgba(139,92,246,0.08)"),
    ("#06b6d4", "rgba(6,182,212,0.08)"),
    ("#10b981", "rgba(16,185,129,0.08)"),
    ("#f59e0b", "rgba(245,158,11,0.08)"),
    ("#ef4444", "rgba(239,68,68,0.08)"),
    ("#ec4899", "rgba(236,72,153,0.08)"),
]


def get_speaker_color(speaker: str, speaker_map: dict) -> tuple[str, str]:
    if speaker not in speaker_map:
        speaker_map[speaker] = SPEAKER_COLORS[len(speaker_map) % len(SPEAKER_COLORS)]
    return speaker_map[speaker]


# ── Helpers ───────────────────────────────────────────────────────────────────

def priority_badge(priority: str) -> str:
    cls = f"badge-{priority.lower()}"
    icons = {"high": "🔴", "medium": "🟡", "low": "🟢"}
    icon = icons.get(priority.lower(), "⚪")
    return f'<span class="badge {cls}">{icon} {priority.upper()}</span>'


def confidence_html(score: float) -> str:
    pct = int(score * 100)
    color = "#10b981" if score >= 0.8 else "#f59e0b" if score >= 0.6 else "#ef4444"
    return (
        f'<div style="display:flex;align-items:center;gap:0.5rem;">'
        f'<div class="confidence-bar" style="width:80px;">'
        f'<div class="confidence-fill" style="width:{pct}%;background:{color};"></div>'
        f'</div>'
        f'<span style="font-size:0.8rem;color:{color};font-weight:600;">{pct}%</span>'
        f'</div>'
    )


def step_html(label: str, icon: str, state: str) -> str:
    """state: 'done' | 'active' | 'pending'"""
    icons = {"done": "✅", "active": "⚡", "pending": "⏳"}
    return (
        f'<div class="step-indicator step-{state}">'
        f'{icons[state]} {label}'
        f'</div>'
    )


# ── Pipeline runner (called directly — no HTTP) ───────────────────────────────

def run_pipeline(
    audio_bytes: bytes,
    filename: str,
    meeting_title: Optional[str],
    meeting_date: Optional[str],
    participants: Optional[str],
    project_name: Optional[str],
    additional_context: Optional[str],
    speakers_expected: Optional[int],
    index_result: bool,
    progress_container,
    steps_container,
) -> dict:
    """
    Run the full pipeline and update the UI progress containers in real-time.
    Returns a dict with keys: transcript, minutes, elapsed
    """
    from pipeline.extraction import extract_minutes
    from pipeline.rag import get_rag_context
    from pipeline.transcription import transcribe_audio
    from utils.audio_utils import cleanup_temp_file, save_uploaded_file, validate_audio_file
    from vector_store.chroma_store import get_store

    start = time.time()
    steps = ["Saving audio", "Transcribing", "Retrieving context", "Extracting minutes", "Indexing"]

    def update_steps(current: int):
        html = ""
        for i, step in enumerate(steps):
            if i < current:
                html += step_html(step, "", "done")
            elif i == current:
                html += step_html(step, "", "active")
            else:
                html += step_html(step, "", "pending")
        steps_container.markdown(html, unsafe_allow_html=True)

    # Step 0: Save
    update_steps(0)
    progress_container.progress(0.05, "Saving audio file...")
    tmp_path = save_uploaded_file(audio_bytes, filename)
    validate_audio_file(tmp_path)

    # Step 1: Transcribe
    update_steps(1)
    progress_container.progress(0.2, "Transcribing audio... (this may take a moment)")
    participant_list = (
        [p.strip() for p in participants.split(",") if p.strip()]
        if participants else None
    )
    transcript = transcribe_audio(
        tmp_path,
        speakers_expected=speakers_expected if speakers_expected and speakers_expected > 0 else None,
        language="en",
    )
    cleanup_temp_file(tmp_path)

    # Step 2: RAG
    update_steps(2)
    progress_container.progress(0.5, "Retrieving historical context from knowledge base...")
    rag_context = get_rag_context(transcript, project_name=project_name or None)

    # Step 3: Extract
    update_steps(3)
    progress_container.progress(0.65, "Extracting structured minutes with AI...")
    minutes = extract_minutes(
        transcript,
        rag_context=rag_context,
        meeting_title=meeting_title or None,
        meeting_date=meeting_date or None,
        participants=participant_list,
        project_name=project_name or None,
        additional_context=additional_context or None,
    )

    # Step 4: Index
    update_steps(4)
    progress_container.progress(0.9, "Indexing meeting in knowledge base...")
    if index_result:
        store = get_store()
        store.index_meeting(transcript, minutes)

    progress_container.progress(1.0, "Done!")
    update_steps(5)

    elapsed = time.time() - start
    return {"transcript": transcript, "minutes": minutes, "elapsed": elapsed, "rag_context": rag_context}


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        '<div style="text-align:center;padding:1rem 0 0.5rem;">'
        '<div style="font-size:2.5rem;">🎙️</div>'
        '<div style="font-size:1.2rem;font-weight:800;letter-spacing:-0.02em;">MeetingMind</div>'
        '<div style="font-size:0.75rem;color:#9090b0;margin-top:0.2rem;">AI Meeting Intelligence</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    st.divider()

    page = st.radio(
        "Navigation",
        ["🎙️ Process Meeting", "📚 Knowledge Base", "⚙️ Settings"],
        label_visibility="collapsed",
    )

    st.divider()

    # Quick stats
    try:
        from vector_store.chroma_store import get_store
        store = get_store()
        chunks = store.total_chunks
        meetings = len(store.list_meetings())
        st.markdown(
            f'<div style="padding:0.5rem 0;">'
            f'<div class="stat-pill" style="margin-bottom:0.5rem;display:flex;">📦 {chunks} indexed chunks</div>'
            f'<div class="stat-pill" style="display:flex;">🗓️ {meetings} past meetings</div>'
            f"</div>",
            unsafe_allow_html=True,
        )
    except Exception:
        st.caption("Knowledge base not initialized")

    st.divider()
    st.markdown(
        '<div style="font-size:0.72rem;color:#5a5a7a;text-align:center;padding-bottom:0.5rem;">'
        "Built with OpenAI · ChromaDB · FastAPI<br>© 2025 MeetingMind AI"
        "</div>",
        unsafe_allow_html=True,
    )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: Process Meeting
# ══════════════════════════════════════════════════════════════════════════════

if page == "🎙️ Process Meeting":

    # Hero section
    st.markdown(
        '<div style="padding: 2rem 0 1.5rem;">'
        '<div class="hero-title">Turn Meetings Into<br>Actionable Minutes</div>'
        '<div class="hero-sub" style="margin-top:0.75rem;max-width:600px;">'
        "Upload your meeting recording and let AI extract action items, decisions, "
        "and insights — with context from your past meetings."
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    # ── Two-column layout ─────────────────────────────────────────────────────
    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        st.markdown("### 📁 Upload Audio")
        audio_file = st.file_uploader(
            "Drop your meeting recording here",
            type=["mp3", "mp4", "wav", "m4a", "ogg", "flac", "webm"],
            help="Supported: MP3, MP4, WAV, M4A, OGG, FLAC, WEBM (max 500MB)",
            label_visibility="collapsed",
        )

        if audio_file:
            st.markdown(
                f'<div class="card" style="margin-top:0.5rem;">'
                f'<div style="font-size:0.8rem;color:#9090b0;margin-bottom:0.3rem;">SELECTED FILE</div>'
                f'<div style="font-weight:600;font-size:1rem;">{audio_file.name}</div>'
                f'<div style="font-size:0.8rem;color:#9090b0;margin-top:0.2rem;">'
                f'{audio_file.size / (1024*1024):.1f} MB</div>'
                f"</div>",
                unsafe_allow_html=True,
            )
            st.audio(audio_file)

    with col_right:
        st.markdown("### 🛠️ Meeting Details")
        meeting_title = st.text_input(
            "Meeting Title", placeholder="e.g., Q4 Product Review", key="meeting_title"
        )
        col_date, col_type = st.columns(2)
        with col_date:
            from datetime import date
            meeting_date = st.date_input("Meeting Date", value=date.today(), key="meeting_date")
        with col_type:
            speakers_expected = st.number_input(
                "Speakers (hint)", min_value=0, max_value=20, value=0,
                help="Optional hint for diarization. 0 = auto-detect",
                key="speakers_count"
            )

        project_name = st.text_input(
            "Project / Team", placeholder="e.g., Platform Team", key="project_name"
        )
        participants = st.text_input(
            "Known Participants",
            placeholder="Alice, Bob, Carol (comma-separated)",
            key="participants",
        )
        additional_context = st.text_area(
            "Additional Context",
            placeholder="e.g., This is a sprint planning meeting for Sprint 42...",
            height=80,
            key="additional_context",
        )
        index_result = st.toggle(
            "Add to knowledge base for future meetings",
            value=True,
            key="index_result",
        )

    st.divider()

    # ── Process button ────────────────────────────────────────────────────────
    btn_col, _ = st.columns([1, 3])
    with btn_col:
        process_btn = st.button(
            "⚡ Generate Minutes",
            disabled=(audio_file is None),
            use_container_width=True,
            key="process_btn",
        )

    if audio_file is None:
        st.markdown(
            '<div style="text-align:center;padding:3rem;color:#5a5a7a;">'
            "Upload a meeting recording to get started"
            "</div>",
            unsafe_allow_html=True,
        )

    # ── Processing ────────────────────────────────────────────────────────────
    if process_btn and audio_file:
        st.divider()
        st.markdown("### ⚡ Processing Pipeline")

        prog_col, steps_col = st.columns([2, 1])
        with prog_col:
            progress_bar = st.progress(0, "Initializing...")
        with steps_col:
            steps_placeholder = st.empty()

        try:
            result = run_pipeline(
                audio_bytes=audio_file.getvalue(),
                filename=audio_file.name,
                meeting_title=meeting_title,
                meeting_date=str(meeting_date),
                participants=participants,
                project_name=project_name,
                additional_context=additional_context,
                speakers_expected=speakers_expected,
                index_result=index_result,
                progress_container=progress_bar,
                steps_container=steps_placeholder,
            )
            st.session_state["last_result"] = result
            st.success(
                f"✅ Minutes generated in {result['elapsed']:.1f}s! "
                f"Scroll down to view results."
            )
        except Exception as e:
            st.error(f"❌ Processing failed: {e}")
            st.exception(e)

    # ── Results ───────────────────────────────────────────────────────────────
    if "last_result" in st.session_state:
        result = st.session_state["last_result"]
        minutes = result["minutes"]
        transcript = result["transcript"]
        rag_context = result.get("rag_context")

        st.divider()
        st.markdown("## 📋 Meeting Minutes")

        # ── Header card ───────────────────────────────────────────────────────
        rag_badge = ""
        if minutes.rag_context_used:
            rag_badge = '<span class="rag-badge">🔮 RAG context used</span>'

        st.markdown(
            f'<div class="card">'
            f'<div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:0.5rem;">'
            f'<div>'
            f'<div style="font-size:1.5rem;font-weight:800;letter-spacing:-0.02em;">{minutes.title}</div>'
            f'<div style="color:#9090b0;font-size:0.85rem;margin-top:0.3rem;">'
            f'📅 {minutes.date} &nbsp;·&nbsp; 🏷️ {minutes.meeting_type.value.title()} &nbsp;·&nbsp; '
            f'👥 {", ".join(minutes.participants) if minutes.participants else "Not identified"}'
            f"</div>"
            f"</div>"
            f'<div style="display:flex;align-items:center;gap:0.5rem;">'
            f"{rag_badge}"
            f'<div>{confidence_html(minutes.overall_confidence)}</div>'
            f"</div>"
            f"</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

        # ── Metrics ───────────────────────────────────────────────────────────
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.metric("Action Items", len(minutes.action_items))
        with m2:
            st.metric("Decisions", len(minutes.decisions))
        with m3:
            st.metric("Open Questions", len(minutes.open_questions))
        with m4:
            st.metric("Risks/Blockers", len(minutes.risks_and_blockers))

        # ── Tabs ──────────────────────────────────────────────────────────────
        tab_min, tab_action, tab_transcript, tab_rag, tab_export = st.tabs(
            ["📄 Minutes", "✅ Action Items", "🎙️ Transcript", "🔮 RAG Context", "📥 Export"]
        )

        # ── Tab: Minutes ───────────────────────────────────────────────────────
        with tab_min:
            st.markdown("#### Executive Summary")
            st.markdown(
                f'<div class="card">{minutes.executive_summary}</div>',
                unsafe_allow_html=True,
            )

            if minutes.key_discussion_points:
                st.markdown("#### Key Discussion Points")
                for point in minutes.key_discussion_points:
                    st.markdown(f"• {point}")

            if minutes.decisions:
                st.markdown("#### ✅ Decisions Made")
                for dec in minutes.decisions:
                    with st.expander(f"📌 {dec.description[:80]}{'...' if len(dec.description)>80 else ''}"):
                        if dec.rationale:
                            st.markdown(f"**Rationale:** {dec.rationale}")
                        if dec.made_by:
                            st.markdown(f"**By:** {dec.made_by}")
                        if dec.source_quote:
                            st.markdown(
                                f'<div style="border-left:3px solid #8b5cf6;padding:0.5rem 0.75rem;'
                                f'background:rgba(139,92,246,0.05);border-radius:0 6px 6px 0;'
                                f'font-style:italic;color:#9090b0;font-size:0.85rem;">"{dec.source_quote}"</div>',
                                unsafe_allow_html=True,
                            )

            if minutes.risks_and_blockers:
                st.markdown("#### ⚠️ Risks & Blockers")
                for rb in minutes.risks_and_blockers:
                    st.markdown(
                        f'{priority_badge(rb.severity.value)} **{rb.description}**'
                        + (f' *(Owner: {rb.owner})*' if rb.owner else ""),
                        unsafe_allow_html=True,
                    )

            if minutes.open_questions:
                st.markdown("#### ❓ Open Questions")
                for q in minutes.open_questions:
                    st.markdown(f"• {q}")

            if minutes.next_steps:
                st.markdown("#### ➡️ Next Steps")
                for ns in minutes.next_steps:
                    st.markdown(f"• {ns}")

            if minutes.next_meeting:
                st.info(f"📅 **Next Meeting:** {minutes.next_meeting}")

            if minutes.low_confidence_items:
                st.warning(
                    "⚠️ **Items requiring human review:**\n"
                    + "\n".join(f"• {item}" for item in minutes.low_confidence_items)
                )

        # ── Tab: Action Items ──────────────────────────────────────────────────
        with tab_action:
            if not minutes.action_items:
                st.info("No action items were identified in this meeting.")
            else:
                st.markdown(
                    f"**{len(minutes.action_items)} action items extracted**",
                    unsafe_allow_html=True,
                )

                # Filter controls
                fc1, fc2 = st.columns(2)
                with fc1:
                    priority_filter = st.multiselect(
                        "Filter by priority",
                        ["high", "medium", "low"],
                        default=["high", "medium", "low"],
                        key="priority_filter",
                    )
                with fc2:
                    min_confidence = st.slider(
                        "Min confidence", 0.0, 1.0, 0.0, 0.05, key="ai_confidence"
                    )

                filtered = [
                    ai for ai in minutes.action_items
                    if ai.priority.value in priority_filter
                    and ai.confidence >= min_confidence
                ]

                st.markdown(
                    '<div style="display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:0.5rem;'
                    'padding:0.5rem 1rem;color:#9090b0;font-size:0.75rem;font-weight:600;'
                    'text-transform:uppercase;letter-spacing:0.05em;">',
                    unsafe_allow_html=True,
                )

                for ai in filtered:
                    conf_color = (
                        "#10b981" if ai.confidence >= 0.8
                        else "#f59e0b" if ai.confidence >= 0.6
                        else "#ef4444"
                    )
                    with st.expander(
                        f"{priority_badge(ai.priority.value)} {ai.description[:70]}{'...' if len(ai.description)>70 else ''}",
                        expanded=ai.priority.value == "high",
                    ):
                        c1, c2, c3 = st.columns(3)
                        with c1:
                            st.markdown(f"**Owner:** {ai.owner or 'TBD'}")
                        with c2:
                            st.markdown(f"**Deadline:** {ai.deadline or 'TBD'}")
                        with c3:
                            st.markdown(
                                f"**Confidence:** "
                                f'<span style="color:{conf_color};font-weight:600;">'
                                f"{ai.confidence:.0%}</span>",
                                unsafe_allow_html=True,
                            )
                        if ai.source_quote:
                            st.markdown(
                                f'<div style="border-left:3px solid #8b5cf6;padding:0.5rem 0.75rem;'
                                f'background:rgba(139,92,246,0.05);border-radius:0 6px 6px 0;'
                                f'font-style:italic;color:#9090b0;font-size:0.85rem;margin-top:0.5rem;">'
                                f'"{ai.source_quote}"</div>',
                                unsafe_allow_html=True,
                            )

        # ── Tab: Transcript ────────────────────────────────────────────────────
        with tab_transcript:
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:1rem;margin-bottom:1rem;">'
                f'<span class="stat-pill">🎙️ {transcript.provider}</span>'
                f'<span class="stat-pill">🌐 {transcript.language.upper()}</span>'
                f'<span class="stat-pill">{"👥 Diarized" if transcript.has_diarization else "👤 No diarization"}</span>'
                f"</div>",
                unsafe_allow_html=True,
            )

            if transcript.has_diarization and transcript.speaker_turns:
                speaker_color_map: dict = {}
                for turn in transcript.speaker_turns:
                    border_color, bg_color = get_speaker_color(turn.speaker, speaker_color_map)
                    ts = turn.timestamp_label
                    st.markdown(
                        f'<div class="speaker-turn" style="border-left-color:{border_color};background:{bg_color};">'
                        f'<div style="display:flex;justify-content:space-between;margin-bottom:0.3rem;">'
                        f'<span style="font-weight:600;font-size:0.85rem;color:{border_color};">{turn.speaker}</span>'
                        f'<span style="font-size:0.75rem;color:#5a5a7a;font-family:\'JetBrains Mono\',monospace;">{ts}</span>'
                        f"</div>"
                        f'<div style="font-size:0.9rem;line-height:1.6;">{turn.text}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
            else:
                st.text_area(
                    "Raw Transcript",
                    value=transcript.raw_text,
                    height=400,
                    disabled=True,
                )

        # ── Tab: RAG Context ───────────────────────────────────────────────────
        with tab_rag:
            if rag_context and rag_context.was_used:
                st.success(
                    f"🔮 RAG enhanced this extraction with **{len(rag_context.chunks)}** "
                    f"chunks from past meetings."
                )
                for i, (chunk, score) in enumerate(
                    zip(rag_context.chunks, rag_context.similarity_scores), 1
                ):
                    with st.expander(
                        f"Chunk #{i} — Similarity: {score:.3f} | "
                        f"{chunk.metadata.get('title', 'Past meeting')} "
                        f"({chunk.metadata.get('date', '')})"
                    ):
                        st.markdown(
                            f'<div style="font-family:\'JetBrains Mono\',monospace;'
                            f'font-size:0.82rem;line-height:1.6;color:#c0c0d0;">'
                            f"{chunk.text}"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
            else:
                st.info(
                    "No historical context was retrieved for this meeting. "
                    "This could be because:\n"
                    "- The knowledge base is empty (first meeting processed)\n"
                    "- No past meetings had sufficient similarity (threshold not met)\n"
                    "- RAG is disabled in settings"
                )

        # ── Tab: Export ────────────────────────────────────────────────────────
        with tab_export:
            st.markdown("### Download Meeting Minutes")
            ec1, ec2, ec3 = st.columns(3)

            from utils.export_utils import minutes_to_docx, minutes_to_markdown

            with ec1:
                st.markdown("**📄 DOCX** — Microsoft Word")
                try:
                    docx_bytes = minutes_to_docx(minutes)
                    st.download_button(
                        label="⬇ Download DOCX",
                        data=docx_bytes,
                        file_name=f"minutes_{minutes.meeting_id[:8]}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        use_container_width=True,
                    )
                except Exception as e:
                    st.error(f"DOCX generation failed: {e}")

            with ec2:
                st.markdown("**📝 Markdown** — Universal format")
                md_text = minutes_to_markdown(minutes)
                st.download_button(
                    label="⬇ Download Markdown",
                    data=md_text.encode("utf-8"),
                    file_name=f"minutes_{minutes.meeting_id[:8]}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )

            with ec3:
                st.markdown("**🔧 JSON** — Raw structured data")
                json_text = minutes.model_dump_json(indent=2)
                st.download_button(
                    label="⬇ Download JSON",
                    data=json_text.encode("utf-8"),
                    file_name=f"minutes_{minutes.meeting_id[:8]}.json",
                    mime="application/json",
                    use_container_width=True,
                )

            st.divider()
            st.markdown("**Preview (Markdown)**")
            md_preview = minutes_to_markdown(minutes)
            st.code(md_preview, language="markdown")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: Knowledge Base
# ══════════════════════════════════════════════════════════════════════════════

elif page == "📚 Knowledge Base":
    st.markdown(
        '<div class="hero-title" style="font-size:2rem;">Knowledge Base</div>'
        '<div class="hero-sub">Past meetings indexed for RAG context retrieval</div>',
        unsafe_allow_html=True,
    )
    st.markdown("---")

    try:
        from vector_store.chroma_store import get_store
        store = get_store()

        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Total Indexed Chunks", store.total_chunks)
        with col_b:
            meetings = store.list_meetings()
            st.metric("Indexed Meetings", len(meetings))

        if not meetings:
            st.info(
                "The knowledge base is empty. "
                "Process your first meeting to start building context."
            )
        else:
            st.markdown("### Indexed Meetings")
            for meeting in meetings:
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.markdown(
                        f'<div class="card" style="padding:0.8rem 1rem;">'
                        f'<div style="font-weight:600;">{meeting["title"]}</div>'
                        f'<div style="color:#9090b0;font-size:0.8rem;">📅 {meeting["date"]} · ID: {meeting["meeting_id"][:8]}...</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                with col2:
                    if st.button("🔍 Search", key=f"search_{meeting['meeting_id']}"):
                        pass  # TODO: implement per-meeting search
                with col3:
                    if st.button(
                        "🗑️ Delete",
                        key=f"del_{meeting['meeting_id']}",
                        type="secondary",
                    ):
                        store.delete_meeting(meeting["meeting_id"])
                        st.rerun()

        st.divider()
        st.markdown("### 🔍 Semantic Search")
        search_query = st.text_input(
            "Search past meetings",
            placeholder="e.g., What was decided about the API redesign?",
            key="kb_search",
        )
        if search_query:
            results = store.retrieve(search_query, top_k=5, similarity_threshold=0.4)
            if results.was_used:
                for chunk, score in zip(results.chunks, results.similarity_scores):
                    st.markdown(
                        f'<div class="card">'
                        f'<div style="display:flex;justify-content:space-between;margin-bottom:0.5rem;">'
                        f'<span style="font-size:0.8rem;color:#9090b0;">'
                        f'📅 {chunk.metadata.get("date","")} · '
                        f'📌 {chunk.metadata.get("title","")}'
                        f'</span>'
                        f'<span class="badge badge-accent">sim: {score:.3f}</span>'
                        f'</div>'
                        f'<div style="font-size:0.9rem;line-height:1.6;">{chunk.text}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
            else:
                st.info("No relevant results found above the similarity threshold.")

    except Exception as e:
        st.error(f"Could not load knowledge base: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: Settings
# ══════════════════════════════════════════════════════════════════════════════

elif page == "⚙️ Settings":
    st.markdown(
        '<div class="hero-title" style="font-size:2rem;">Settings</div>'
        '<div class="hero-sub">Configure your AI pipeline</div>',
        unsafe_allow_html=True,
    )
    st.markdown("---")

    from config import settings

    st.markdown("### 🔑 API Configuration")
    st.markdown(
        "Configure your API keys in the `.env` file (copy from `.env.example`). "
        "Restart the app after making changes."
    )

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        st.markdown("**Current Configuration**")
        config_data = {
            "Transcription Provider": settings.transcription_provider,
            "LLM Provider": settings.llm_provider,
            "LLM Model": settings.llm_model,
            "Embedding Provider": settings.embedding_provider,
            "Embedding Model": settings.embedding_model,
            "RAG Enabled": str(settings.rag_enabled),
            "RAG Top-K": str(settings.rag_top_k),
            "RAG Similarity Threshold": str(settings.rag_similarity_threshold),
        }
        for k, v in config_data.items():
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;padding:0.4rem 0;'
                f'border-bottom:1px solid rgba(255,255,255,0.05);">'
                f'<span style="color:#9090b0;font-size:0.85rem;">{k}</span>'
                f'<span class="badge badge-accent">{v}</span>'
                f"</div>",
                unsafe_allow_html=True,
            )

    with col_s2:
        st.markdown("**API Key Status**")
        from config import settings as s
        keys = {
            "OpenAI API Key": bool(s.openai_api_key and s.openai_api_key.startswith("sk-")),
            "AssemblyAI API Key": bool(s.assemblyai_api_key),
            "Anthropic API Key": bool(s.anthropic_api_key),
        }
        for key_name, is_set in keys.items():
            icon = "✅" if is_set else "❌"
            color = "#10b981" if is_set else "#ef4444"
            label = "Configured" if is_set else "Not set"
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;'
                f'padding:0.4rem 0;border-bottom:1px solid rgba(255,255,255,0.05);">'
                f'<span style="color:#9090b0;font-size:0.85rem;">{key_name}</span>'
                f'<span style="color:{color};font-size:0.85rem;font-weight:600;">{icon} {label}</span>'
                f"</div>",
                unsafe_allow_html=True,
            )

    st.divider()
    st.markdown("### 📋 Provider Guide")
    with st.expander("Which transcription provider should I use?"):
        st.markdown("""
| Provider | Best for | Diarization | Cost |
|---|---|---|---|
| `openai_whisper` | Quick MVP, already have OpenAI key | ❌ | ~$0.006/min |
| `assemblyai` | Production, need speaker diarization | ✅ | ~$0.012/min |
| `local_whisper` | Privacy-sensitive data, offline | ❌ | Free (GPU req.) |
        """)
    with st.expander("How do I set up the .env file?"):
        st.code("""
# 1. Copy the example file
cp .env.example .env

# 2. Edit .env and add your API key
OPENAI_API_KEY=sk-your-key-here

# 3. Restart the Streamlit app
streamlit run app.py
        """, language="bash")
