import os
import json
import re
from typing import Any

import streamlit as st

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None

st.set_page_config(page_title="InterviewIQ | AI Mock Interviewer", page_icon="🎯", layout="wide")

# ---------- Styling ----------
st.markdown("""
<style>
  .stApp { background: #f7f8fc; }
  .hero { padding: 1.35rem 1.6rem; border-radius: 18px; background: linear-gradient(120deg,#171b3a,#4b3b86); color: white; margin-bottom: 1rem; }
  .hero h1 { color: white; margin: 0; font-size: 2.15rem; }
  .hero p { color: #e4e5f5; margin: .35rem 0 0; }
  .metric-card { background: white; border: 1px solid #e7e9f2; padding: 1rem; border-radius: 14px; }
  .small-muted { color: #68708a; font-size: .9rem; }
  div[data-testid="stMetric"] { background: white; padding: 12px 16px; border: 1px solid #e7e9f2; border-radius: 12px; }
</style>
""", unsafe_allow_html=True)

ROLES = {
    "HR / Behavioral": [
        "Tell me about yourself.",
        "Describe a challenge you faced and how you handled it.",
        "What are your strengths, and what is one area you are improving?",
        "Tell me about a time you worked in a team.",
        "Why should we select you for this role?",
    ],
    "Python Developer": [
        "What is the difference between a list and a tuple in Python?",
        "Explain the difference between == and is.",
        "What are decorators, and when would you use them?",
        "How does exception handling work in Python?",
        "Explain a project you built using Python.",
    ],
    "Java Developer": [
        "Explain the four pillars of object-oriented programming.",
        "What is the difference between an interface and an abstract class?",
        "How does HashMap work at a high level?",
        "What is the difference between checked and unchecked exceptions?",
        "Explain a Java project you have worked on.",
    ],
    "AI / ML": [
        "What is the difference between supervised and unsupervised learning?",
        "Explain overfitting and how you can reduce it.",
        "What is the purpose of splitting data into training and test sets?",
        "Explain precision, recall and F1-score.",
        "Describe an AI or machine-learning project you have built.",
    ],
    "Data Structures & Algorithms": [
        "When would you use a hash map instead of an array?",
        "Explain the two-pointer technique with an example.",
        "What is the time complexity of binary search and why?",
        "How would you detect a cycle in a linked list?",
        "Explain the difference between a stack and a queue.",
    ],
}

DEFAULT_QUESTIONS = {
    "Easy": 5,
    "Medium": 7,
    "Hard": 8,
}


def get_client(api_key: str):
    if not api_key or genai is None:
        return None
    try:
        return genai.Client(api_key=api_key)
    except Exception:
        return None


def call_ai(client, prompt: str) -> str:
    """Call Gemini and return plain text. Errors are handled by caller."""
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.4),
    )
    return (response.text or "").strip()


def extract_json(text: str) -> dict[str, Any] | None:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if match:
            try:
                obj = json.loads(match.group(0))
                return obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def local_evaluation(answer: str) -> dict[str, Any]:
    """Transparent fallback rubric; not represented as an AI evaluation."""
    words = re.findall(r"\b[\w'-]+\b", answer)
    word_count = len(words)
    has_example = any(x in answer.lower() for x in ["for example", "for instance", "such as", "in my project"])
    has_structure = any(x in answer.lower() for x in ["first", "second", "finally", "because", "therefore"])
    length_score = min(10, round(word_count / 12))
    score = min(100, max(10, 35 + length_score * 4 + (15 if has_example else 0) + (10 if has_structure else 0)))
    feedback = []
    if word_count < 35:
        feedback.append("Add more detail: explain the situation, your action and the result.")
    elif word_count > 180:
        feedback.append("Make the answer more concise and keep the main point easy to follow.")
    else:
        feedback.append("The answer has a reasonable length. Keep the explanation focused.")
    if not has_example:
        feedback.append("Include a specific example to make your answer more convincing.")
    if not has_structure:
        feedback.append("Use a clear structure, such as Situation → Action → Result.")
    return {
        "score": score,
        "correctness": min(10, max(1, round(score / 10))),
        "clarity": min(10, max(1, round((length_score + 2) / 1.2))),
        "relevance": min(10, max(1, round(score / 11))),
        "strengths": ["You submitted an answer for review."],
        "improvements": feedback,
        "sample_answer": "Use a direct opening, explain 2–3 relevant points, give a concrete example, and finish with the outcome or lesson.",
        "mode": "Basic rule-based feedback (AI key not configured)",
    }


