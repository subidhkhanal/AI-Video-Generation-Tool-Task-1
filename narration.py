import os
import tempfile
import requests
from dotenv import load_dotenv

load_dotenv()

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
VOICE_ID = "21m00Tcm4TlvDq8ikWAM"  # Rachel — clear, professional voice


def generate_narration(script: dict) -> dict:
    """
    Takes full script dict.
    Concatenates all scene narrations and generates one audio file.

    Returns:
    {
        "audio_path": str,
        "engine": str,              # "elevenlabs" or "gtts"
        "duration_seconds": float,
        "error": str or None
    }
    """
    full_narration = ". ".join([scene["narration"] for scene in script["scenes"]])

    audio_path = None
    engine = None
    error = None

    # Try ElevenLabs first
    try:
        audio_path = _generate_elevenlabs(full_narration)
        engine = "elevenlabs"
    except Exception as e:
        print(f"ElevenLabs failed: {e}. Falling back to gTTS.")
        error = f"ElevenLabs failed: {e}"

        # Fallback to gTTS
        try:
            audio_path = _generate_gtts(full_narration)
            engine = "gtts"
            error = f"ElevenLabs unavailable, used gTTS fallback. ({e})"
        except Exception as e2:
            return {
                "audio_path": None,
                "engine": None,
                "duration_seconds": 0,
                "error": f"Both ElevenLabs and gTTS failed: {e2}",
            }

    # Get audio duration
    duration = _get_audio_duration(audio_path)

    return {
        "audio_path": audio_path,
        "engine": engine,
        "duration_seconds": duration,
        "error": error,
    }


def _generate_elevenlabs(text: str) -> str:
    """Generate narration using ElevenLabs. Returns path to audio file."""
    if not ELEVENLABS_API_KEY:
        raise ValueError("ELEVENLABS_API_KEY not set")

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}"
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {
            "stability": 0.6,
            "similarity_boost": 0.75,
        },
    }

    response = requests.post(url, headers=headers, json=payload, timeout=30)

    if response.status_code != 200:
        try:
            err = response.json().get("detail", {}).get("message", response.text[:200])
        except Exception:
            err = response.text[:200]
        raise RuntimeError(f"ElevenLabs API error ({response.status_code}): {err}")

    tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tmp.write(response.content)
    tmp.close()
    return tmp.name


def _generate_gtts(text: str) -> str:
    """Generate narration using gTTS (fallback). Returns path to audio file."""
    from gtts import gTTS

    tts = gTTS(text=text, lang="en")
    tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tmp.close()
    tts.save(tmp.name)
    return tmp.name


def _get_audio_duration(audio_path: str) -> float:
    """Get audio duration in seconds using MoviePy."""
    try:
        from moviepy.editor import AudioFileClip

        clip = AudioFileClip(audio_path)
        duration = clip.duration
        clip.close()
        return duration
    except Exception as e:
        print(f"Could not determine audio duration: {e}")
        return 30.0  # Default estimate
