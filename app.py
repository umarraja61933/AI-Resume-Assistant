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
    page_title="AI Resume Assistant · Prism Studio",
    page_icon="✨",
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
# Vibrant Animated Luxury Styling
# ----------------------------------------------------------------------------
def inject_vibrant_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap');

        :root {
            --pink: #E22F80;
            --violet: #8140DC;
            --amber: #FF9E20;
            --cyan: #00B8D9;
            --emerald: #00A86B;
            --ink: #17132A;
            --muted: #5A5373;
            --card-bg: rgba(255, 255, 255, 0.86);
            --card-border: rgba(129, 64, 220, 0.16);
        }

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: var(--ink);
        }

        code, pre, .mono-pill {
            font-family: 'JetBrains Mono', monospace !important;
        }

        /* Animated Radiant Background */
        @keyframes bgShift {
            0% { background-position: 0% 50%; }
            50% { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
        }

        @keyframes floatGlow {
            0%, 100% { transform: translateY(0px) scale(1); }
            50% { transform: translateY(-10px) scale(1.04); }
        }

        @keyframes shimmerSweep {
            0% { transform: translateX(-140%) rotate(18deg); }
            100% { transform: translateX(260%) rotate(18deg); }
        }

        @keyframes pulseSparkle {
            0%, 100% { box-shadow: 0 10px 28px rgba(226, 47, 128, 0.28), 0 0 0 0 rgba(255, 158, 32, 0.35); }
            50% { box-shadow: 0 14px 36px rgba(129, 64, 220, 0.38), 0 0 0 7px rgba(255, 158, 32, 0); }
        }

        .stApp {
            background: linear-gradient(
                125deg,
                #fff5fa 0%,
                #f4efff 26%,
                #fff8eb 52%,
                #eefbff 78%,
                #fff3f9 100%
            );
            background-size: 260% 260%;
            animation: bgShift 16s ease infinite;
        }

        /* Sidebar Vibrant Glass */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #ffffff 0%, #faf5ff 55%, #fff7ec 100%) !important;
            border-right: 1px solid rgba(129, 64, 220, 0.16) !important;
        }

        [data-testid="stSidebar"] * {
            color: var(--ink) !important;
        }

        /* Hero Banner */
        .prism-hero {
            position: relative;
            overflow: hidden;
            background: linear-gradient(125deg, #ffffff 0%, #fff0f7 45%, #f5eeff 78%, #fff6e6 100%);
            border: 1.5px solid rgba(226, 47, 128, 0.22);
            border-radius: 26px;
            padding: 32px 36px;
            margin-bottom: 22px;
            box-shadow:
                0 20px 50px rgba(129, 64, 220, 0.12),
                0 6px 18px rgba(226, 47, 128, 0.08),
                inset 0 1px 0 rgba(255, 255, 255, 0.95);
            animation: floatGlow 7s ease-in-out infinite;
        }

        .prism-hero::before {
            content: "";
            position: absolute;
            top: -50%;
            left: -40%;
            width: 45%;
            height: 220%;
            background: linear-gradient(
                90deg,
                transparent,
                rgba(255, 255, 255, 0.65),
                rgba(255, 158, 32, 0.22),
                transparent
            );
            animation: shimmerSweep 5.5s ease-in-out infinite;
            pointer-events: none;
        }

        .prism-badge {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-size: 11.5px;
            font-weight: 800;
            letter-spacing: 0.11em;
            text-transform: uppercase;
            padding: 6px 14px;
            border-radius: 999px;
            background: linear-gradient(90deg, rgba(226, 47, 128, 0.14), rgba(129, 64, 220, 0.14), rgba(255, 158, 32, 0.16));
            color: #9d1756;
            border: 1px solid rgba(226, 47, 128, 0.3);
            margin-bottom: 12px;
        }

        .prism-title {
            font-size: clamp(1.9rem, 3.2vw, 2.7rem);
            font-weight: 800;
            letter-spacing: -0.03em;
            line-height: 1.12;
            margin: 0 0 10px 0;
            background: linear-gradient(105deg, #E22F80 0%, #8140DC 52%, #FF9E20 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .prism-subtitle {
            color: #3f3859;
            font-size: 1.02rem;
            line-height: 1.6;
            max-width: 820px;
            margin: 0;
        }

        /* Step / Section Cards */
        .prism-card {
            background: var(--card-bg);
            backdrop-filter: blur(12px);
            border: 1.5px solid var(--card-border);
            border-radius: 20px;
            padding: 18px 22px 10px 22px;
            margin-bottom: 14px;
            box-shadow: 0 12px 32px rgba(129, 64, 220, 0.08);
            transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
        }

        .prism-card:hover {
            transform: translateY(-2px);
            border-color: rgba(226, 47, 128, 0.35);
            box-shadow: 0 18px 38px rgba(226, 47, 128, 0.13);
        }

        .prism-card-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 8px;
        }

        .prism-card-title {
            margin: 0;
            font-size: 1.08rem;
            font-weight: 800;
            color: var(--ink);
        }

        .prism-pill-pink {
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #ffffff;
            background: linear-gradient(90deg, #E22F80, #8140DC);
            padding: 4px 12px;
            border-radius: 999px;
            box-shadow: 0 4px 12px rgba(226, 47, 128, 0.25);
        }

        .prism-pill-amber {
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #ffffff;
            background: linear-gradient(90deg, #8140DC, #FF9E20);
            padding: 4px 12px;
            border-radius: 999px;
            box-shadow: 0 4px 12px rgba(255, 158, 32, 0.25);
        }

        /* Inputs & File Uploader */
        .stTextArea textarea {
            background-color: #ffffff !important;
            border: 1.5px solid rgba(129, 64, 220, 0.22) !important;
            border-radius: 15px !important;
            color: #17132A !important;
            font-size: 0.95rem !important;
            line-height: 1.55 !important;
            transition: all 0.2s ease !important;
        }

        .stTextArea textarea:focus {
            border-color: #E22F80 !important;
            box-shadow: 0 0 0 4px rgba(226, 47, 128, 0.14) !important;
        }

        [data-testid="stFileUploaderDropzone"] {
            background: linear-gradient(135deg, rgba(255, 240, 248, 0.85), rgba(245, 238, 255, 0.85)) !important;
            border: 2px dashed rgba(226, 47, 128, 0.42) !important;
            border-radius: 16px !important;
            transition: all 0.2s ease !important;
        }

        [data-testid="stFileUploaderDropzone"]:hover {
            border-color: #8140DC !important;
            transform: scale(1.005);
        }

        /* Vibrant Primary CTA Button */
        .stButton > button[kind="primary"] {
            background: linear-gradient(105deg, #E22F80 0%, #8140DC 52%, #FF9E20 100%) !important;
            background-size: 200% 200% !important;
            color: #ffffff !important;
            font-weight: 800 !important;
            font-size: 1.04rem !important;
            letter-spacing: 0.02em !important;
            border: none !important;
            border-radius: 16px !important;
            padding: 14px 26px !important;
            animation: bgShift 6s ease infinite, pulseSparkle 3s ease-in-out infinite !important;
            transition: transform 0.2s ease, filter 0.2s ease !important;
        }

        .stButton > button[kind="primary"]:hover {
            transform: translateY(-2px) scale(1.01) !important;
            filter: brightness(1.06) !important;
        }

        /* Download Button */
        .stDownloadButton > button {
            background: linear-gradient(120deg, #ffffff, #fff4fa) !important;
            color: #8140DC !important;
            border: 1.5px solid rgba(129, 64, 220, 0.35) !important;
            border-radius: 14px !important;
            font-weight: 700 !important;
            padding: 10px 20px !important;
            box-shadow: 0 8px 20px rgba(129, 64, 220, 0.1) !important;
            transition: all 0.2s ease !important;
        }

        .stDownloadButton > button:hover {
            transform: translateY(-1px) !important;
            border-color: #E22F80 !important;
            color: #E22F80 !important;
        }

        /* Tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            background: rgba(255, 255, 255, 0.78);
            backdrop-filter: blur(10px);
            padding: 8px;
            border-radius: 18px;
            border: 1.5px solid rgba(129, 64, 220, 0.16);
            box-shadow: 0 8px 24px rgba(129, 64, 220, 0.07);
            overflow-x: auto;
        }

        .stTabs [data-baseweb="tab"] {
            height: 42px;
            border-radius: 12px;
            padding: 0 16px;
            font-weight: 700;
            font-size: 0.88rem;
            color: #4b4368;
            background: transparent;
            transition: all 0.2s ease;
            white-space: nowrap;
        }

        .stTabs [data-baseweb="tab"]:hover {
            color: #E22F80;
            background: rgba(226, 47, 128, 0.08);
        }

        .stTabs [aria-selected="true"] {
            background: linear-gradient(105deg, #E22F80, #8140DC) !important;
            color: #ffffff !important;
            box-shadow: 0 6px 18px rgba(226, 47, 128, 0.28) !important;
        }

        .stTabs [data-baseweb="tab-highlight"] {
            display: none !important;
        }

        /* Metric Cards */
        [data-testid="stMetric"] {
            background: rgba(255, 255, 255, 0.88) !important;
            backdrop-filter: blur(10px);
            border: 1.5px solid rgba(129, 64, 220, 0.16) !important;
            border-radius: 18px !important;
            padding: 16px 18px !important;
            box-shadow: 0 10px 26px rgba(129, 64, 220, 0.08) !important;
            transition: transform 0.2s ease, border-color 0.2s ease !important;
        }

        [data-testid="stMetric"]:hover {
            transform: translateY(-2px);
            border-color: rgba(255, 158, 32, 0.5) !important;
        }

        [data-testid="stMetricLabel"] {
            color: #655c82 !important;
            font-weight: 700 !important;
            font-size: 0.78rem !important;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }

        [data-testid="stMetricValue"] {
            background: linear-gradient(105deg, #17132A, #8140DC);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            font-weight: 800 !important;
        }

        /* Expanders */
        [data-testid="stExpander"] {
            background: rgba(255, 255, 255, 0.86) !important;
            border: 1.5px solid rgba(129, 64, 220, 0.15) !important;
            border-radius: 16px !important;
            margin-bottom: 10px;
            box-shadow: 0 6px 18px rgba(129, 64, 220, 0.05);
            transition: border-color 0.2s ease, transform 0.2s ease;
        }

        [data-testid="stExpander"]:hover {
            border-color: rgba(226, 47, 128, 0.35) !important;
        }

        [data-testid="stExpander"] summary {
            font-weight: 700;
            color: #17132A;
        }

        /* Verdict & Subcards */
        .verdict-box {
            background: linear-gradient(135deg, rgba(255, 255, 255, 0.92), rgba(255, 243, 249, 0.92));
            border: 1.5px solid rgba(226, 47, 128, 0.25);
            border-radius: 18px;
            padding: 18px 20px;
            box-shadow: 0 12px 28px rgba(226, 47, 128, 0.09);
        }

        .verdict-badge {
            display: inline-block;
            font-size: 0.76rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #ffffff;
            background: linear-gradient(90deg, #E22F80, #FF9E20);
            padding: 4px 12px;
            border-radius: 999px;
            margin-bottom: 8px;
        }

        .soft-box {
            background: rgba(255, 255, 255, 0.85);
            backdrop-filter: blur(10px);
            border: 1.5px solid rgba(129, 64, 220, 0.16);
            border-radius: 18px;
            padding: 18px 20px;
            margin-bottom: 12px;
            box-shadow: 0 10px 24px rgba(129, 64, 220, 0.06);
        }

        .soft-box h4 {
            margin: 0 0 10px 0;
            font-weight: 800;
            color: #17132A;
        }

        .kw-wrap {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 8px;
        }

        .kw-chip {
            background: linear-gradient(120deg, rgba(226, 47, 128, 0.12), rgba(129, 64, 220, 0.14));
            color: #5b21b6;
            border: 1px solid rgba(129, 64, 220, 0.28);
            padding: 5px 11px;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
            font-family: 'JetBrains Mono', monospace;
            transition: transform 0.15s ease;
        }

        .kw-chip:hover {
            transform: translateY(-1px);
        }

        .before-box {
            background: rgba(226, 47, 128, 0.08);
            border-left: 4px solid #E22F80;
            padding: 12px 14px;
            border-radius: 0 12px 12px 0;
            margin-bottom: 10px;
            color: #17132A;
        }

        .why-note {
            font-size: 0.88rem;
            color: #5A5373;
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
inject_vibrant_css()

# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
st.sidebar.markdown("### ✨ Prism Studio Controls")
api_key = get_api_key()
available_models = fetch_models(api_key) if api_key else FALLBACK_MODELS
model_id = st.sidebar.selectbox("Inference Model", available_models)
st.sidebar.markdown("---")
st.sidebar.caption(
    "🔒 Your resume is sent to Groq's API for analysis and is not stored by this app."
)

# ----------------------------------------------------------------------------
# Main UI
# ----------------------------------------------------------------------------
st.markdown(
    """
    <div class="prism-hero">
        <div class="prism-badge">✨ Vibrant ATS &amp; Career Intelligence</div>
        <h1 class="prism-title">AI Resume Assistant</h1>
        <p class="prism-subtitle">
            Get your <strong>ATS score</strong>, see exactly <strong>which requirements and skills you are
            missing</strong>, get <strong>impactful bullet rewrites</strong>, and follow a
            <strong>step-by-step plan</strong> to raise your score.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

col_left, col_right = st.columns(2, gap="large")
with col_left:
    st.markdown(
        """
        <div class="prism-card">
            <div class="prism-card-top">
                <h3 class="prism-card-title">1. Your Resume</h3>
                <span class="prism-pill-pink">Upload or Paste</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    uploaded = st.file_uploader("Upload PDF, DOCX or TXT", type=["pdf", "docx", "txt"])
    pasted = st.text_area("...or paste your resume text", height=200)

with col_right:
    st.markdown(
        """
        <div class="prism-card">
            <div class="prism-card-top">
                <h3 class="prism-card-title">2. Job Description</h3>
                <span class="prism-pill-amber">Target Role</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    job_description = st.text_area(
        "Paste the full job description", height=320, placeholder="Paste here..."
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

if st.button("🚀 Analyze Resume", type="primary", use_container_width=True):
    if not api_key:
        st.error("Please add your Groq API key in the sidebar.")
    elif not resume_text.strip():
        st.error("Please upload or paste your resume.")
    elif not job_description.strip():
        st.error("Please paste the job description.")
    else:
        with st.spinner("Analyzing your resume in depth... this can take 20-40 seconds"):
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
                <div class="verdict-box">
                    <span class="verdict-badge">Verdict: {result.get('verdict', '')}</span>
                    <div style="color: #262040; line-height: 1.58; font-size: 0.96rem;">
                        {result.get('summary', '')}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
        st.progress(min(max(score, 0), 100) / 100)

        st.markdown("#### Score breakdown")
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
            st.markdown('<div class="soft-box"><h4>💪 Strengths</h4>', unsafe_allow_html=True)
            for s in as_list(result.get("strengths")):
                st.markdown(f"- {s}")
            st.markdown("</div>", unsafe_allow_html=True)

        with right:
            st.markdown(
                '<div class="soft-box"><h4>⚠️ Formatting / ATS-readability issues</h4>',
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
            st.markdown("#### 📑 Section-by-section feedback")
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
            st.markdown('<div class="soft-box"><h4>✅ Already in your resume</h4>', unsafe_allow_html=True)
            matched = as_list(result.get("matched_keywords"))
            if matched:
                chips = "".join(f'<span class="kw-chip">{k}</span>' for k in matched)
                st.markdown(f'<div class="kw-wrap">{chips}</div>', unsafe_allow_html=True)
            else:
                st.write("None found.")
            st.markdown("</div>", unsafe_allow_html=True)

        with k2:
            st.markdown("#### ❌ Missing keywords: add these")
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
                f'<div class="before-box"><strong>Before:</strong> {g(item, "original")}</div>',
                unsafe_allow_html=True,
            )
            st.success(f"**After:** {g(item, 'improved')}")
            if g(item, "why"):
                st.markdown(
                    f'<div class="why-note"><strong>Why:</strong> {g(item, "why")}</div>',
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
                st.markdown('<div class="soft-box">', unsafe_allow_html=True)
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
