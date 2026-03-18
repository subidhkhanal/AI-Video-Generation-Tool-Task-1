import os
import random
import tempfile
import numpy as np
from PIL import Image
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

# Set ffmpeg path before importing moviepy
try:
    import imageio_ffmpeg
    os.environ["IMAGEIO_FFMPEG_EXE"] = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    pass

from moviepy.editor import VideoClip

load_dotenv()

HF_TOKEN = os.getenv("HF_TOKEN")


def generate_video_clips(scenes: list[dict], progress_callback=None, status_callback=None) -> list[dict]:
    """
    Generates video clips from scene prompts using:
    1. HuggingFace FLUX.1-schnell for image generation (free with HF token)
    2. Ken Burns animation effects via MoviePy

    progress_callback: optional callable(scene_number, total_scenes, status_message)
    status_callback: optional callable(message) for detailed live status updates
    """
    if not HF_TOKEN:
        return [
            {"scene_number": s["scene_number"], "clip_path": None, "error": "HF_TOKEN not set"}
            for s in scenes
        ]

    client = InferenceClient(token=HF_TOKEN)
    temp_dir = tempfile.mkdtemp(prefix="videogen_")
    results = []
    total = len(scenes)

    for scene in scenes:
        scene_num = scene["scene_number"]
        prompt = scene["visual_prompt"]

        if progress_callback:
            progress_callback(scene_num, total, f"Generating scene {scene_num}/{total}...")

        clip_path = None
        error = None

        try:
            clip_path = _generate_single_clip(client, prompt, scene_num, temp_dir, status_callback)
        except Exception as e:
            error = str(e)
            print(f"Scene {scene_num} failed: {error}")

        results.append({
            "scene_number": scene_num,
            "clip_path": clip_path,
            "error": error,
        })

        if progress_callback:
            status = "Done" if clip_path else f"Failed: {error}"
            progress_callback(scene_num, total, f"Scene {scene_num}/{total}: {status}")

    return results


def _generate_single_clip(client: InferenceClient, prompt: str, scene_num: int, temp_dir: str, status_callback=None) -> str:
    """Generate image with HuggingFace FLUX, animate with Ken Burns effect."""

    if status_callback:
        status_callback(f"Scene {scene_num}: Generating image with FLUX...")

    # Generate image using FLUX.1-schnell (free on HF)
    img = client.text_to_image(
        prompt,
        model="black-forest-labs/FLUX.1-schnell",
    )

    # Resize for Ken Burns cropping headroom
    img = img.resize((1536, 864), Image.LANCZOS)
    img_path = os.path.join(temp_dir, f"scene_{scene_num}.jpg")
    img.save(img_path, quality=95)

    if status_callback:
        status_callback(f"Scene {scene_num}: Animating with Ken Burns effect...")

    # Apply Ken Burns effect and save as video
    clip_path = os.path.join(temp_dir, f"scene_{scene_num}.mp4")
    _apply_ken_burns(img, clip_path, duration=5)

    if status_callback:
        status_callback(f"Scene {scene_num}: Complete!")

    return clip_path


def _apply_ken_burns(img: Image.Image, output_path: str, duration: float = 5, fps: int = 24):
    """Apply Ken Burns (zoom/pan) effect to a PIL image and save as MP4."""

    img_w, img_h = img.size
    img_array = np.array(img)
    out_w, out_h = 1280, 720

    effect = random.choice(["zoom_in", "zoom_out", "pan_left", "pan_right"])

    def make_frame(t):
        progress = t / duration

        if effect == "zoom_in":
            scale = 1.0 + progress * 0.15
            cx, cy = img_w / 2, img_h / 2
        elif effect == "zoom_out":
            scale = 1.15 - progress * 0.15
            cx, cy = img_w / 2, img_h / 2
        elif effect == "pan_left":
            scale = 1.1
            cx = img_w / 2 + (0.5 - progress) * img_w * 0.1
            cy = img_h / 2
        else:  # pan_right
            scale = 1.1
            cx = img_w / 2 + (progress - 0.5) * img_w * 0.1
            cy = img_h / 2

        crop_w = img_w / scale
        crop_h = img_h / scale

        x1 = int(max(0, cx - crop_w / 2))
        y1 = int(max(0, cy - crop_h / 2))
        x2 = int(min(img_w, x1 + crop_w))
        y2 = int(min(img_h, y1 + crop_h))

        if x2 - x1 < crop_w:
            x1 = max(0, x2 - int(crop_w))
        if y2 - y1 < crop_h:
            y1 = max(0, y2 - int(crop_h))

        cropped = img_array[y1:y2, x1:x2]
        frame = Image.fromarray(cropped).resize((out_w, out_h), Image.LANCZOS)
        return np.array(frame)

    video = VideoClip(make_frame, duration=duration).set_fps(fps)
    video.write_videofile(output_path, fps=fps, codec="libx264", audio=False, logger=None)
    video.close()
