import os
import datetime

# Set imageio-ffmpeg path BEFORE importing MoviePy
try:
    import imageio_ffmpeg
    os.environ["IMAGEIO_FFMPEG_EXE"] = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:
    pass  # Hope system ffmpeg is available

from moviepy.editor import (
    VideoFileClip,
    AudioFileClip,
    TextClip,
    CompositeVideoClip,
    concatenate_videoclips,
    vfx,
)

TARGET_WIDTH = 1280
TARGET_HEIGHT = 720

# Check if ImageMagick is available for text overlays
IMAGEMAGICK_AVAILABLE = False
try:
    _test = TextClip("test", fontsize=20, color="white")
    _test.close()
    IMAGEMAGICK_AVAILABLE = True
except Exception:
    print("ImageMagick not available — text overlays will be skipped.")


def assemble_video(
    script: dict,
    clips: list[dict],
    narration: dict,
    output_dir: str = "generated_videos",
) -> dict:
    """
    Assembles final video from clips, overlays, and narration.

    Returns:
    {
        "success": bool,
        "video_path": str or None,
        "duration_seconds": float,
        "resolution": str,
        "error": str or None
    }
    """
    successful_clips = [c for c in clips if c["clip_path"] is not None]

    if not successful_clips:
        return {
            "success": False,
            "video_path": None,
            "duration_seconds": 0,
            "resolution": "",
            "error": "No video clips were generated successfully.",
        }

    if not narration.get("audio_path"):
        return {
            "success": False,
            "video_path": None,
            "duration_seconds": 0,
            "resolution": "",
            "error": "No narration audio available.",
        }

    video_clips = []
    loaded_clips = []

    try:
        # Load narration audio
        narration_audio = AudioFileClip(narration["audio_path"])
        total_duration = narration_audio.duration
        num_clips = len(successful_clips)
        clip_duration = total_duration / num_clips

        # Build scene lookup for overlay text
        scene_lookup = {}
        for scene in script.get("scenes", []):
            scene_lookup[scene["scene_number"]] = scene

        for i, clip_info in enumerate(successful_clips):
            scene_num = clip_info["scene_number"]
            scene_data = scene_lookup.get(scene_num, {})

            # Load and resize clip
            clip = VideoFileClip(clip_info["clip_path"])
            loaded_clips.append(clip)
            clip = clip.resize((TARGET_WIDTH, TARGET_HEIGHT))

            # Adjust duration
            if clip.duration < clip_duration:
                clip = clip.fx(vfx.loop, duration=clip_duration)
            else:
                clip = clip.subclip(0, clip_duration)

            # Add text overlay if ImageMagick is available
            if IMAGEMAGICK_AVAILABLE:
                clip = _add_text_overlay(
                    clip,
                    overlay_text=scene_data.get("overlay_text", ""),
                    video_title=script.get("video_title", "") if i == 0 else None,
                    duration=clip_duration,
                )

            video_clips.append(clip)

        # Concatenate all clips
        final_video = concatenate_videoclips(video_clips, method="compose")

        # Layer narration audio
        final_video = final_video.set_audio(narration_audio)

        # Export
        os.makedirs(output_dir, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y_%m_%d_%H%M%S")
        output_path = os.path.join(output_dir, f"video_{timestamp}.mp4")

        final_video.write_videofile(
            output_path,
            fps=24,
            codec="libx264",
            audio_codec="aac",
            logger=None,
        )

        duration = final_video.duration

        # Cleanup
        final_video.close()
        narration_audio.close()
        for c in loaded_clips:
            try:
                c.close()
            except Exception:
                pass

        return {
            "success": True,
            "video_path": output_path,
            "duration_seconds": duration,
            "resolution": f"{TARGET_WIDTH}x{TARGET_HEIGHT}",
            "error": None,
        }

    except Exception as e:
        # Cleanup on error
        for c in loaded_clips:
            try:
                c.close()
            except Exception:
                pass
        return {
            "success": False,
            "video_path": None,
            "duration_seconds": 0,
            "resolution": "",
            "error": str(e),
        }


def _add_text_overlay(clip, overlay_text: str, video_title: str = None, duration: float = 6):
    """Add chyron-style text overlay and optional title to a clip."""
    layers = [clip]

    try:
        if overlay_text:
            txt = TextClip(
                overlay_text,
                fontsize=30,
                color="white",
                font="Arial-Bold",
                bg_color="rgba(0,0,0,0.6)",
                size=(TARGET_WIDTH, None),
                method="caption",
            )
            txt = txt.set_position(("center", 0.85), relative=True)
            txt = txt.set_duration(duration)
            layers.append(txt)

        if video_title:
            title = TextClip(
                video_title,
                fontsize=40,
                color="white",
                font="Arial-Bold",
                bg_color="rgba(0,0,0,0.6)",
                size=(TARGET_WIDTH, None),
                method="caption",
            )
            title = title.set_position(("center", 0.05), relative=True)
            title = title.set_duration(duration)
            layers.append(title)
    except Exception as e:
        print(f"Warning: Could not create text overlay: {e}")
        return clip

    if len(layers) > 1:
        return CompositeVideoClip(layers, size=(TARGET_WIDTH, TARGET_HEIGHT))
    return clip