def evaluate_answer(client, role: str, question: str, answer: str) -> dict[str, Any]:
    if client is None:
        return local_evaluation(answer)
    prompt = f"""You are a fair interview coach. Evaluate this candidate's answer for a {role} interview.
Question: {question}
Candidate answer: {answer}
Return ONLY valid JSON with this exact shape:
{{"score":0,"correctness":0,"clarity":0,"relevance":0,"strengths":["..."],"improvements":["..."],"sample_answer":"..."}}
Scores correctness, clarity and relevance must be integers from 1 to 10. Overall score must be an integer from 0 to 100. Be constructive, specific, and do not claim to assess vocal confidence from typed text."""
    try:
        data = extract_json(call_ai(client, prompt))
        if data:
            data["mode"] = "Gemini AI evaluation"
            return data
    except Exception as exc:
        st.warning(f"AI evaluation was unavailable, so basic feedback is shown. Details: {exc}")
    return local_evaluation(answer)


def make_questions(client, role: str, level: str, count: int, resume_text: str) -> list[str]:
    if client is None:
        return ROLES.get(role, ROLES["HR / Behavioral"])[:count]
    prompt = f"""Create {count} distinct {level.lower()} interview questions for a {role} interview.
If candidate background is supplied, tailor some questions to it:
{resume_text[:5000] if resume_text else 'No candidate background supplied.'}
Return ONLY a JSON array of strings. Do not include answers or numbering."""
    try:
        raw = call_ai(client, prompt)
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
        questions = json.loads(cleaned)
        if isinstance(questions, list):
            return [str(q).strip() for q in questions if str(q).strip()][:count]
    except Exception:
        pass
    return ROLES.get(role, ROLES["HR / Behavioral"])[:count]


