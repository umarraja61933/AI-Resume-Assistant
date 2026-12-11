import json
import os

import streamlit as st
from groq import Groq
from pypdf import PdfReader
import docx

# ----------------------------------------------------------------------------
# Page config
# ----------------------------------------------------------------------------
st.set_page_config(page_title="AI Resume Assistant", page_icon="📄", layout="wide")

# Fallback list, used only if the live model list can't be fetched.
FALLBACK_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
SKIP_WORDS = ("whisper", "guard", "tts", "orpheus", "playai", "compound", "embed")

MAX_CHARS = 12000
PRIORITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}
PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
STATUS_ICON = {"met": "✅", "partial": "🟡", "missing": "❌"}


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
    "Get your **ATS score**, see exactly **which requirements and skills you are "
    "missing**, and follow a **step-by-step plan** to raise your score."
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
        c1, c2, c3 = st.columns([1, 1, 2])
        c1.metric("Current ATS Score", f"{score_icon(score)} {score}/100")
        c2.metric(
            "Potential after fixes",
            f"{potential}/100",
            delta=f"+{max(potential - score, 0)} points",
        )
        with c3:
            st.markdown(f"**Verdict: {result.get('verdict', '')}**")
            st.write(result.get("summary", ""))
        st.progress(min(max(score, 0), 100) / 100)

        st.markdown("#### Score breakdown")
        breakdown = result.get("score_breakdown", {}) or {}
        cols = st.columns(max(len(breakdown), 1))
        for col, (key, val) in zip(cols, breakdown.items()):
            s = val.get("score", 0) if isinstance(val, dict) else val
            col.metric(key.replace("_", " ").title(), f"{s}%")
            if isinstance(val, dict) and val.get("reason"):
                col.caption(val["reason"])

        left, right = st.columns(2)
        with left:
            st.markdown("#### 💪 Strengths")
            for s in as_list(result.get("strengths")):
                st.markdown(f"- {s}")
        with right:
            st.markdown("#### ⚠️ Formatting / ATS-readability issues")
            issues = as_list(result.get("formatting_issues"))
            if issues:
                for s in issues:
                    st.markdown(f"- {s}")
            else:
                st.write("No major formatting issues found.")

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
        k1, k2 = st.columns([1, 2])
        with k1:
            st.markdown("#### ✅ Already in your resume")
            matched = as_list(result.get("matched_keywords"))
            st.write(", ".join(f"`{k}`" for k in matched) if matched else "None found.")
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
            [dict(x, priority=g(x, "importance", "medium")) if isinstance(x, dict) else x
             for x in as_list(result.get("skills_gap"))]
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
            st.markdown(f"**Before:** {g(item, 'original')}")
            st.success(f"**After:** {g(item, 'improved')}")
            if g(item, "why"):
                st.caption(f"Why: {g(item, 'why')}")
            st.markdown("---")
        st.caption("Replace the numbers/details in the rewrites with your own real data.")

    # ---- Action plan -------------------------------------------------------
    with tabs[6]:
        plan = result.get("action_plan", {}) or {}
        st.markdown(f"### Your path from **{score}** to **~{potential}**")
        p1, p2, p3 = st.columns(3)
        for col, title, key in [
            (p1, "⚡ Quick wins (today)", "quick_wins_today"),
            (p2, "📅 This week", "this_week"),
            (p3, "🎯 Long term", "long_term"),
        ]:
            with col:
                st.markdown(f"#### {title}")
                for step in as_list(plan.get(key)):
                    st.checkbox(str(step), key=f"{key}-{step}")

        tips = as_list(result.get("ats_tips"))
        if tips:
            st.markdown("### 💡 Tips to increase your ATS score")
            for t in tips:
                st.markdown(f"- {t}")

    st.download_button(
        "⬇️ Download full report (JSON)",
        data=json.dumps(result, indent=2),
        file_name="resume_analysis.json",
        mime="application/json",
    )
