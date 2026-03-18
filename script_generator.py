import os
import json
import re
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

SYSTEM_PROMPT = """You are a professional video script writer for a news broadcast channel.
Given a news article, generate a structured 5-scene video script in JSON format.

REQUIREMENTS:
- Exactly 5 scenes, each approximately 6 seconds (totaling ~30 seconds)
- Visual prompts must be CONCRETE and VISUAL — describe what the camera sees, not abstract concepts.
  GOOD: "A busy city street with people looking at their phones"
  BAD: "The impact of technology on society"
- Narration should be news-anchor style — professional, clear, concise.
  Each scene's narration should be 1-2 sentences (~20-30 words) to fit within 6 seconds of speech.
- Overlay text is short — 2-5 words max, like a news chyron or lower-third.
- Scene flow should tell a story: hook → context → details → impact → conclusion.

OUTPUT FORMAT (valid JSON only, no markdown fences, no preamble):
{
    "video_title": "string",
    "scenes": [
        {
            "scene_number": 1,
            "visual_prompt": "string describing what the camera sees",
            "narration": "string with news-anchor narration",
            "overlay_text": "2-5 word chyron text",
            "duration_seconds": 6
        }
    ],
    "total_duration_seconds": 30
}"""


def generate_script(article: dict) -> dict:
    """
    Takes a news article dict.
    Returns structured script dict with 5 scenes.
    Raises ValueError if Groq returns invalid JSON.
    """
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY not set in environment variables.")

    client = Groq(api_key=GROQ_API_KEY)

    article_text = f"Title: {article.get('title', '')}\n"
    article_text += f"Description: {article.get('description', '')}\n"
    if article.get("content"):
        article_text += f"Content: {article['content']}\n"

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": article_text},
        ],
        temperature=0.7,
        max_tokens=2000,
    )

    raw = response.choices[0].message.content.strip()

    # Strip markdown fences if present
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = raw.strip()

    try:
        script = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: try to extract JSON object with regex
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            try:
                script = json.loads(match.group())
            except json.JSONDecodeError:
                raise ValueError(f"Failed to parse script JSON from Groq response:\n{raw[:500]}")
        else:
            raise ValueError(f"No JSON object found in Groq response:\n{raw[:500]}")

    # Validate structure
    if "scenes" not in script or not isinstance(script["scenes"], list):
        raise ValueError("Script missing 'scenes' array.")
    if len(script["scenes"]) != 5:
        raise ValueError(f"Expected 5 scenes, got {len(script['scenes'])}.")
    for i, scene in enumerate(script["scenes"]):
        for key in ("visual_prompt", "narration", "overlay_text", "duration_seconds"):
            if key not in scene:
                raise ValueError(f"Scene {i+1} missing required key: {key}")

    return script