# ---------- Session state ----------
for key, value in {
    "questions": [], "answers": {}, "evaluations": {}, "current_index": 0,
    "interview_started": False, "interview_complete": False, "role": "HR / Behavioral",
}.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ---------- Header ----------
st.markdown("""
<div class="hero">
  <h1>🎯 InterviewIQ</h1>
  <p>Your personal AI mock interviewer — practise, get feedback, and improve with every answer.</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Interview setup")
    role = st.selectbox("Choose interview type", list(ROLES.keys()))
    level = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
    count = st.slider("Number of questions", 3, 8, 5)
    candidate_context = st.text_area("Your skills / resume summary (optional)", placeholder="Example: BTech student, Python, Java, SQL, machine learning projects...", height=110)
    st.divider()
    st.subheader("Gemini API (optional)")
    api_key = st.text_input("API key", value=os.getenv("GEMINI_API_KEY", ""), type="password", help="Stored only for this app session. You can also set GEMINI_API_KEY as an environment variable.")
    st.caption("Without an API key, the app uses sample questions and basic rule-based feedback. Add a Gemini key for AI-generated questions and AI evaluation.")
    start = st.button("🚀 Start / Restart interview", type="primary", use_container_width=True)
    if st.button("Reset interview", use_container_width=True):
        st.session_state.questions = []
        st.session_state.answers = {}
        st.session_state.evaluations = {}
        st.session_state.current_index = 0
        st.session_state.interview_started = False
        st.session_state.interview_complete = False
        st.rerun()

client = get_client(api_key)
if start:
    st.session_state.role = role
    st.session_state.questions = make_questions(client, role, level, count, candidate_context)
    st.session_state.answers = {}
    st.session_state.evaluations = {}
    st.session_state.current_index = 0
    st.session_state.interview_started = True
    st.session_state.interview_complete = False
    st.rerun()

# ---------- Main interview ----------
if not st.session_state.interview_started:
    left, right = st.columns([1.35, 1])
    with left:
        st.subheader("Practise before the real interview")
        st.write("Choose an interview type from the sidebar and start a session. Answer one question at a time, then review your feedback.")
        st.markdown("**What you get**")
        st.markdown("- Role-specific interview questions\n- Structured answer evaluation\n- Strengths and improvement tips\n- A final performance summary")
    with right:
        st.info("**Quick tip**\n\nFor behavioural questions, try the STAR method: Situation, Task, Action and Result.")
        st.caption("This is a practice tool, not a hiring decision system.")
else:
    questions = st.session_state.questions
    idx = st.session_state.current_index
    total = len(questions)
    st.progress((idx + 1) / max(total, 1), text=f"Question {min(idx + 1, total)} of {total}")

    if idx < total:
        st.subheader(f"Question {idx + 1}")
        st.markdown(f"### {questions[idx]}")
        existing = st.session_state.answers.get(idx, "")
        answer = st.text_area("Your answer", value=existing, height=190, key=f"answer_{idx}", placeholder="Write your answer here. Aim for a clear, specific response...")
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("Evaluate answer", type="primary", use_container_width=True, disabled=not answer.strip()):
                st.session_state.answers[idx] = answer.strip()
                st.session_state.evaluations[idx] = evaluate_answer(client, st.session_state.role, questions[idx], answer.strip())
                st.rerun()
        with col2:
            if idx > 0 and st.button("← Previous", use_container_width=True):
                st.session_state.current_index -= 1
                st.rerun()

        if idx in st.session_state.evaluations:
            result = st.session_state.evaluations[idx]
            st.divider()
            st.subheader("Your feedback")
            st.caption(result.get("mode", "Evaluation"))
            st.metric("Overall score", f"{result.get('score', 0)}/100")
            m1, m2, m3 = st.columns(3)
            m1.metric("Correctness", f"{result.get('correctness', '—')}/10")
            m2.metric("Clarity", f"{result.get('clarity', '—')}/10")
            m3.metric("Relevance", f"{result.get('relevance', '—')}/10")
            a, b = st.columns(2)
            with a:
                st.markdown("**What went well**")
                for item in result.get("strengths", []):
                    st.write(f"✅ {item}")
            with b:
                st.markdown("**How to improve**")
                for item in result.get("improvements", []):
                    st.write(f"💡 {item}")
            with st.expander("See an answer structure"):
                st.write(result.get("sample_answer", ""))
            if idx < total - 1:
                if st.button("Save & next question →", type="primary"):
                    st.session_state.current_index += 1
                    st.rerun()
            else:
                if st.button("Finish interview & view report →", type="primary"):
                    st.session_state.interview_complete = True
                    st.rerun()
    else:
        st.session_state.interview_complete = True

    if st.session_state.interview_complete:
        st.divider()
        st.header("📊 Interview performance report")
        evaluated = list(st.session_state.evaluations.values())
        if evaluated:
            scores = [int(x.get("score", 0)) for x in evaluated]
            avg = round(sum(scores) / len(scores))
            c1, c2, c3 = st.columns(3)
            c1.metric("Average score", f"{avg}/100")
            c2.metric("Questions evaluated", len(evaluated))
            c3.metric("Best score", f"{max(scores)}/100")
            st.subheader("Question-wise scores")
            for i, result in st.session_state.evaluations.items():
                with st.expander(f"Q{i+1}: {st.session_state.questions[i]} — {result.get('score', 0)}/100"):
                    st.write("**Your answer:**", st.session_state.answers.get(i, ""))
                    st.write("**Improvements:**")
                    for item in result.get("improvements", []):
                        st.write(f"- {item}")
            report = {
                "role": st.session_state.role,
                "average_score": avg,
                "results": [
                    {"question": st.session_state.questions[i], "answer": st.session_state.answers.get(i, ""), **result}
                    for i, result in st.session_state.evaluations.items()
                ],
            }
            st.download_button("⬇️ Download interview report (JSON)", json.dumps(report, indent=2), file_name="interviewiq_report.json", mime="application/json")
        else:
            st.info("No answers have been evaluated yet.")

st.divider()
st.caption("InterviewIQ • Student portfolio project • Feedback is for practice and should be reviewed critically.")
