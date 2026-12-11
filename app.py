import json
import os

import docx
import streamlit as st
from groq import Groq
from pypdf import PdfReader

# ----------------------------------------------------------------------------
# Page config
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Resume Assistant · Executive ATS Studio",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Fallback list, used only if the live model list can't be fetched.
FALLBACK_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
SKIP_WORDS = ("whisper", "guard", "tts", "orpheus", "playai", "compound", "embed")

MAX_CHARS = 12000
PRIORITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}
PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
STATUS_ICON = {"met": "✅", "partial": "🟡", "missing": "❌"}


# ----------------------------------------------------------------------------
# Luxury UI Styling
# ----------------------------------------------------------------------------
def inject_luxury_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {
            --bg-canvas: #090d16;
            --bg-surface: rgba(17, 24, 39, 0.78);
            --bg-surface-strong: #111827;
            --bg-card-elevated: linear-gradient(145deg, rgba(23, 33, 54, 0.92), rgba(13, 19, 33, 0.95));
            --border-subtle: rgba(148, 163, 184, 0.14);
            --border-gold: rgba(212, 175, 55, 0.35);
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --accent-gold: #e5c158;
            --accent-gold-deep: #b88b28;
            --accent-emerald: #10b981;
            --accent-amber: #f59e0b;
            --accent-rose: #f43f5e;
        }

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: var(--text-primary);
        }

        code, pre, .mono-badge {
            font-family: 'JetBrains Mono', monospace !important;
        }

        .stApp {
            background:
                radial-gradient(circle at 12% 8%, rgba(212, 175, 55, 0.11), transparent 34%),
                radial-gradient(circle at 88% 14%, rgba(56, 189, 248, 0.08), transparent 36%),
                radial-gradient(circle at 50% 100%, rgba(16, 185, 129, 0.06), transparent 42%),
                var(--bg-canvas);
        }

        /* Sidebar refinement */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(13, 19, 33, 0.96) 0%, rgba(8, 12, 22, 0.98) 100%);
            border-right: 1px solid var(--border-subtle);
        }

        [data-testid="stSidebar"] .stMarkdown p {
            color: var(--text-secondary);
        }

        /* Hero Banner */
        .lux-hero {
            background: linear-gradient(135deg, rgba(20, 29, 48, 0.92) 0%, rgba(12, 18, 32, 0.96) 65%, rgba(34, 27, 14, 0.55) 100%);
            border: 1px solid var(--border-gold);
            border-radius: 22px;
            padding: 30px 34px;
            margin-bottom: 24px;
            box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.07);
            position: relative;
            overflow: hidden;
        }

        .lux-kicker {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-size: 11.5px;
            font-weight: 700;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            color: var(--accent-gold);
            background: rgba(229, 193, 88, 0.1);
            border: 1px solid rgba(229, 193, 88, 0.28);
            padding: 6px 12px;
            border-radius: 999px;
            margin-bottom: 14px;
        }

        .lux-title {
            font-size: clamp(1.85rem, 3vw, 2.55rem);
            font-weight: 800;
            letter-spacing: -0.03em;
            line-height: 1.15;
            margin: 0 0 10px 0;
            background: linear-gradient(120deg, #ffffff 15%, #f3df9b 65%, #d4af37 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .lux-subtitle {
            color: #cbd5e1;
            font-size: 1.02rem;
            line-height: 1.6;
            max-width: 780px;
            margin: 0;
        }

        /* Section Cards */
        .lux-panel {
            background: var(--bg-card-elevated);
            border: 1px solid var(--border-subtle);
            border-radius: 18px;
            padding: 20px 22px;
            box-shadow: 0 14px 36px rgba(0, 0, 0, 0.32);
            margin-bottom: 14px;
        }

        .lux-panel-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 10px;
        }

        .lux-panel-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #f8fafc;
            letter-spacing: -0.01em;
            margin: 0;
        }

        .lux-step-pill {
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--accent-gold);
            background: rgba(229, 193, 88, 0.12);
            border: 1px solid rgba(229, 193, 88, 0.25);
            padding: 3px 10px;
            border-radius: 999px;
        }

        /* Inputs & File Uploader */
        .stTextArea textarea {
            background-color: rgba(8, 13, 24, 0.85) !important;
            border: 1px solid rgba(148, 163, 184, 0.2) !important;
            border-radius: 14px !important;
            color: #f1f5f9 !important;
            font-size: 0.94rem !important;
            line-height: 1.55 !important;
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
        }

        .stTextArea textarea:focus {
            border-color: var(--accent-gold) !important;
            box-shadow: 0 0 0 3px rgba(229, 193, 88, 0.14) !important;
        }

        [data-testid="stFileUploaderDropzone"] {
            background: rgba(8, 13, 24, 0.68) !important;
            border: 1px dashed rgba(229, 193, 88, 0.35) !important;
            border-radius: 14px !important;
            padding: 14px !important;
        }

        /* Primary CTA Button */
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #f0cf6b 0%, #d4af37 52%, #b2871e 100%) !important;
            color: #090d16 !important;
            font-weight: 800 !important;
            font-size: 1rem !important;
            letter-spacing: 0.01em !important;
            border: none !important;
            border-radius: 14px !important;
            padding: 13px 24px !important;
            box-shadow: 0 12px 28px rgba(212, 175, 55, 0.28) !important;
            transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease !important;
        }

        .stButton > button[kind="primary"]:hover {
            transform: translateY(-1px) !important;
            box-shadow: 0 16px 34px rgba(212, 175, 55, 0.38) !important;
            filter: brightness(1.04) !important;
        }

        /* Download Button */
        .stDownloadButton > button {
            background: rgba(17, 24, 39, 0.9) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(229, 193, 88, 0.35) !important;
            border-radius: 12px !important;
            font-weight: 600 !important;
            padding: 10px 18px !important;
            transition: all 0.2s ease !important;
        }

        .stDownloadButton > button:hover {
            border-color: var(--accent-gold) !important;
            background: rgba(229, 193, 88, 0.12) !important;
        }

        /* Tabs Styling */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            background: rgba(11, 16, 29, 0.82);
            padding: 8px;
            border-radius: 16px;
            border: 1px solid var(--border-subtle);
            overflow-x: auto;
        }

        .stTabs [data-baseweb="tab"] {
            height: 42px;
            border-radius: 11px;
            padding: 0 16px;
            font-weight: 600;
            font-size: 0.88rem;
            color: #94a3b8;
            background: transparent;
            border: 1px solid transparent;
            white-space: nowrap;
        }

        .stTabs [data-baseweb="tab"]:hover {
            color: #f8fafc;
            background: rgba(255, 255, 255, 0.04);
        }

        .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, rgba(229, 193, 88, 0.2), rgba(229, 193, 88, 0.08)) !important;
            color: #f9e49c !important;
            border: 1px solid rgba(229, 193, 88, 0.4) !important;
        }

        .stTabs [data-baseweb="tab-highlight"] {
            display: none !important;
        }

        /* Metric Cards */
        [data-testid="stMetric"] {
            background: var(--bg-card-elevated);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 16px 18px;
            box-shadow: 0 10px 26px rgba(0, 0, 0, 0.28);
        }

        [data-testid="stMetricLabel"] {
            color: #94a3b8 !important;
            font-weight: 600 !important;
            font-size: 0.82rem !important;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }

        [data-testid="stMetricValue"] {
            color: #ffffff !important;
            font-weight: 800 !important;
            letter-spacing: -0.02em;
        }

        /* Expanders */
        [data-testid="stExpander"] {
            background: rgba(15, 23, 42, 0.72);
            border: 1px solid var(--border-subtle) !important;
            border-radius: 14px !important;
            margin-bottom: 10px;
            overflow: hidden;
        }

        [data-testid="stExpander"] summary {
            font-weight: 600;
            color: #f1f5f9;
        }

        /* Keyword chips */
        .kw-cloud {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 8px;
        }

        .kw-pill-ok {
            background: rgba(16, 185, 129, 0.12);
            color: #6ee7b7;
            border: 1px solid rgba(16, 185, 129, 0.28);
            padding: 5px 11px;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
            font-family: 'JetBrains Mono', monospace;
        }

        /* Verdict & Summary Box */
        .verdict-card {
            background: linear-gradient(145deg, rgba(22, 31, 51, 0.9), rgba(13, 19, 33, 0.95));
            border: 1px solid rgba(229, 193, 88, 0.25);
            border-radius: 16px;
            padding: 18px 20px;
            height: 100%;
        }

        .verdict-tag {
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #f3df9b;
            background: rgba(229, 193, 88, 0.14);
            border: 1px solid rgba(229, 193, 88, 0.3);
            padding: 4px 10px;
            border-radius: 999px;
            margin-bottom: 8px;
        }

        .lux-subcard {
            background: rgba(15, 23, 42, 0.74);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 18px 20px;
            margin-bottom: 12px;
        }

        .lux-subcard h4 {
            margin: 0 0 10px 0;
            font-size: 0.98rem;
            font-weight: 700;
            color: #f8fafc;
        }

        .rewrite-before {
            background: rgba(244, 63, 94, 0.08);
            border-left: 3px solid #fb7185;
            padding: 12px 14px;
            border-radius: 0 10px 10px 0;
            margin-bottom: 10px;
            color: #e2e8f0;
        }

        .rewrite-why {
            font-size: 0.86rem;
            color: #94a3b8;
            margin-top: 6px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_models(api_key: str) -> list:
    """Ask Groq which models are currently available for this API key."""
    try:
        client = Groq(api_key=api_key)
        ids = [m.id for m in client.models.list().data]
        ids = [i for i in ids if not any(w in i.lower() for w in SKIP_WORDS)]
        ids.sort(key=lambda i: (i not in FALLBACK_MODELS, i))
        return ids or FALLBACK_MODELS
    except Exception:
        return FALLBACK_MODELS


def get_api_key() -> str:
    """Look for the key in Streamlit secrets, env vars, then the sidebar."""
    try:
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    env_key = os.getenv("GROQ_API_KEY")
    if env_key:
        return env_key
    return st.sidebar.text_input(
        "Groq API Key",
        type="password",
        placeholder="gsk_...",
        help="Get a free key at https://console.groq.com/keys",
    )


def extract_text(uploaded_file) -> str:
    """Extract text from PDF, DOCX or TXT uploads."""
    name = uploaded_file.name.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(uploaded_file)
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if name.endswith(".docx"):
        document = docx.Document(uploaded_file)
        return "\n".join(p.text for p in document.paragraphs)
    if name.endswith(".txt"):
        return uploaded_file.read().decode("utf-8", errors="ignore")
    return ""


def as_list(value) -> list:
    if not value:
        return []
    return value if isinstance(value, list) else [value]


def g(item, key, default=""):
    """Safely read a key from a dict (models sometimes return plain strings)."""
    if isinstance(item, dict):
        return item.get(key, default) or default
    return default


def prio(item) -> str:
    return str(g(item, "priority", "medium")).strip().lower()


def sort_by_priority(items: list) -> list:
    return sorted(items, key=lambda i: PRIORITY_ORDER.get(prio(i), 1))


def score_icon(score: int) -> str:
    if score >= 75:
        return "🟢"
    if score >= 50:
        return "🟠"
    return "🔴"


# ----------------------------------------------------------------------------
# Prompt
# ----------------------------------------------------------------------------
SYSTEM_PROMPT = """You are an expert ATS (Applicant Tracking System) analyst and a
senior recruiter coaching a job seeker. Compare the resume with the job
description and give a strict, honest, highly specific and actionable report.
Quote or reference real things from the resume and the job description. Avoid
generic advice.

Respond ONLY with one valid JSON object using exactly this schema:
{
  "ats_score": <integer 0-100>,
  "potential_score": <integer, realistic score if ALL high/medium fixes are applied, max 95>,
  "verdict": "<Poor | Fair | Good | Excellent>",
  "summary": "<3-4 sentence overall verdict: where the candidate stands and the biggest reason for the score>",
  "score_breakdown": {
    "keyword_match": {"score": <0-100>, "reason": "<1 sentence why>"},
    "skills_match": {"score": <0-100>, "reason": "<1 sentence why>"},
    "experience_relevance": {"score": <0-100>, "reason": "<1 sentence why>"},
    "formatting_readability": {"score": <0-100>, "reason": "<1 sentence why>"}
  },
  "requirements_check": [
    {"requirement": "<one requirement/responsibility from the JD>",
     "status": "<Met | Partial | Missing>",
     "evidence": "<where the resume shows it, or what is lacking>"}
  ],
  "matched_keywords": ["<keyword present in both>"],
  "missing_keywords": [
    {"keyword": "<JD keyword absent from resume>",
     "priority": "<High | Medium | Low>",
     "category": "<Hard skill | Tool/Technology | Soft skill | Certification | Responsibility | Domain>",
     "why_it_matters": "<why ATS/recruiter cares>",
     "where_to_add": "<resume section, e.g. Skills, Experience, Projects, Summary>",
     "how_to_add": "<a concrete, truthful way to include it, with a short example line>"}
  ],
  "skills_gap": [
    {"skill": "<skill the JD wants that the candidate lacks or is weak in>",
     "importance": "<High | Medium | Low>",
     "gap_type": "<Missing | Weak evidence>",
     "how_to_bridge": "<how to learn or prove it: mini project, course, certification, or reword existing experience>",
     "time_estimate": "<e.g. 1 week, 1 month>"}
  ],
  "section_feedback": {
    "summary_section": "<feedback on the summary/objective>",
    "skills_section": "<feedback>",
    "experience_section": "<feedback>",
    "projects_section": "<feedback>",
    "education_section": "<feedback>"
  },
  "formatting_issues": ["<ATS-readability problem found, e.g. missing sections, no dates, tables, long paragraphs>"],
  "strengths": ["<specific strength>"],
  "improvements": [
    {"priority": "<High | Medium | Low>",
     "area": "<section or topic>",
     "issue": "<what is wrong>",
     "fix": "<specific action to take>",
     "estimated_score_gain": <integer points, 1-10>}
  ],
  "rewrite_suggestions": [
    {"original": "<weak line from the resume>",
     "improved": "<stronger, quantified, keyword-rich version>",
     "why": "<what changed and why it scores better>"}
  ],
  "action_plan": {
    "quick_wins_today": ["<step that takes under 1 hour>"],
    "this_week": ["<step>"],
    "long_term": ["<step for skills/projects/certifications>"]
  },
  "ats_tips": ["<practical tip to pass ATS for this specific job>"]
}

Rules:
- Be realistic; never inflate the score.
- requirements_check must cover 8-12 key requirements from the JD.
- missing_keywords must come only from the job description. Give 8-15 items.
- Give 6-10 improvements, 4-6 rewrite suggestions, 3-6 skills_gap items.
- Never suggest inventing experience. If the candidate lacks something, tell them
  to add it only if true, or to learn/build it first (how_to_bridge).
- Make estimated_score_gain values consistent with potential_score."""


def analyze_resume(api_key: str, model: str, resume: str, jd: str) -> dict:
    client = Groq(api_key=api_key)
    user_prompt = f"JOB DESCRIPTION:\n{jd[:MAX_CHARS]}\n\nRESUME:\n{resume[:MAX_CHARS]}"
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.2,
            max_tokens=7000,
            response_format={"type": "json_object"},
        )
    except Exception:
        # some models don't support JSON mode, retry without it
        response = client.chat.completions.create(
            model=model, messages=messages, temperature=0.2, max_tokens=7000
        )
    content = response.choices[0].message.content or ""
    start, end = content.find("{"), content.rfind("}")
    return json.loads(content[start : end + 1])


