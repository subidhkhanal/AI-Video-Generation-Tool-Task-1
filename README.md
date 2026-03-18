# AI Video Generation Tool — News to Video Pipeline

An end-to-end AI pipeline that scrapes trending news, generates a video script, creates AI video clips, adds narration, and assembles a 30-second news video.

## Architecture

```
[User picks news category or enters topic]
    → Stage 1: NewsAPI fetches trending articles → user selects one
    → Stage 2: Groq generates a 5-scene video script (visual prompts + narration + overlay text)
    → Stage 3: HuggingFace text-to-video generates a clip per scene (5 clips)
    → Stage 4: ElevenLabs generates narration audio (one file for full script)
    → Stage 5: MoviePy assembles clips + text overlays + narration → exports MP4
    → Display video in Streamlit + download button
```

## AI Tools Used

| Tool | Purpose |
|------|---------|
| **Groq** (LLaMA 3.3 70B) | Generates structured 5-scene video scripts from news articles |
| **HuggingFace** (damo-vilab/text-to-video-ms-1.7b) | Generates short video clips from text prompts |
| **ElevenLabs** | Professional text-to-speech narration |
| **gTTS** (fallback) | Free TTS fallback when ElevenLabs is unavailable |

## Prerequisites

- **Python 3.10+**
- **ffmpeg** — Bundled automatically via `imageio-ffmpeg` pip package (no system install needed)
- **ImageMagick** (optional) — Required for text overlays on video. Without it, videos are generated without chyron text. [Download for Windows](https://imagemagick.org/script/download.php#windows)

## Setup

1. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure API keys:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and add your API keys (all free tier):
   - [NewsAPI](https://newsapi.org/register) — free developer plan
   - [Groq](https://console.groq.com) — free
   - [HuggingFace](https://huggingface.co/settings/tokens) — free, create a read token
   - [ElevenLabs](https://elevenlabs.io) — free tier, 10,000 chars/month

3. **Run the app:**
   ```bash
   streamlit run app.py
   ```

## How to Use

1. Select a news category from the dropdown or enter a custom topic
2. Click **Fetch Trending News** to load articles
3. Select an article from the list
4. Click **Generate Video** to start the pipeline
5. Watch the progress through all 5 stages
6. View and download your generated video

## Limitations

- HuggingFace free inference can be slow (2-5 min per video), especially on cold starts
- Generated video clips are low resolution (256x256 upscaled to 720p)
- ElevenLabs free tier is limited to 10,000 characters/month
- Text overlays require ImageMagick to be installed
- NewsAPI free tier is limited to 100 requests/day

## Tech Stack

- **Streamlit** — Web UI
- **NewsAPI** — News sourcing
- **Groq SDK** — LLM script generation
- **HuggingFace Inference API** — Text-to-video
- **ElevenLabs API** — Text-to-speech
- **MoviePy** — Video assembly
- **gTTS** — Fallback TTS
