"""ComfyUI node definitions for WanYou Multimodal Video & Image API (lxmone.xyz)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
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
        DEFAULT_BASE_URL,
        build_video_request,
        download_video_bytes,
        extract_video_url,
        fetch_model_catalog,
        find_catalog_entry,
        generate_or_edit_image,
        get_model_names,
        parse_reference_urls,
        pil_to_jpeg_base64,
        poll_video_until_complete,
        query_video_task,
        resolve_api_key,
        submit_and_poll_video,
    )
except ImportError:
    from wanyou_client import (
        DEFAULT_BASE_URL,
        build_video_request,
        download_video_bytes,
        extract_video_url,
        fetch_model_catalog,
        find_catalog_entry,
        generate_or_edit_image,
        get_model_names,
        parse_reference_urls,
        pil_to_jpeg_base64,
        poll_video_until_complete,
        query_video_task,
        resolve_api_key,
        submit_and_poll_video,
    )

CATEGORY = "WanYou API (lxmone.xyz)"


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


def _extract_preview_frames(video_path: str, max_frames: int = 16) -> Tuple[List[Image.Image], Image.Image]:
    """Extract evenly sampled preview frames + final frame for seamless shot chaining."""
    # 1. Try OpenCV if available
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

    # 2. Try ffmpeg CLI fallback
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                pattern = os.path.join(tmp, "frame_%03d.jpg")
                subprocess.run(
                    [ffmpeg_bin, "-y", "-i", video_path, "-vf", "fps=1", "-vframes", str(max_frames), pattern],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
                files = sorted(f for f in os.listdir(tmp) if f.endswith(".jpg"))
                frames = [Image.open(os.path.join(tmp, f)).convert("RGB") for f in files]
                if frames:
                    return frames, frames[-1]
        except Exception:
            pass

    # 3. Graceful fallback placeholder if no local video decoder is installed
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
    """Generate AI videos with Seedance 2.5, Wan 3.0, MiniMax H3, Kling 4.0 via lxmone.xyz."""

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
                        "default": "以 @image1 为参考，保持主体外观一致，镜头缓慢平稳推进，自然光影质感",
                    },
                ),
                "aspect_ratio": (["9:16", "16:9", "1:1", "4:3", "3:4", "21:9"], {"default": "9:16"}),
                "resolution": (["720p", "480p", "1080p", "2K"], {"default": "720p"}),
                "duration": ("INT", {"default": 8, "min": 2, "max": 30, "step": 1}),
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
                        "placeholder": "sk-... (or set env LXMONE_API_KEY; get key at https://lxmone.xyz/)",
                    },
                ),
                "base_url": ("STRING", {"default": DEFAULT_BASE_URL}),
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
        base_url: str = DEFAULT_BASE_URL,
        model_override: str = "",
    ) -> Tuple[Any, Any, str, str, str]:
        resolved_key = resolve_api_key(api_key)
        active_model = model_override.strip() or model
        catalog_entry = find_catalog_entry(active_model, base_url=base_url)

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
            base_url=base_url,
            progress_callback=_on_progress,
        )
        video_path, frames_tensor, last_frame_tensor = _save_video_and_extract(
            video_bytes=video_bytes,
            task_id=task_id,
            model_name=active_model,
        )
        return frames_tensor, last_frame_tensor, video_path, video_url, task_id


class WanYouImageGenerate:
    """Generate or multi-image edit with GPT Image 2, Seedream 5.0 Pro, Nano Banana via lxmone.xyz."""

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
                        "default": "同一人物三视图角色设定卡，中性浅灰摄影棚背景，均匀柔光，高清电影写实质感",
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
                        "placeholder": "sk-... (or set env LXMONE_API_KEY; get key at https://lxmone.xyz/)",
                    },
                ),
                "base_url": ("STRING", {"default": DEFAULT_BASE_URL}),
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
        base_url: str = DEFAULT_BASE_URL,
        model_override: str = "",
    ) -> Tuple[Any, str]:
        resolved_key = resolve_api_key(api_key)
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
            base_url=base_url,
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
                "api_key": ("STRING", {"default": ""}),
                "base_url": ("STRING", {"default": DEFAULT_BASE_URL}),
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
        base_url: str = DEFAULT_BASE_URL,
    ) -> Tuple[Any, Any, str, str, str]:
        tid = task_id.strip()
        if not tid:
            raise ValueError("task_id is required")
        resolved_key = resolve_api_key(api_key)
        if wait_until_complete:
            task_data = poll_video_until_complete(task_id=tid, api_key=resolved_key, base_url=base_url)
        else:
            task_data = query_video_task(task_id=tid, api_key=resolved_key, base_url=base_url)

        status = str(task_data.get("status", "")).lower()
        video_url = extract_video_url(task_data)
        if status in ("completed", "succeeded"):
            video_bytes = download_video_bytes(
                task_id=tid,
                api_key=resolved_key,
                base_url=base_url,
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
                "purpose_filter": (["video", "image", "language", "all"], {"default": "video"}),
            },
            "optional": {
                "base_url": ("STRING", {"default": DEFAULT_BASE_URL}),
            },
        }

    RETURN_TYPES = ("STRING", "INT")
    RETURN_NAMES = ("catalog_markdown", "model_count")
    FUNCTION = "list_models"
    CATEGORY = CATEGORY

    def list_models(self, purpose_filter: str = "video", base_url: str = DEFAULT_BASE_URL) -> Tuple[str, int]:
        models = fetch_model_catalog(base_url=base_url, force_refresh=True)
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


NODE_CLASS_MAPPINGS = {
    "WanYouVideoGenerate": WanYouVideoGenerate,
    "WanYouImageGenerate": WanYouImageGenerate,
    "WanYouVideoQuery": WanYouVideoQuery,
    "WanYouModelCatalog": WanYouModelCatalog,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "WanYouVideoGenerate": "WanYou Video Generate · 万有引力视频生成 (Seedance/Wan/H3)",
    "WanYouImageGenerate": "WanYou Image Generate/Edit · 万有引力生图与多图编辑",
    "WanYouVideoQuery": "WanYou Video Query · 万有引力视频任务查询与下载",
    "WanYouModelCatalog": "WanYou Model Catalog · 万有引力在线模型目录",
}
