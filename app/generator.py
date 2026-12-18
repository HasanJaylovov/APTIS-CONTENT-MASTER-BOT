import json

from google import genai
from google.genai import types

from app.config import settings
from app.mock_builder import build_mock_html


client = genai.Client(api_key=settings.gemini_api_key).aio if settings.gemini_api_key else None

SYSTEM_PROMPT = """
You are an expert Aptis ESOL practice-material author and English-language educator.
Create original educational content inspired by publicly known Aptis task formats.
Never claim content is official, reproduced, leaked, or guaranteed to appear in an exam.
Use accurate British English where appropriate. Include clear answer keys and concise
pedagogical explanations for objective questions. Return polished Telegram-ready text.
"""

MCQ_PROMPT = """Return ONLY valid JSON, no markdown fences, with this schema:
{"time_minutes":20,"questions":[{"question":"...","options":["A...","B...","C...","D..."],"answer":0,"explanation":"..."}]}
Create exactly 15 original C1-level multiple-choice questions. Each answer is an integer 0-3.
"""

MOCK_PROMPTS = {
    "reading": """Return ONLY valid JSON, no markdown fences, with this schema:
{"time_minutes":35,"passage":"original 450-600 word passage","questions":[{"question":"...","options":["A...","B...","C...","D..."],"answer":0,"explanation":"..."}]}
Create 8 varied C1-level comprehension questions based only on the passage. Each answer is an integer 0-3. Passage and questions must be original.""",
    "listening": """Return ONLY valid JSON, no markdown fences, with this schema:
{"time_minutes":30,"audio_instructions":"Listen to the recording and answer all questions.","transcript":"A complete natural British English audio script of approximately 3-5 minutes, with clearly distinguishable speakers where appropriate.","questions":[{"question":"...","options":["A...","B...","C...","D..."],"answer":0,"explanation":"..."}]}
Create exactly 17 original C1-level listening comprehension questions covering gist, detail, inference, attitude, purpose, and speaker opinion. Questions must follow the transcript's sequence. The transcript is for answer review only and must not be read aloud by the HTML page. Each answer is an integer 0-3. Do not invent an audio file; an administrator will attach the matching MP3 recording.""",
    "writing": """Return ONLY valid JSON, no markdown fences, with this schema:
{"time_minutes":50,"task":"A realistic multi-part Aptis-style writing prompt with clear audience and purpose","criteria":["task fulfilment","cohesion","lexical range","grammatical accuracy"],"model_answer":"A strong original C1 sample answer of suitable length."}
Create one coherent writing task. Do not claim the prompt is official.""",
    "speaking": """Return ONLY valid JSON, no markdown fences, with this schema:
{"preparation_seconds":60,"response_seconds":90,"prompt":"A clear C1-level speaking prompt with 2-3 guiding points","sample_answer":"A natural spoken-style C1 sample answer."}
Create one original Aptis-style speaking task. Do not claim the prompt is official.""",
    "grammar": MCQ_PROMPT + " Focus on advanced grammar: inversion, conditionals, modality, tense/aspect, clauses, and collocations.",
    "vocabulary": MCQ_PROMPT + " Focus on precise C1 vocabulary, collocations, word formation, register, and contextual meaning."
}


async def _complete(prompt: str, json_mode: bool = False) -> str:
    if client is None:
        raise RuntimeError(
            "Gemini API key is missing. Set GEMINI_API_KEY in the environment."
        )

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        max_output_tokens=8192,
        response_mime_type="application/json" if json_mode else "text/plain",
    )
    try:
        response = await client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=config,
        )
    except Exception as exc:
        raise RuntimeError(f"Gemini API request failed: {exc}") from exc

    content = response.text
    if not content or not content.strip():
        raise RuntimeError("Gemini returned an empty draft.")
    return content.strip()


