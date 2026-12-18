import html
import re
from dataclasses import dataclass

CHANNEL_URL = "https://t.me/APTIS_FOR_TEACHERSS"

QUESTION_START = re.compile(r"^\\s*(?:\\*\\*)?(\\d{1,2})[.)](?:\\*\\*)?\\s*(.*)$")
OPTION_LINE = re.compile(r"^\\s*(?:\\*\\*)?([A-D])\\s*[).]\\s*(.+?)\\s*$", re.IGNORECASE)
ANSWER_LINE = re.compile(r"^\\s*(\\d{1,2})\\s*[).:-]\\s*([A-D])\\b\\s*(?:[-—:]\\s*(.*))?$", re.IGNORECASE)


@dataclass(frozen=True)
class QuizQuestion:
    question: str
    options: list[str]
    answer: int
    explanation: str = ""


class PartialTelegramPublishError(RuntimeError):
    """A Telegram publish failed after at least one message was confirmed sent."""

    def __init__(self, sent_count: int, cause: Exception):
        self.sent_count = sent_count
        self.cause = cause
        super().__init__(f"Telegram publish stopped after {sent_count} message(s): {type(cause).__name__}")


def _plain(value: str) -> str:
    value = re.sub(r"\\*\\*(.*?)\\*\\*", r"\\1", value)
    value = re.sub(r"(?<!\\*)\\*([^*]+)\\*", r"\\1", value)
    value = re.sub(r"`([^`]+)`", r"\\1", value)
    return value.strip()


def parse_quiz_content(content: str) -> tuple[str, list[QuizQuestion]]:
    """Split a draft into a public post and Telegram quiz items; never expose its answer key."""
    lines = content.replace("\\r\\n", "\\n").split("\\n")
    start = next((i for i, line in enumerate(lines)
                  if re.search(r"(practice\\s+quiz|quiz\\s+questions)", line, re.IGNORECASE)), None)
    if start is None:
        raise ValueError("Draft has no clearly marked Practice Quiz section.")
    answer_key_start = next((i for i in range(start + 1, len(lines))
                             if re.search(r"(answer\\s+key|correct\\s+answers)", lines[i], re.IGNORECASE)), None)
    if answer_key_start is None:
        raise ValueError("Draft is missing the admin-only Answer Key section.")

    public_lines = lines[:start]
    quiz_lines = lines[start + 1:answer_key_start]
    answer_lines = lines[answer_key_start + 1:]
    answers: dict[int, tuple[int, str]] = {}
    for line in answer_lines:
        match = ANSWER_LINE.match(_plain(line))
        if match:
            answers[int(match.group(1))] = (ord(match.group(2).upper()) - ord("A"), (match.group(3) or "").strip())

    blocks: list[dict] = []
    current: dict | None = None
    for line in quiz_lines:
        question_match = QUESTION_START.match(line)
        option_match = OPTION_LINE.match(line)
        if question_match:
            if current:
                blocks.append(current)
            current = {"number": int(question_match.group(1)),
                       "question_parts": [question_match.group(2).strip()] if question_match.group(2).strip() else [],
                       "options": []}
        elif current and option_match:
            current["options"].append(_plain(option_match.group(2)))
        elif current and line.strip() and not re.match(r"^[-—]{3,}$", line.strip()):
            if not current["options"]:
                current["question_parts"].append(_plain(line))
    if current:
        blocks.append(current)

    questions: list[QuizQuestion] = []
    for block in blocks:
        number, options = block["number"], block["options"]
        if number not in answers:
            raise ValueError(f"Answer key is missing question {number}.")
        if not 2 <= len(options) <= 10:
            raise ValueError(f"Question {number} must have between 2 and 10 options.")
        answer, explanation = answers[number]
        if answer >= len(options):
            raise ValueError(f"Answer key for question {number} is out of range.")
        question = _plain(" ".join(block["question_parts"]))
        if not question:
            raise ValueError(f"Question {number} has no question text.")
        questions.append(QuizQuestion(question[:300], options[:10], answer, explanation[:200]))
    if not questions:
        raise ValueError("No valid multiple-choice questions were found.")

    public_post = "\\n".join(public_lines).strip()
    if CHANNEL_URL not in public_post:
        public_post = (public_post + "\\n\\n📢 Follow for more Aptis practice: " + CHANNEL_URL).strip()
    return public_post, questions


def markdown_to_telegram_html(content: str) -> str:
    """Convert the limited Markdown used in generated posts into safe Telegram HTML."""
    escaped = html.escape(content, quote=False)
    escaped = re.sub(r"\\*\\*(.+?)\\*\\*", r"<b>\\1</b>", escaped, flags=re.DOTALL)
    escaped = re.sub(r"(?<!\\*)\\*([^*\\n]+)\\*", r"<i>\\1</i>", escaped)
    escaped = re.sub(r"^###\\s+(.+)$", r"<b>\\1</b>", escaped, flags=re.MULTILINE)
    escaped = re.sub(r"^##\\s+(.+)$", r"<b>\\1</b>", escaped, flags=re.MULTILINE)
    escaped = re.sub(r"^---+$", "━━━━━━━━━━━━", escaped, flags=re.MULTILINE)
    return escaped


async def publish_quiz_post(bot, chat_id: int | str, content: str) -> int:
    """Publish the public post followed by each question as a native Telegram Quiz Poll."""
    public_post, questions = parse_quiz_content(content)
    sent_count = 0
    try:
        await bot.send_message(
            chat_id=chat_id,
            text=markdown_to_telegram_html(public_post),
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        sent_count += 1
        for index, item in enumerate(questions, start=1):
            explanation = item.explanation or f"Correct answer: {chr(65 + item.answer)}."
            await bot.send_poll(
                chat_id=chat_id,
                question=f"{index}. {item.question}"[:300],
                options=[option[:100] for option in item.options],
                type="quiz",
                correct_option_id=item.answer,
                explanation=explanation[:200],
                is_anonymous=True,
            )
            sent_count += 1
    except Exception as exc:
        if sent_count:
            raise PartialTelegramPublishError(sent_count, exc) from exc
        raise
    return len(questions)