# ----------------------------------------------------------------------------
# Initialize CSS
# ----------------------------------------------------------------------------
inject_luxury_css()

# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
st.sidebar.markdown("### ✦ ATS Studio Controls")
api_key = get_api_key()
available_models = fetch_models(api_key) if api_key else FALLBACK_MODELS
model_id = st.sidebar.selectbox("Inference Model", available_models)
st.sidebar.markdown("---")
st.sidebar.caption(
    "🔒 Privacy assured: Your resume is transmitted securely to Groq's API for real-time analysis and is never stored by this app."
)

# ----------------------------------------------------------------------------
# Main UI
# ----------------------------------------------------------------------------
st.markdown(
    """
    <div class="lux-hero">
        <div class="lux-kicker">✦ Precision Career Intelligence</div>
        <h1 class="lux-title">AI Resume Assistant</h1>
        <p class="lux-subtitle">
            Benchmark your resume against any job description with an <strong>ATS match score</strong>,
            line-by-line <strong>requirement &amp; keyword diagnostics</strong>, executive <strong>bullet rewrites</strong>,
            and a structured <strong>roadmap to raise your score</strong>.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

col_left, col_right = st.columns(2, gap="large")
with col_left:
    st.markdown(
        """
        <div class="lux-panel">
            <div class="lux-panel-header">
                <h3 class="lux-panel-title">Your Resume</h3>
                <span class="lux-step-pill">Step 01 · Profile</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    uploaded = st.file_uploader("Upload PDF, DOCX or TXT", type=["pdf", "docx", "txt"])
    pasted = st.text_area(
        "...or paste your resume text",
        height=200,
        placeholder="Paste your experience, skills, projects, and education here...",
    )

with col_right:
    st.markdown(
        """
        <div class="lux-panel">
            <div class="lux-panel-header">
                <h3 class="lux-panel-title">Target Job Description</h3>
                <span class="lux-step-pill">Step 02 · Role Brief</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    job_description = st.text_area(
        "Paste the full job description",
        height=320,
        placeholder="Paste responsibilities, required skills, qualifications, and preferred stack...",
    )

resume_text = ""
if uploaded is not None:
    try:
        resume_text = extract_text(uploaded)
    except Exception as e:
        st.error(f"Could not read the file: {e}")
if not resume_text.strip():
    resume_text = pasted

st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)

if st.button("✦ Analyze Resume & Generate Report", type="primary", use_container_width=True):
    if not api_key:
        st.error("Please add your Groq API key in the sidebar.")
    elif not resume_text.strip():
        st.error("Please upload or paste your resume.")
    elif not job_description.strip():
        st.error("Please paste the job description.")
    else:
        with st.spinner("Running deep ATS & recruiter evaluation... this can take 20-40 seconds"):
            try:
                st.session_state["result"] = analyze_resume(
                    api_key, model_id, resume_text, job_description
                )
            except json.JSONDecodeError:
                st.error("The model returned an incomplete response. Please try again.")
            except Exception as e:
                st.error(f"Something went wrong: {e}")

# ----------------------------------------------------------------------------
# Results
# ----------------------------------------------------------------------------
result = st.session_state.get("result")
if result:
    st.markdown("---")
    score = int(result.get("ats_score", 0) or 0)
    potential = int(result.get("potential_score", score) or score)

    tabs = st.tabs(
        [
            "📊 Overview",
            "✅ Requirements Check",
            "🔑 Keywords",
            "🧠 Skills Gap",
            "🛠️ Improvements",
            "✍️ Rewrites",
            "🚀 Action Plan",
        ]
    )

    # ---- Overview ----------------------------------------------------------
    with tabs[0]:
        c1, c2, c3 = st.columns([1, 1, 2], gap="medium")
        c1.metric("Current ATS Score", f"{score_icon(score)} {score}/100")
        c2.metric(
            "Potential after fixes",
            f"{potential}/100",
            delta=f"+{max(potential - score, 0)} points",
        )
        with c3:
            st.markdown(
                f"""
                <div class="verdict-card">
                    <span class="verdict-tag">Verdict · {result.get('verdict', 'Evaluation')}</span>
                    <div style="color: #e2e8f0; line-height: 1.6; font-size: 0.96rem;">
                        {result.get('summary', '')}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
        st.progress(min(max(score, 0), 100) / 100)

        st.markdown("#### Score Breakdown")
        breakdown = result.get("score_breakdown", {}) or {}
        cols = st.columns(max(len(breakdown), 1), gap="medium")
        for col, (key, val) in zip(cols, breakdown.items()):
            s = val.get("score", 0) if isinstance(val, dict) else val
            col.metric(key.replace("_", " ").title(), f"{s}%")
            if isinstance(val, dict) and val.get("reason"):
                col.caption(val["reason"])

        st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
        left, right = st.columns(2, gap="large")
        with left:
            st.markdown('<div class="lux-subcard"><h4>💪 Key Strengths</h4>', unsafe_allow_html=True)
            for s in as_list(result.get("strengths")):
                st.markdown(f"- {s}")
            st.markdown("</div>", unsafe_allow_html=True)

        with right:
            st.markdown(
                '<div class="lux-subcard"><h4>⚠️ Formatting &amp; ATS Readability</h4>',
                unsafe_allow_html=True,
            )
            issues = as_list(result.get("formatting_issues"))
            if issues:
                for s in issues:
                    st.markdown(f"- {s}")
            else:
                st.write("No major formatting issues found.")
            st.markdown("</div>", unsafe_allow_html=True)

        sections = result.get("section_feedback", {}) or {}
        if sections:
            st.markdown("#### 📑 Section-by-Section Feedback")
            for key, text in sections.items():
                if text:
                    with st.expander(key.replace("_", " ").title()):
                        st.write(text)

    # ---- Requirements check ------------------------------------------------
    with tabs[1]:
        st.markdown("Each key requirement from the job description, checked against your resume.")
        reqs = as_list(result.get("requirements_check"))
        met = sum(1 for r in reqs if str(g(r, "status")).lower() == "met")
        if reqs:
            st.progress(met / len(reqs), text=f"{met} of {len(reqs)} requirements fully met")
        for r in reqs:
            status = str(g(r, "status", "Missing")).strip()
            icon = STATUS_ICON.get(status.lower(), "❔")
            with st.expander(f"{icon} {g(r, 'requirement', str(r))}  —  {status}"):
                st.write(g(r, "evidence", ""))

    # ---- Keywords ----------------------------------------------------------
    with tabs[2]:
        k1, k2 = st.columns([1, 2], gap="large")
        with k1:
            st.markdown('<div class="lux-subcard"><h4>✅ Matched Keywords</h4>', unsafe_allow_html=True)
            matched = as_list(result.get("matched_keywords"))
            if matched:
                pills_html = "".join(f'<span class="kw-pill-ok">{k}</span>' for k in matched)
                st.markdown(f'<div class="kw-cloud">{pills_html}</div>', unsafe_allow_html=True)
            else:
                st.write("None found.")
            st.markdown("</div>", unsafe_allow_html=True)

        with k2:
            st.markdown("#### ❌ Missing Keywords to Target")
            missing = sort_by_priority(as_list(result.get("missing_keywords")))
            if not missing:
                st.write("Nothing missing 🎉")
            for m in missing:
                label = g(m, "keyword", str(m))
                icon = PRIORITY_ICON.get(prio(m), "🟠")
                with st.expander(f"{icon} {label}  ·  {g(m, 'category', '')}"):
                    if g(m, "why_it_matters"):
                        st.markdown(f"**Why it matters:** {g(m, 'why_it_matters')}")
                    if g(m, "where_to_add"):
                        st.markdown(f"**Where to add:** {g(m, 'where_to_add')}")
                    if g(m, "how_to_add"):
                        st.markdown(f"**How to add:** {g(m, 'how_to_add')}")
        st.caption("🔴 High priority   🟠 Medium   🟡 Low. Only add keywords for skills you truly have.")

    # ---- Skills gap --------------------------------------------------------
    with tabs[3]:
        st.markdown("Skills the job wants that your resume is missing or does not prove well.")
        gaps = sort_by_priority(
            [
                dict(x, priority=g(x, "importance", "medium")) if isinstance(x, dict) else x
                for x in as_list(result.get("skills_gap"))
            ]
        )
        if not gaps:
            st.write("No major skill gaps found 🎉")
        for gap in gaps:
            icon = PRIORITY_ICON.get(prio(gap), "🟠")
            with st.expander(f"{icon} {g(gap, 'skill', str(gap))}  ·  {g(gap, 'gap_type', '')}"):
                st.markdown(f"**How to bridge this gap:** {g(gap, 'how_to_bridge')}")
                if g(gap, "time_estimate"):
                    st.markdown(f"**Estimated time:** {g(gap, 'time_estimate')}")

    # ---- Improvements ------------------------------------------------------
    with tabs[4]:
        improvements = sort_by_priority(as_list(result.get("improvements")))
        for i, item in enumerate(improvements, start=1):
            icon = PRIORITY_ICON.get(prio(item), "🟠")
            gain = g(item, "estimated_score_gain", "")
            gain_txt = f"  ·  ~+{gain} pts" if gain else ""
            with st.expander(f"{icon} {i}. {g(item, 'area', 'General')}{gain_txt}"):
                st.markdown(f"**Issue:** {g(item, 'issue')}")
                st.markdown(f"**Fix:** {g(item, 'fix')}")

    # ---- Rewrites ----------------------------------------------------------
    with tabs[5]:
        for item in as_list(result.get("rewrite_suggestions")):
            st.markdown(
                f'<div class="rewrite-before"><strong>Before:</strong> {g(item, "original")}</div>',
                unsafe_allow_html=True,
            )
            st.success(f"**After:** {g(item, 'improved')}")
            if g(item, "why"):
                st.markdown(
                    f'<div class="rewrite-why"><strong>Why it works:</strong> {g(item, "why")}</div>',
                    unsafe_allow_html=True,
                )
            st.markdown("---")
        st.caption("Replace the numbers/details in the rewrites with your own real data.")

    # ---- Action plan -------------------------------------------------------
    with tabs[6]:
        plan = result.get("action_plan", {}) or {}
        st.markdown(f"### Your path from **{score}** to **~{potential}**")
        p1, p2, p3 = st.columns(3, gap="medium")
        for col, title, key in [
            (p1, "⚡ Quick wins (today)", "quick_wins_today"),
            (p2, "📅 This week", "this_week"),
            (p3, "🎯 Long term", "long_term"),
        ]:
            with col:
                st.markdown('<div class="lux-subcard">', unsafe_allow_html=True)
                st.markdown(f"#### {title}")
                for step in as_list(plan.get(key)):
                    st.checkbox(str(step), key=f"{key}-{step}")
                st.markdown("</div>", unsafe_allow_html=True)

        tips = as_list(result.get("ats_tips"))
        if tips:
            st.markdown("### 💡 Tips to increase your ATS score")
            for t in tips:
                st.markdown(f"- {t}")

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
    st.download_button(
        "⬇️ Download full report (JSON)",
        data=json.dumps(result, indent=2),
        file_name="resume_analysis.json",
        mime="application/json",
    )
