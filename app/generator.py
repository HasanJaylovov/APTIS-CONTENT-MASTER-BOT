from openai import AsyncOpenAI
from app.config import settings

client = AsyncOpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)

SYSTEM_PROMPT = """
You are an expert Aptis ESOL practice-material author and English-language educator.
Create original educational content inspired by publicly known Aptis task formats.
Never claim content is official, reproduced, leaked, or guaranteed to appear in an exam.
Use accurate British English where appropriate. Include clear answer keys and concise
pedagogical explanations for objective questions. Return polished Telegram-ready text.
"""

async def generate_draft(kind: str) -> str:
    prompts = {
        "vocabulary": (
            "Create one C1 vocabulary batch containing exactly six useful advanced words. "
            "For each: headword, IPA, part of speech, concise English definition, Uzbek "
            "translation, natural C1 example sentence, and one common collocation. "
            "Finish with a 6-question multiple-choice quiz and answer key."
        ),
        "reading": "Create an original Aptis-style Reading practice set with tasks, options, answer key and explanations.",
        "writing": "Create an original Aptis-style Writing practice set with task prompts, timing guidance, assessment criteria and C1 model responses.",
        "speaking": "Create an original Aptis-style Speaking practice set with prompts, preparation/response timing guidance and C1 sample responses.",
        "grammar": "Create 10 original C1 grammar multiple-choice questions with four options, answer key and explanations.",
        "vocabulary_mock": "Create 10 original C1 vocabulary multiple-choice questions with four options, answer key and explanations.",
    }
    if kind not in prompts:
        raise ValueError(f"Unsupported content type: {kind}")
    response = await client.chat.completions.create(
        model=settings.openai_model,
        temperature=0.7,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompts[kind]},
        ],
    )
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("The content model returned an empty draft.")
    return content.strip()
