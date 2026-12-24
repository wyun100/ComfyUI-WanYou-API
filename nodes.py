"""ComfyUI node definitions for WanYou Multimodal Video & Image API (lxmone.xyz)."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

try:
    import torch
except ImportError:  # Allows lightweight unit testing without full PyTorch install
    torch = None  # type: ignore[assignment]

try:
    import folder_paths  # type: ignore[import-not-found]
except ImportError:
    folder_paths = None

try:
    import comfy.utils  # type: ignore[import-not-found]
except ImportError:
    comfy = None  # type: ignore[assignment]

try:
    from .wanyou_client import (
        KEY_FILE_NAME,
        build_video_request,
        download_audio_bytes,
        download_video_bytes,
        extract_audio_url,
        extract_video_url,
        fetch_model_catalog,
        find_catalog_entry,
        generate_music,
        generate_or_edit_image,
        get_model_names,
        parse_reference_urls,
        pil_to_jpeg_base64,
        poll_audio_until_complete,
        poll_video_until_complete,
        query_audio_task,
        query_video_task,
        resolve_api_key,
        submit_and_poll_audio,
        submit_and_poll_video,
    )
except ImportError:
    from wanyou_client import (
        KEY_FILE_NAME,
        build_video_request,
        download_audio_bytes,
        download_video_bytes,
        extract_audio_url,
        extract_video_url,
        fetch_model_catalog,
        find_catalog_entry,
        generate_music,
        generate_or_edit_image,
        get_model_names,
        parse_reference_urls,
        pil_to_jpeg_base64,
        poll_audio_until_complete,
        poll_video_until_complete,
        query_audio_task,
        query_video_task,
        resolve_api_key,
        submit_and_poll_audio,
        submit_and_poll_video,
    )

CATEGORY = "WanYou API (lxmone.xyz)"


def _candidate_key_paths() -> List[str]:
    """Candidate locations for lxmone_api_key.txt (ComfyUI user folder first, then pack folder)."""
    paths: List[str] = []
    if folder_paths is not None and hasattr(folder_paths, "get_user_directory"):
        try:
            user_dir = folder_paths.get_user_directory()
            if user_dir:
                paths.append(os.path.join(user_dir, KEY_FILE_NAME))
        except Exception:
            pass
    paths.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), KEY_FILE_NAME))
    return paths


def _tensor_to_pil_list(image_tensor: Any) -> List[Image.Image]:
    """Convert a ComfyUI IMAGE tensor [B, H, W, C] (float32 0..1) into PIL Images."""
    if image_tensor is None:
        return []
    arr = image_tensor.detach().cpu().numpy() if hasattr(image_tensor, "detach") else np.asarray(image_tensor)
    if arr.ndim == 3:
        arr = np.expand_dims(arr, axis=0)
    images: List[Image.Image] = []
    for frame in arr:
        clipped = np.clip(frame * 255.0, 0, 255).astype(np.uint8)
        images.append(Image.fromarray(clipped).convert("RGB"))
    return images


def _pil_list_to_tensor(images: List[Image.Image]) -> Any:
    if not images:
        images = [Image.new("RGB", (512, 512), color=(18, 20, 28))]
    arrays = [np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0 for img in images]
    stacked = np.stack(arrays, axis=0)
    if torch is not None:
        return torch.from_numpy(stacked)
    return stacked


def _get_video_output_dir() -> str:
    if folder_paths is not None and hasattr(folder_paths, "get_output_directory"):
        out_dir = os.path.join(folder_paths.get_output_directory(), "wanyou_videos")
    else:
        out_dir = os.path.join(os.getcwd(), "output", "wanyou_videos")
    os.makedirs(out_dir, exist_ok=True)
    return out_dir


def _get_audio_output_dir() -> str:
    if folder_paths is not None and hasattr(folder_paths, "get_output_directory"):
        out_dir = os.path.join(folder_paths.get_output_directory(), "wanyou_audio")
    else:
        out_dir = os.path.join(os.getcwd(), "output", "wanyou_audio")
    os.makedirs(out_dir, exist_ok=True)
    return out_dir


def _save_audio_bytes(audio_bytes: bytes, task_id: str, model_name: str, ext: str = "mp3") -> str:
    out_dir = _get_audio_output_dir()
    safe_model = "".join(c if c.isalnum() or c in "-_." else "_" for c in model_name)[:32]
    safe_task = "".join(c if c.isalnum() or c in "-_" else "_" for c in (task_id or "sync"))[:40]
    safe_ext = ext.lstrip(".") or "mp3"
    audio_path = os.path.join(out_dir, f"{safe_model}_{safe_task}_{int(time.time())}.{safe_ext}")
    with open(audio_path, "wb") as fh:
        fh.write(audio_bytes)
    return audio_path


def _extract_preview_frames(video_path: str, max_frames: int = 16) -> Tuple[List[Image.Image], Image.Image]:
    """Extract evenly sampled preview frames + final frame in pure Python."""
    # 1. Try PyAV (shipped with standard ComfyUI environments)
    try:
        import av  # type: ignore[import-not-found]

        decoded: List[Image.Image] = []
        with av.open(video_path) as container:
            stream = next((s for s in container.streams if s.type == "video"), None)
            if stream is not None:
                for frame in container.decode(stream):
                    decoded.append(frame.to_image().convert("RGB"))
        if decoded:
            total = len(decoded)
            indices = sorted(set(int(i) for i in np.linspace(0, max(0, total - 1), min(max_frames, total))))
            sampled = [decoded[idx] for idx in indices]
            return sampled, decoded[-1]
    except Exception:
        pass

    # 2. Try OpenCV if available
    try:
        import cv2  # type: ignore[import-not-found]

        cap = cv2.VideoCapture(video_path)
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        frames: List[Image.Image] = []
        if total > 0:
            indices = sorted(set(int(i) for i in np.linspace(0, max(0, total - 1), min(max_frames, total))))
            for idx in indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ok, bgr = cap.read()
                if ok and bgr is not None:
                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    frames.append(Image.fromarray(rgb))
        cap.release()
        if frames:
            return frames, frames[-1]
    except Exception:
        pass

    # 3. Try imageio.v3 if available
    try:
        import imageio.v3 as iio  # type: ignore[import-not-found]

        raw_frames = list(iio.imiter(video_path))
        if raw_frames:
            total = len(raw_frames)
            indices = sorted(set(int(i) for i in np.linspace(0, max(0, total - 1), min(max_frames, total))))
            sampled = [Image.fromarray(np.asarray(raw_frames[idx], dtype=np.uint8)).convert("RGB") for idx in indices]
            last_img = Image.fromarray(np.asarray(raw_frames[-1], dtype=np.uint8)).convert("RGB")
            return sampled, last_img
    except Exception:
        pass

    # 4. Graceful fallback placeholder if no local video decoder is installed
    placeholder = Image.new("RGB", (640, 360), color=(20, 24, 34))
    return [placeholder], placeholder


def _save_video_and_extract(
    video_bytes: bytes,
    task_id: str,
    model_name: str,
) -> Tuple[str, Any, Any]:
    out_dir = _get_video_output_dir()
    safe_model = "".join(c if c.isalnum() or c in "-_." else "_" for c in model_name)[:32]
    safe_task = "".join(c if c.isalnum() or c in "-_" else "_" for c in task_id)[:40]
    filename = f"{safe_model}_{safe_task}_{int(time.time())}.mp4"
    video_path = os.path.join(out_dir, filename)
    with open(video_path, "wb") as fh:
        fh.write(video_bytes)

    frames, last_img = _extract_preview_frames(video_path)
    return video_path, _pil_list_to_tensor(frames), _pil_list_to_tensor([last_img])


class WanYouVideoGenerate:
    """Generate AI videos with Seedance 2.5, Wan 3.0, MiniMax H3, Kling 4.5, PixVerse V7, HappyWan via lxmone.xyz."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        video_models = get_model_names("video")
        return {
            "required": {
                "model": (video_models, {"default": video_models[0]}),
                "prompt": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "Using @image1 as reference, preserve subject appearance and outfit consistency with a smooth, steady camera push-in and natural cinematic lighting",
                    },
                ),
                "aspect_ratio": (["9:16", "16:9", "1:1", "4:3", "3:4", "21:9"], {"default": "9:16"}),
                "resolution": (["720p", "360p", "480p", "1080p", "2K", "4K"], {"default": "720p"}),
                "duration": ("INT", {"default": 8, "min": 1, "max": 60, "step": 1}),
            },
            "optional": {
                "reference_image": ("IMAGE",),
                "last_frame_image": ("IMAGE",),
                "reference_urls": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "",
                        "placeholder": "Optional HTTPS image/video/audio URLs (one per line, prefix video:/audio: if needed)",
                    },
                ),
                "api_key": (
                    "STRING",
                    {
                        "default": "",
                        "placeholder": "sk-... (or save in ComfyUI/user/lxmone_api_key.txt; get key at https://lxmone.xyz/)",
                    },
                ),
                "model_override": (
                    "STRING",
                    {"default": "", "placeholder": "Optional exact model ID override from lxmone.xyz/model-plaza"},
                ),
            },
        }

    RETURN_TYPES = ("IMAGE", "IMAGE", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("preview_frames", "last_frame", "video_path", "video_url", "task_id")
    FUNCTION = "generate"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True

    def generate(
        self,
        model: str,
        prompt: str,
        aspect_ratio: str,
        resolution: str,
        duration: int,
        reference_image: Any = None,
        last_frame_image: Any = None,
        reference_urls: str = "",
        api_key: str = "",
        model_override: str = "",
    ) -> Tuple[Any, Any, str, str, str]:
        resolved_key = resolve_api_key(api_key, key_paths=_candidate_key_paths())
        active_model = model_override.strip() or model
        catalog_entry = find_catalog_entry(active_model)

        pil_refs = _tensor_to_pil_list(reference_image)
        b64_refs = [pil_to_jpeg_base64(img) for img in pil_refs]

        last_frame_pils = _tensor_to_pil_list(last_frame_image)
        last_frame_b64 = pil_to_jpeg_base64(last_frame_pils[0]) if last_frame_pils else None

        img_urls, vid_urls, aud_urls = parse_reference_urls(reference_urls)
        endpoint_path, payload = build_video_request(
            model_name=active_model,
            catalog_entry=catalog_entry,
            prompt=prompt,
            duration=duration,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            image_b64_list=b64_refs,
            image_url_list=img_urls,
            video_url_list=vid_urls,
            audio_url_list=aud_urls,
            last_frame_b64=last_frame_b64,
        )

        pbar = comfy.utils.ProgressBar(100) if comfy is not None else None

        def _on_progress(current: int, total: int) -> None:
            if pbar is not None:
                pbar.update_absolute(current, total)

        task_id, _task_data, video_bytes, video_url = submit_and_poll_video(
            endpoint_path=endpoint_path,
            payload=payload,
            api_key=resolved_key,
            progress_callback=_on_progress,
        )
        video_path, frames_tensor, last_frame_tensor = _save_video_and_extract(
            video_bytes=video_bytes,
            task_id=task_id,
            model_name=active_model,
        )
        return frames_tensor, last_frame_tensor, video_path, video_url, task_id


class WanYouImageGenerate:
    """Generate or multi-image edit with GPT Image 2.6, Seedream 5.5, Nano Banana 3 via lxmone.xyz."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        image_models = get_model_names("image")
        return {
            "required": {
                "model": (image_models, {"default": image_models[0]}),
                "prompt": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "Three-view character turnaround sheet of the same subject on a neutral light-gray studio backdrop, soft even lighting, photorealistic cinematic detail",
                    },
                ),
                "size": (["1024x1024", "1536x1024", "1024x1536", "2048x2048"], {"default": "1024x1024"}),
            },
            "optional": {
                "image_1": ("IMAGE",),
                "image_2": ("IMAGE",),
                "image_3": ("IMAGE",),
                "api_key": (
                    "STRING",
                    {
                        "default": "",
                        "placeholder": "sk-... (or save in ComfyUI/user/lxmone_api_key.txt; get key at https://lxmone.xyz/)",
                    },
                ),
                "model_override": ("STRING", {"default": ""}),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("image", "image_url")
    FUNCTION = "generate"
    CATEGORY = CATEGORY

    def generate(
        self,
        model: str,
        prompt: str,
        size: str,
        image_1: Any = None,
        image_2: Any = None,
        image_3: Any = None,
        api_key: str = "",
        model_override: str = "",
    ) -> Tuple[Any, str]:
        resolved_key = resolve_api_key(api_key, key_paths=_candidate_key_paths())
        active_model = model_override.strip() or model

        sources: List[Image.Image] = []
        for tensor in (image_1, image_2, image_3):
            pils = _tensor_to_pil_list(tensor)
            if pils:
                sources.append(pils[0])

        pil_out, img_url = generate_or_edit_image(
            model_name=active_model,
            prompt=prompt,
            api_key=resolved_key,
            size=size,
            source_images=sources,
        )
        return _pil_list_to_tensor([pil_out]), img_url


class WanYouVideoQuery:
    """Resume polling and download an existing lxmone.xyz video task by task_id without re-billing."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "task_id": ("STRING", {"default": ""}),
                "wait_until_complete": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "api_key": (
                    "STRING",
                    {
                        "default": "",
                        "placeholder": "sk-... (or save in ComfyUI/user/lxmone_api_key.txt)",
                    },
                ),
            },
        }

    RETURN_TYPES = ("IMAGE", "IMAGE", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("preview_frames", "last_frame", "video_path", "video_url", "status_json")
    FUNCTION = "query"
    CATEGORY = CATEGORY

    def query(
        self,
        task_id: str,
        wait_until_complete: bool = True,
        api_key: str = "",
    ) -> Tuple[Any, Any, str, str, str]:
        tid = task_id.strip()
        if not tid:
            raise ValueError("task_id is required")
        resolved_key = resolve_api_key(api_key, key_paths=_candidate_key_paths())
        if wait_until_complete:
            task_data = poll_video_until_complete(task_id=tid, api_key=resolved_key)
        else:
            task_data = query_video_task(task_id=tid, api_key=resolved_key)

        status = str(task_data.get("status", "")).lower()
        video_url = extract_video_url(task_data)
        if status in ("completed", "succeeded"):
            video_bytes = download_video_bytes(
                task_id=tid,
                api_key=resolved_key,
                direct_url=video_url,
            )
            video_path, frames_t, last_t = _save_video_and_extract(
                video_bytes=video_bytes,
                task_id=tid,
                model_name="query",
            )
            return frames_t, last_t, video_path, video_url, json.dumps(task_data, ensure_ascii=False, indent=2)

        placeholder = _pil_list_to_tensor([])
        return placeholder, placeholder, "", video_url, json.dumps(task_data, ensure_ascii=False, indent=2)


class WanYouModelCatalog:
    """List live available video/image/LLM models from lxmone.xyz (no API key required)."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "purpose_filter": (["video", "image", "audio", "language", "all"], {"default": "video"}),
            },
        }

    RETURN_TYPES = ("STRING", "INT")
    RETURN_NAMES = ("catalog_markdown", "model_count")
    FUNCTION = "list_models"
    CATEGORY = CATEGORY

    def list_models(self, purpose_filter: str = "video") -> Tuple[str, int]:
        models = fetch_model_catalog(force_refresh=True)
        if purpose_filter != "all":
            models = [m for m in models if m.get("purpose") == purpose_filter]
        lines = [
            "| Model ID | Purpose | Protocol | Resolutions | Duration |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
        for m in models:
            caps = m.get("capabilities") or {}
            res = "/".join(caps.get("resolutions") or []) or "-"
            fixed = caps.get("fixed_seconds") or []
            if fixed:
                dur = f"{'/'.join(str(x) for x in fixed)}s"
            elif caps.get("min_seconds") or caps.get("max_seconds"):
                dur = f"{caps.get('min_seconds', '')}-{caps.get('max_seconds', '')}s"
            else:
                dur = "-"
            lines.append(
                f"| `{m.get('name', '')}` | {m.get('purpose', '')} | `{m.get('protocol_id', '')}` | {res} | {dur} |"
            )
        return "\n".join(lines), len(models)


class WanYouAudioGenerate:
    """Generate speech, dubbing, or TTS via lxmone.xyz (seed-tts-3.0, seed-audio-1.5, gemini-3.8-flash-tts)."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "model": (["seed-tts-3.0", "seed-audio-1.5", "gemini-3.8-flash-tts"], {"default": "seed-tts-3.0"}),
                "text": ("STRING", {"multiline": True, "default": "Welcome to WanYou API."}),
            },
            "optional": {
                "voice_id": ("STRING", {"default": "", "placeholder": "Optional voice ID or Gemini voiceName"}),
                "reference_urls": ("STRING", {"multiline": True, "default": "", "placeholder": "Optional HTTPS URLs for seed-audio-1.5 (prefix video:/audio:/image:)"}),
                "callback_url": ("STRING", {"default": "", "placeholder": "Optional HTTPS callback URL (async models)"}),
                "wait_until_complete": ("BOOLEAN", {"default": True}),
                "api_key": ("STRING", {"default": "", "placeholder": "sk-... (or save in ComfyUI/user/lxmone_api_key.txt)"}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("audio_path", "audio_url", "task_id", "status_json")
    FUNCTION = "generate"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True

    def generate(
        self,
        model: str,
        text: str,
        voice_id: str = "",
        reference_urls: str = "",
        callback_url: str = "",
        wait_until_complete: bool = True,
        api_key: str = "",
    ) -> Tuple[str, str, str, str]:
        resolved_key = resolve_api_key(api_key, key_paths=_candidate_key_paths())
        img_urls, vid_urls, aud_urls = parse_reference_urls(reference_urls)
        task_id, meta, audio_bytes, audio_url, ext = submit_and_poll_audio(
            model_name=model,
            text=text,
            api_key=resolved_key,
            voice_id=voice_id,
            reference_images=img_urls,
            reference_videos=vid_urls,
            reference_audios=aud_urls,
            callback_url=callback_url,
            wait_until_complete=wait_until_complete,
        )
        audio_path = _save_audio_bytes(audio_bytes, task_id, model, ext=ext) if audio_bytes else ""
        return audio_path, audio_url, task_id, json.dumps(meta, ensure_ascii=False, indent=2)


class WanYouAudioQuery:
    """Query and download an existing async audio/TTS task by task_id without re-billing."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "task_id": ("STRING", {"default": ""}),
                "wait_until_complete": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "api_key": ("STRING", {"default": "", "placeholder": "sk-... (or save in ComfyUI/user/lxmone_api_key.txt)"}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("audio_path", "audio_url", "status_json")
    FUNCTION = "query"
    CATEGORY = CATEGORY

    def query(
        self,
        task_id: str,
        wait_until_complete: bool = True,
        api_key: str = "",
    ) -> Tuple[str, str, str]:
        tid = task_id.strip()
        if not tid:
            raise ValueError("task_id is required")
        resolved_key = resolve_api_key(api_key, key_paths=_candidate_key_paths())
        task_data = (
            poll_audio_until_complete(task_id=tid, api_key=resolved_key)
            if wait_until_complete
            else query_audio_task(task_id=tid, api_key=resolved_key)
        )
        status = str(task_data.get("status", "")).lower()
        audio_url = extract_audio_url(task_data)
        audio_path = ""
        if status in ("completed", "succeeded"):
            raw = download_audio_bytes(task_id=tid, api_key=resolved_key, direct_url=audio_url)
            audio_path = _save_audio_bytes(raw, tid, "audio_query", ext="mp3")
        return audio_path, audio_url, json.dumps(task_data, ensure_ascii=False, indent=2)


class WanYouMusicGenerate:
    """Generate full AI music synchronously via lxmone.xyz (minimax-music-3 / suno-v5.5, 600s timeout, no retry)."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "model": (["suno-v5.5", "minimax-music-3"], {"default": "suno-v5.5"}),
                "prompt": ("STRING", {"multiline": True, "default": "Warm ambient synthwave underscore for a sci-fi trailer"}),
            },
            "optional": {
                "instrumental": ("BOOLEAN", {"default": False}),
                "tags": ("STRING", {"default": ""}),
                "title": ("STRING", {"default": ""}),
                "api_key": ("STRING", {"default": "", "placeholder": "sk-... (or save in ComfyUI/user/lxmone_api_key.txt)"}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("content", "response_json")
    FUNCTION = "generate"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True

    def generate(
        self,
        model: str,
        prompt: str,
        instrumental: bool = False,
        tags: str = "",
        title: str = "",
        api_key: str = "",
    ) -> Tuple[str, str]:
        resolved_key = resolve_api_key(api_key, key_paths=_candidate_key_paths())
        content, body = generate_music(
            model_name=model,
            prompt=prompt,
            api_key=resolved_key,
            instrumental=instrumental,
            tags=tags,
            title=title,
        )
        return content, json.dumps(body, ensure_ascii=False, indent=2)


NODE_CLASS_MAPPINGS = {
    "WanYouVideoGenerate": WanYouVideoGenerate,
    "WanYouImageGenerate": WanYouImageGenerate,
    "WanYouVideoQuery": WanYouVideoQuery,
    "WanYouAudioGenerate": WanYouAudioGenerate,
    "WanYouAudioQuery": WanYouAudioQuery,
    "WanYouMusicGenerate": WanYouMusicGenerate,
    "WanYouModelCatalog": WanYouModelCatalog,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "WanYouVideoGenerate": "WanYou Video Generate (Seedance / Wan / H3 / Kling)",
    "WanYouImageGenerate": "WanYou Image Generate & Edit",
    "WanYouVideoQuery": "WanYou Video Task Query & Download",
    "WanYouAudioGenerate": "WanYou Audio & TTS Generate",
    "WanYouAudioQuery": "WanYou Audio Task Query & Download",
    "WanYouMusicGenerate": "WanYou Music Generate (Suno / MiniMax)",
    "WanYouModelCatalog": "WanYou Live Model Catalog",
}
