import json
import os

import streamlit as st
from groq import Groq
from pypdf import PdfReader
import docx

# ----------------------------------------------------------------------------
# Page config
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Resume Assistant",
    page_icon="📄",
    layout="wide",
)

# Fallback list, used only if the live model list can't be fetched.
FALLBACK_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]

# Model IDs containing these words are not chat/text models.
SKIP_WORDS = ("whisper", "guard", "tts", "orpheus", "playai", "compound", "embed")


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_models(api_key: str) -> list:
    """Ask Groq which models are currently available for this API key."""
    try:
        client = Groq(api_key=api_key)
        ids = [m.id for m in client.models.list().data]
        ids = [i for i in ids if not any(w in i.lower() for w in SKIP_WORDS)]
        # put the preferred models first
        ids.sort(key=lambda i: (i not in FALLBACK_MODELS, i))
        return ids or FALLBACK_MODELS
    except Exception:
        return FALLBACK_MODELS

MAX_CHARS = 12000  # keep prompts within a safe size


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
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


SYSTEM_PROMPT = """You are an expert ATS (Applicant Tracking System) analyst and
senior technical recruiter. You compare a resume against a job description and
return an honest, strict, useful evaluation.

Respond ONLY with a valid JSON object using exactly this schema:
{
  "ats_score": <integer 0-100>,
  "score_breakdown": {
    "keyword_match": <integer 0-100>,
    "skills_match": <integer 0-100>,
    "experience_relevance": <integer 0-100>,
    "formatting_readability": <integer 0-100>
  },
  "summary": "<2-3 sentence overall verdict>",
  "matched_keywords": ["<keyword found in both resume and JD>"],
  "missing_keywords": ["<important JD keyword missing from the resume>"],
  "strengths": ["<what the resume does well>"],
  "improvements": [
    {"area": "<section or topic>", "issue": "<what is wrong>", "fix": "<specific action>"}
  ],
  "rewrite_suggestions": [
    {"original": "<weak bullet from resume>", "improved": "<stronger, quantified, keyword-rich version>"}
  ]
}

Rules:
- Be realistic; do not inflate the score.
- missing_keywords must come from the job description (skills, tools, certifications, responsibilities).
- Give 5-10 improvements and 3-5 rewrite suggestions.
- Never invent experience the candidate does not have; suggest only truthful improvements."""


def analyze_resume(api_key: str, model: str, resume: str, jd: str) -> dict:
    client = Groq(api_key=api_key)
    user_prompt = (
        f"JOB DESCRIPTION:\n{jd[:MAX_CHARS]}\n\n"
        f"RESUME:\n{resume[:MAX_CHARS]}"
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.2,
            response_format={"type": "json_object"},
        )
    except Exception:
        # some models don't support JSON mode, retry without it
        response = client.chat.completions.create(
            model=model, messages=messages, temperature=0.2
        )
    content = response.choices[0].message.content or ""
    # keep only the JSON object in case the model added extra text
    start, end = content.find("{"), content.rfind("}")
    return json.loads(content[start : end + 1])


def score_color(score: int) -> str:
    if score >= 75:
        return "🟢"
    if score >= 50:
        return "🟠"
    return "🔴"


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
st.sidebar.title("⚙️ Settings")
api_key = get_api_key()
available_models = fetch_models(api_key) if api_key else FALLBACK_MODELS
model_id = st.sidebar.selectbox("Model", available_models)
st.sidebar.markdown("---")
st.sidebar.caption(
    "Your resume is sent to Groq's API for analysis and is not stored by this app."
)

# ----------------------------------------------------------------------------
# Main UI
# ----------------------------------------------------------------------------
st.title("📄 AI Resume Assistant")
st.write(
    "Check your **ATS score**, find **missing keywords**, and get "
    "**actionable improvements** tailored to a specific job description."
)

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("1. Your Resume")
    uploaded = st.file_uploader("Upload PDF, DOCX or TXT", type=["pdf", "docx", "txt"])
    pasted = st.text_area("...or paste your resume text", height=200)

with col_right:
    st.subheader("2. Job Description")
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

if st.button("🚀 Analyze Resume", type="primary", use_container_width=True):
    if not api_key:
        st.error("Please add your Groq API key in the sidebar.")
    elif not resume_text.strip():
        st.error("Please upload or paste your resume.")
    elif not job_description.strip():
        st.error("Please paste the job description.")
    else:
        with st.spinner("Analyzing your resume..."):
            try:
                st.session_state["result"] = analyze_resume(
                    api_key, model_id, resume_text, job_description
                )
            except json.JSONDecodeError:
                st.error("The model returned an invalid response. Please try again.")
            except Exception as e:
                st.error(f"Something went wrong: {e}")

# ----------------------------------------------------------------------------
# Results
# ----------------------------------------------------------------------------
result = st.session_state.get("result")
if result:
    st.markdown("---")
    score = int(result.get("ats_score", 0))

    top_left, top_right = st.columns([1, 2])
    with top_left:
        st.metric("ATS Score", f"{score_color(score)} {score}/100")
        st.progress(min(max(score, 0), 100) / 100)
    with top_right:
        st.markdown("**Summary**")
        st.write(result.get("summary", ""))

    breakdown = result.get("score_breakdown", {})
    if breakdown:
        cols = st.columns(len(breakdown))
        for col, (key, value) in zip(cols, breakdown.items()):
            col.metric(key.replace("_", " ").title(), f"{value}%")

    tab1, tab2, tab3, tab4 = st.tabs(
        ["🔑 Keywords", "🛠️ Improvements", "✍️ Rewrite Suggestions", "💪 Strengths"]
    )

    with tab1:
        k1, k2 = st.columns(2)
        with k1:
            st.markdown("#### ✅ Matched keywords")
            matched = result.get("matched_keywords", [])
            st.write(", ".join(f"`{k}`" for k in matched) if matched else "None found.")
        with k2:
            st.markdown("#### ❌ Missing keywords (add these!)")
            missing = result.get("missing_keywords", [])
            st.write(", ".join(f"`{k}`" for k in missing) if missing else "Nothing missing 🎉")

    with tab2:
        for i, item in enumerate(result.get("improvements", []), start=1):
            with st.expander(f"{i}. {item.get('area', 'General')}"):
                st.markdown(f"**Issue:** {item.get('issue', '')}")
                st.markdown(f"**Fix:** {item.get('fix', '')}")

    with tab3:
        for item in result.get("rewrite_suggestions", []):
            st.markdown(f"**Before:** {item.get('original', '')}")
            st.success(f"**After:** {item.get('improved', '')}")
            st.markdown("---")

    with tab4:
        for s in result.get("strengths", []):
            st.markdown(f"- {s}")

    st.download_button(
        "⬇️ Download report (JSON)",
        data=json.dumps(result, indent=2),
        file_name="resume_analysis.json",
        mime="application/json",
    )
