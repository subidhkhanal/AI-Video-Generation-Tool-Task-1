import os
import streamlit as st
from dotenv import load_dotenv

from news_scraper import fetch_trending_news
from script_generator import generate_script
from video_generator import generate_video_clips
from narration import generate_narration
from assembler import assemble_video

load_dotenv()

st.set_page_config(page_title="AI Video Generator", page_icon="🎬", layout="wide")

# --- Check API keys ---
REQUIRED_KEYS = ["NEWSAPI_KEY", "GROQ_API_KEY", "HF_TOKEN"]
OPTIONAL_KEYS = ["ELEVENLABS_API_KEY"]
missing_keys = [k for k in REQUIRED_KEYS if not os.getenv(k)]
if missing_keys:
    st.error(
        f"Missing required API keys: {', '.join(missing_keys)}. "
        "Please set them in a `.env` file. See `.env.example` for the template."
    )
    st.stop()
missing_optional = [k for k in OPTIONAL_KEYS if not os.getenv(k)]
if missing_optional:
    st.warning(f"Optional keys not set: {', '.join(missing_optional)}. Narration will use gTTS fallback.")

# --- Title ---
st.title("AI Video Generation Tool")
st.caption("News to Video Pipeline — Powered by Groq, HuggingFace, ElevenLabs & MoviePy")

# ============================================================
# Section 1: News Selection
# ============================================================
st.header("1. Select a News Article")

col1, col2 = st.columns(2)
with col1:
    category = st.selectbox(
        "Browse by category",
        ["", "technology", "business", "science", "health", "sports", "entertainment"],
        format_func=lambda x: "-- Choose a category --" if x == "" else x.title(),
    )
with col2:
    custom_topic = st.text_input("Or search a custom topic", placeholder="e.g. electric vehicles")

if st.button("Fetch Trending News"):
    with st.spinner("Fetching news articles..."):
        if custom_topic.strip():
            articles = fetch_trending_news(query=custom_topic.strip())
        elif category:
            articles = fetch_trending_news(category=category)
        else:
            st.warning("Please select a category or enter a custom topic.")
            articles = []

        if articles:
            st.session_state.articles = articles
            st.session_state.pop("selected_index", None)
            st.session_state.pop("video_result", None)
        elif custom_topic.strip() or category:
            st.warning("No articles found. Try a different topic or category.")

# Display articles
if "articles" in st.session_state and st.session_state.articles:
    articles = st.session_state.articles
    options = [
        f"{a['title']}  —  {a['source']}  ({a['published_at'][:10]})"
        for a in articles
    ]
    selected = st.radio("Select an article:", options, key="article_radio")
    st.session_state.selected_index = options.index(selected)