async def generate_draft(kind: str) -> str:
    prompts = {
        "vocabulary": (
            "Create one C1 vocabulary batch containing exactly six useful advanced words. "
            "For each: headword, IPA, part of speech, concise English definition, Uzbek "
            "translation, natural C1 example sentence, and one common collocation. "
            "Format the post with tasteful relevant emojis, clear headings, and concise spacing. "
            "After the vocabulary entries, add a clearly marked heading exactly '### 📝 Practice Quiz'. "
            "Create exactly 6 multiple-choice questions. Each question must start on its own line as "
            "'**1.** question text', followed by exactly four options on separate lines as "
            "'A) option', 'B) option', 'C) option', and 'D) option'. "
            "After all questions, add a clearly marked heading exactly '### 🔑 Answer Key (admin only)' "
            "and list answers as '1. B — concise explanation' on separate lines. Give a brief, accurate explanation for every correct answer. Do not put answers or explanations in the public quiz section."
        ),
        "reading": (
            "Create an original C1 Aptis-style Reading post with a 250-350 word passage and exactly 8 "
            "multiple-choice comprehension questions. Use the exact heading '### 📝 Practice Quiz'. "
            "Format every question as '**1.** question' and four options as 'A) ...' through 'D) ...', "
            "each on its own line. Finish with the exact heading '### 🔑 Answer Key (admin only)' "
            "and answers such as '1. C — concise explanation'. Give a brief explanation for every correct answer. Keep all answers out of the quiz section. Add useful emojis and clear headings."
        ),
        "writing": "Create an original Aptis-style Writing practice set with task prompts, timing guidance, assessment criteria and C1 model responses.",
        "speaking": "Create an original Aptis-style Speaking practice set with prompts, preparation/response timing guidance and C1 sample responses.",
        "grammar": (
            "Create 10 original C1 grammar multiple-choice questions with four options. "
            "Use the exact heading '### 📝 Practice Quiz'. Format every question as '**1.** question' "
            "and options as 'A) ...' through 'D) ...', each on its own line. "
            "Finish with the exact heading '### 🔑 Answer Key (admin only)' and answers such as '1. C'. "
            "Keep all answers out of the quiz section."
        ),
        "vocabulary_mock": (
            "Create 10 original C1 vocabulary multiple-choice questions with four options. "
            "Use the exact heading '### 📝 Practice Quiz'. Format every question as '**1.** question' "
            "and options as 'A) ...' through 'D) ...', each on its own line. "
            "Finish with the exact heading '### 🔑 Answer Key (admin only)' and answers such as '1. C'. "
            "Keep all answers out of the quiz section."
        ),
    }
    if kind not in prompts:
        raise ValueError(f"Unsupported content type: {kind}")
    return await _complete(prompts[kind])


async def generate_mock_html(kind: str) -> str:
    if kind not in MOCK_PROMPTS:
        raise ValueError(f"Unsupported mock type: {kind}")

    last_error = None
    payload = None
    for attempt in range(2):
        raw = await _complete(MOCK_PROMPTS[kind], json_mode=True)
        try:
            payload = json.loads(raw)
            break
        except json.JSONDecodeError as exc:
            last_error = exc
            if attempt == 1:
                raise RuntimeError("Gemini returned invalid mock JSON after retry.") from last_error

    if not isinstance(payload, dict):
        raise RuntimeError("Gemini returned an invalid mock structure.")

    if kind in {"reading", "listening", "grammar", "vocabulary"}:
        questions = payload.get("questions")
        minimum = 5 if kind == "reading" else 17 if kind == "listening" else 10
        if not isinstance(questions, list) or len(questions) < minimum:
            raise RuntimeError(f"{kind.title()} mock did not meet the minimum question count.")
        if kind == "reading" and (not isinstance(payload.get("passage"), str) or not payload["passage"].strip()):
            raise RuntimeError("Reading mock is missing its passage.")
        if kind == "listening" and (len(questions) != 17 or not isinstance(payload.get("transcript"), str) or not payload["transcript"].strip()):
            raise RuntimeError("Listening mock must contain exactly 17 questions and a transcript for the uploaded MP3.")
        for question in questions:
            if not isinstance(question, dict) or not isinstance(question.get("question"), str):
                raise RuntimeError("Mock contains a malformed question.")
            if not isinstance(question.get("options"), list) or len(question["options"]) != 4:
                raise RuntimeError("Mock contains a question without four options.")
            if type(question.get("answer")) is not int or question["answer"] not in range(4):
                raise RuntimeError("Mock contains an invalid answer index.")
    elif kind == "writing":
        if not all(isinstance(payload.get(key), str) and payload[key].strip() for key in ("task", "model_answer")):
            raise RuntimeError("Writing mock is missing its task or sample answer.")
    elif kind == "speaking":
        if not all(isinstance(payload.get(key), str) and payload[key].strip() for key in ("prompt", "sample_answer")):
            raise RuntimeError("Speaking mock is missing its prompt or sample answer.")

    return build_mock_html(kind, payload)
