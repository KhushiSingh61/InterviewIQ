# InterviewIQ — AI Mock Interviewer

A Streamlit-based mock interview practice app. Users choose an interview category and difficulty, answer questions, receive structured feedback, and download a JSON performance report.

## Features
- HR, Python, Java, AI/ML, and DSA interview tracks
- Easy, Medium, and Hard difficulty settings
- Optional candidate background for personalized question generation
- Gemini-powered question generation and answer evaluation when an API key is provided
- Rule-based fallback feedback when no API key is configured
- Question-wise feedback and downloadable JSON report

## Run locally

1. Install Python 3.10 or newer.
2. Open a terminal in this project folder.
3. Create and activate a virtual environment (recommended).
4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Start the app:

   ```bash
   streamlit run app.py
   ```

6. Open the local URL shown in the terminal (usually `http://localhost:8501`).

## Enable Gemini AI

Create a Gemini API key in Google AI Studio. Paste it into the **Gemini API** field in the app sidebar, or set an environment variable before running:

**Windows PowerShell**

```powershell
$env:GEMINI_API_KEY="your_api_key_here"
streamlit run app.py
```

Do not commit your API key to GitHub. The app also works without a key, using sample questions and basic rule-based feedback. The fallback is clearly labelled and is not presented as an AI evaluation.

## Resume bullet

Built **InterviewIQ**, an AI-powered mock interview platform using Python and Streamlit, integrating Gemini for role-specific question generation and structured answer evaluation, with performance analytics and downloadable interview reports.

Only claim Gemini integration if you have tested the app with a valid API key. Otherwise describe it as a prototype with optional Gemini integration.