# ============================================================
# Section 2: Pipeline Execution
# ============================================================
if "selected_index" in st.session_state:
    st.header("2. Generate Video")
    article = st.session_state.articles[st.session_state.selected_index]

    st.markdown(f"**Selected:** {article['title']}")
    if article.get("description"):
        st.caption(article["description"])

    if st.button("Generate Video", type="primary"):
        # Clear previous results
        st.session_state.pop("video_result", None)

        # --- Stage 1: Script Generation ---
        with st.status("Stage 1: Generating script...", expanded=True) as status:
            try:
                script = generate_script(article)
                st.session_state.script = script
                st.write(f"**Video Title:** {script.get('video_title', 'Untitled')}")
                for scene in script["scenes"]:
                    st.write(f"Scene {scene['scene_number']}: {scene['overlay_text']}")
                status.update(label="Stage 1: Script generated!", state="complete")
            except Exception as e:
                status.update(label="Stage 1: Failed", state="error")
                st.error(f"Script generation failed: {e}")
                st.stop()

        # --- Stage 2: Video Clip Generation ---
        with st.status("Stage 2: Generating video clips...", expanded=True) as status:
            progress_bar = st.progress(0)
            progress_text = st.empty()
            status_text = st.empty()

            def progress_cb(scene_num, total, msg):
                progress_bar.progress(scene_num / total)
                progress_text.text(msg)

            def status_cb(msg):
                status_text.info(msg)

            try:
                clips = generate_video_clips(script["scenes"], progress_callback=progress_cb, status_callback=status_cb)
                st.session_state.clips = clips

                successful = sum(1 for c in clips if c["clip_path"])
                failed = len(clips) - successful
                if failed > 0:
                    st.warning(f"{failed} scene(s) failed to generate. Proceeding with {successful} scene(s).")
                if successful == 0:
                    status.update(label="Stage 2: All clips failed", state="error")
                    st.error("No video clips were generated. Cannot continue.")
                    st.stop()

                progress_bar.progress(1.0)
                status.update(label=f"Stage 2: {successful}/{len(clips)} clips generated!", state="complete")
            except Exception as e:
                status.update(label="Stage 2: Failed", state="error")
                st.error(f"Video generation failed: {e}")
                st.stop()

        # --- Stage 3: Narration ---
        with st.status("Stage 3: Generating narration...", expanded=True) as status:
            try:
                narration_result = generate_narration(script)
                st.session_state.narration = narration_result

                if narration_result["audio_path"] is None:
                    status.update(label="Stage 3: Failed", state="error")
                    st.error(f"Narration failed: {narration_result['error']}")
                    st.stop()

                engine_label = "ElevenLabs" if narration_result["engine"] == "elevenlabs" else "gTTS (fallback)"
                st.write(f"Engine: **{engine_label}**")
                st.write(f"Duration: **{narration_result['duration_seconds']:.1f}s**")

                if narration_result["engine"] == "gtts":
                    st.warning("Using fallback voice (ElevenLabs unavailable)")

                status.update(label=f"Stage 3: Narration generated ({engine_label})!", state="complete")
            except Exception as e:
                status.update(label="Stage 3: Failed", state="error")
                st.error(f"Narration failed: {e}")
                st.stop()

        # --- Stage 4: Assembly ---
        with st.status("Stage 4: Assembling final video...", expanded=True) as status:
            try:
                result = assemble_video(script, clips, narration_result)
                st.session_state.video_result = result

                if not result["success"]:
                    status.update(label="Stage 4: Failed", state="error")
                    st.error(f"Assembly failed: {result['error']}")
                    st.stop()

                st.write(f"Duration: **{result['duration_seconds']:.1f}s**")
                st.write(f"Resolution: **{result['resolution']}**")
                status.update(label="Stage 4: Video assembled!", state="complete")
            except Exception as e:
                status.update(label="Stage 4: Failed", state="error")
                st.error(f"Assembly failed: {e}")
                st.stop()

        st.success("Video generation complete!")

# ============================================================
# Section 3: Output
# ============================================================
if "video_result" in st.session_state and st.session_state.video_result.get("success"):
    st.header("3. Your Generated Video")
    result = st.session_state.video_result

    # Video player
    st.video(result["video_path"])

    # Download button
    with open(result["video_path"], "rb") as f:
        video_bytes = f.read()
    st.download_button(
        label="Download Video",
        data=video_bytes,
        file_name="news_video.mp4",
        mime="video/mp4",
    )

    # Metadata
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Duration", f"{result['duration_seconds']:.1f}s")
    col2.metric("Resolution", result["resolution"])
    if "narration" in st.session_state:
        col3.metric("Narration", st.session_state.narration["engine"].title())
    if "clips" in st.session_state:
        successful = sum(1 for c in st.session_state.clips if c["clip_path"])
        col4.metric("Scenes", f"{successful}/{len(st.session_state.clips)}")

    # Full script
    if "script" in st.session_state:
        with st.expander("View Full Script"):
            script = st.session_state.script
            st.subheader(script.get("video_title", "Untitled"))
            for scene in script["scenes"]:
                st.markdown(f"**Scene {scene['scene_number']}** — _{scene['overlay_text']}_")
                st.write(f"Visual: {scene['visual_prompt']}")
                st.write(f"Narration: {scene['narration']}")
                st.divider()
