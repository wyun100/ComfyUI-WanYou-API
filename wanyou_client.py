"""Protocol-aware client for the lxmone.xyz multimodal video & image API gateway.

Protocol rules align with https://lxmone.xyz/docs/ and its live catalog endpoint
GET https://lxmone.xyz/api/v1/docs/model-catalog.
"""

from __future__ import annotations

import base64
import io
import ipaddress
import os
import re
import socket
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse, urlsplit

import requests
from PIL import Image

API_ORIGIN = "https://lxmone.xyz"
DEFAULT_BASE_URL = f"{API_ORIGIN}/v1"
CATALOG_URL = f"{API_ORIGIN}/api/v1/docs/model-catalog"
KEY_FILE_NAME = "lxmone_api_key.txt"
USER_AGENT = "comfyui-wanyou-api/0.1.4"
CATALOG_CACHE_TTL_SEC = 60.0
_TASK_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_API_SESSION = requests.Session()
_API_SESSION.headers.update({"User-Agent": USER_AGENT})

NATIVE_ASSETS_MODELS = frozenset({
    "seedance2.5-480",
    "seedance2.5-480s",
    "seedance2.5-720",
    "seedance2.5-720s",
    "seedance2.5-720c",
})

GROK_VIDEO_MODELS = frozenset({
    "grok-imagine-video-1.5-fast",
    "grok-imagine-video-1.5-lite",
    "grok-imagine-video-1.5（按次）",
})

MEGABY_MODELS = frozenset({
    "kling-4.0",
    "seedance2.5d",
})

URL_ONLY_SEEDANCE_MODELS = frozenset({
    "sd2.0-fast",
    "seedance2.0-fast",
    "seedance2.0-933",
})

URL_ONLY_REFERENCE_MODELS = frozenset({
    "kling-4.0",
    "kling-video-v4",
    "wan3-720",
    "minimax-h3",
    "seedance2.5-1",
    "seedance2.5-w",
    "wan-3.0",
    "seedance2.5v",
    "seedance2.5-480p-w",
    "seedance2.5-720p-w",
    "seedance2.5-1080p-w",
    "seedance2.5d",
    "sd2.0-fast",
    "seedance2.0-fast",
    "seedance2.0-933",
})

H3_TIER_MODELS = frozenset({
    "minimax-h3-8s",
    "minimax-h3-15s",
    "minimax-h3-20s",
    "minimax-h3-30s",
})

FALLBACK_VIDEO_MODELS: List[Dict[str, Any]] = [
    {"name": "seedance2.5-720s", "purpose": "video", "family": "seedance", "protocol_id": "async-video-videos", "available": True, "description": "Seedance 2.5 720p multimodal reference video (base64 & URL assets)", "capabilities": {"resolutions": ["720p"], "min_seconds": 5, "max_seconds": 30, "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "reference_images": True, "reference_videos": True, "reference_audios": True, "audio_output": True}},
    {"name": "seedance2.5-480s", "purpose": "video", "family": "seedance", "protocol_id": "async-video-videos", "available": True, "description": "Seedance 2.5 480p fast reference video", "capabilities": {"resolutions": ["480p"], "min_seconds": 5, "max_seconds": 30, "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "reference_images": True, "reference_videos": True, "reference_audios": True, "audio_output": True}},
    {"name": "seedance2.5-720c", "purpose": "video", "family": "seedance", "protocol_id": "async-video-videos", "available": True, "description": "Seedance 2.5 480p + AI MediaKit 720p super-resolution", "capabilities": {"resolutions": ["720p"], "min_seconds": 4, "max_seconds": 30, "aspect_ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16"], "reference_images": True, "reference_videos": True, "reference_audios": True, "audio_output": True}},
    {"name": "wan3.0-video", "purpose": "video", "family": "wan", "protocol_id": "async-video-videos", "available": True, "description": "Alibaba Wan 3.0 multimodal video generation", "capabilities": {"resolutions": ["480p", "720p", "1080p"], "min_seconds": 4, "max_seconds": 30, "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4", "auto"], "reference_images": True, "reference_videos": True, "reference_audios": True, "param_aliases": True}},
    {"name": "wan3.0-video-s", "purpose": "video", "family": "wan", "protocol_id": "async-video-videos", "available": True, "description": "Alibaba Wan 3.0 standard video generation", "capabilities": {"resolutions": ["480p", "720p", "1080p"], "min_seconds": 4, "max_seconds": 30, "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4", "auto"], "reference_images": True, "reference_audios": True, "param_aliases": True}},
    {"name": "minimax-h3-8s", "purpose": "video", "family": "minimax-h3", "protocol_id": "async-video-videos", "available": True, "description": "MiniMax H3 native audio-video (2-8s, supports first/last frame)", "capabilities": {"resolutions": ["480p", "720p", "1080p", "2K"], "min_seconds": 2, "max_seconds": 8, "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "reference_images": True, "reference_videos": True, "reference_audios": True, "param_aliases": True}},
    {"name": "minimax-h3-15s", "purpose": "video", "family": "minimax-h3", "protocol_id": "async-video-videos", "available": True, "description": "MiniMax H3 native audio-video (2-15s, 720p)", "capabilities": {"resolutions": ["720p"], "min_seconds": 2, "max_seconds": 15, "aspect_ratios": ["16:9", "9:16"], "reference_images": True, "reference_videos": True, "reference_audios": True, "param_aliases": True}},
    {"name": "minimax-h3-30s", "purpose": "video", "family": "minimax-h3", "protocol_id": "async-video-videos", "available": True, "description": "MiniMax H3 30s two-segment audio-video", "capabilities": {"resolutions": ["720p"], "fixed_seconds": [30], "aspect_ratios": ["16:9", "9:16"], "reference_images": True, "reference_videos": True, "reference_audios": True, "param_aliases": True}},
    {"name": "seedance2.5h", "purpose": "video", "family": "seedance", "protocol_id": "async-video-videos", "available": True, "description": "Seedance 2.5 high-res video", "capabilities": {"resolutions": ["480p", "720p", "1080p", "4K"], "min_seconds": 4, "max_seconds": 30, "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "reference_images": True, "reference_videos": True, "reference_audios": True, "param_aliases": True}},
    {"name": "seedance2.5d", "purpose": "video", "family": "seedance", "protocol_id": "async-video-videos", "available": True, "description": "Seedance 2.5 URL reference video", "capabilities": {"resolutions": ["480p", "720p", "1080p"], "min_seconds": 4, "max_seconds": 30, "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "adaptive"], "reference_images": True, "reference_videos": True, "reference_audios": True}},
    {"name": "wan3-720", "purpose": "video", "family": "wan", "protocol_id": "async-video-videos", "available": True, "description": "Wan 3.0 720p (15-30s, URL references)", "capabilities": {"resolutions": ["720p"], "min_seconds": 15, "max_seconds": 30, "aspect_ratios": ["16:9", "9:16", "1:1"], "reference_images": True, "reference_videos": True, "reference_audios": True}},
    {"name": "kling-4.0", "purpose": "video", "family": "kling", "protocol_id": "async-video-videos", "available": True, "description": "Kling 4.0 (3-30s, URL references)", "capabilities": {"resolutions": ["720p", "1080p"], "min_seconds": 3, "max_seconds": 30, "aspect_ratios": ["16:9", "9:16", "1:1"], "reference_images": True, "reference_videos": True, "reference_audios": True}},
    {"name": "omni-flash-720p", "purpose": "video", "family": "omni-flash", "protocol_id": "async-video-videos", "available": True, "description": "Omni Flash 720p fast video", "capabilities": {"resolutions": ["720p"], "min_seconds": 4, "max_seconds": 15, "aspect_ratios": ["16:9", "9:16", "1:1"], "reference_images": True}},
    {"name": "grok-imagine-video-1.5-fast", "purpose": "video", "family": "grok-video", "protocol_id": "async-video-generations", "available": True, "description": "Grok Imagine Video 1.5 Fast (Protocol B, URL references)", "capabilities": {"resolutions": ["720p"], "min_seconds": 4, "max_seconds": 15, "aspect_ratios": ["16:9", "9:16", "1:1"], "reference_images": True}},
]

FALLBACK_IMAGE_MODELS: List[Dict[str, Any]] = [
    {"name": "gpt-image-2", "purpose": "image", "family": "gpt-image", "protocol_id": "openai-images", "available": True, "description": "GPT Image 2 generation & multi-image editing", "capabilities": {"reference_images": True}},
    {"name": "gpt-image-2.6", "purpose": "image", "family": "gpt-image", "protocol_id": "openai-images", "available": True, "description": "GPT Image 2.6 generation & editing", "capabilities": {"reference_images": True}},
    {"name": "gpt-image-2a", "purpose": "image", "family": "gpt-image", "protocol_id": "openai-images", "available": True, "description": "GPT Image 2A (1K/2K/4K, multipart edit)", "capabilities": {"reference_images": True}},
    {"name": "gpt-image-2.5-flare", "purpose": "image", "family": "gpt-image", "protocol_id": "openai-images", "available": True, "description": "GPT Image 2.5 Flare fast image generation", "capabilities": {"reference_images": True}},
    {"name": "seedream-5.0-pro", "purpose": "image", "family": "seedream", "protocol_id": "openai-images", "available": True, "description": "Seedream 5.0 Pro (up to 10 reference images)", "capabilities": {"reference_images": True, "max_reference_images": 10}},
    {"name": "nana-banana-2.1", "purpose": "image", "family": "nano-banana", "protocol_id": "openai-images", "available": True, "description": "Nano Banana 2.1 image generation & editing", "capabilities": {"reference_images": True}},
]

_CATALOG_CACHE: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}


def normalize_base_url(_base_url: Optional[str] = None) -> str:
    """API calls are strictly pinned to https://lxmone.xyz/v1 to prevent workflow SSRF & key exfiltration."""
    return DEFAULT_BASE_URL


def catalog_url_from_base(_base_url: Optional[str] = None) -> str:
    return CATALOG_URL


def default_key_file_paths(extra_paths: Optional[List[str]] = None) -> List[str]:
    paths: List[str] = []
    for p in extra_paths or []:
        if p and p not in paths:
            paths.append(p)
    repo_key = os.path.join(os.path.dirname(os.path.abspath(__file__)), KEY_FILE_NAME)
    if repo_key not in paths:
        paths.append(repo_key)
    return paths


def resolve_api_key(
    api_key: Optional[str] = None,
    key_paths: Optional[List[str]] = None,
) -> str:
    """Resolve lxmone.xyz API key from explicit node input or local lxmone_api_key.txt (no env reads)."""
    explicit = (api_key or "").strip()
    if explicit:
        return explicit

    candidates = default_key_file_paths(key_paths)
    for path in candidates:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                for raw_line in fh:
                    line = raw_line.strip()
                    if line and not line.startswith("#"):
                        return line
        except OSError:
            continue

    hint_path = candidates[0] if candidates else KEY_FILE_NAME
    raise ValueError(
        f"Missing lxmone.xyz API key. Save your key on one line in '{hint_path}' "
        f"(recommended so shared workflows stay secret-free) or paste it into the node's 'api_key' field. "
        f"Get a key at https://lxmone.xyz/ "
        f"(缺少万有引力 API 密钥，请将密钥单行写入 '{hint_path}' 或填入节点 api_key 字段，获取地址：https://lxmone.xyz/)"
    )


def validate_task_id(task_id: str) -> str:
    tid = (task_id or "").strip()
    if not _TASK_ID_RE.match(tid):
        raise ValueError(
            f"Invalid task_id format: {task_id!r}. Only alphanumeric characters and '._:-' are allowed."
        )
    return tid


def validate_public_https_url(url: str) -> str:
    """Ensure a signed media download URL uses public HTTPS on port 443 and never targets private networks."""
    text = str(url or "").strip()
    parts = urlsplit(text)
    try:
        port = parts.port
    except ValueError as exc:
        raise ValueError(f"Invalid port in media URL: {text!r}") from exc

    host = (parts.hostname or "").strip().lower()
    if (
        parts.scheme != "https"
        or not host
        or parts.username
        or parts.password
        or port not in (None, 443)
    ):
        raise ValueError(
            f"Refused non-HTTPS or unsafe media URL (expected public https:// on port 443): {text!r}"
        )

    try:
        addr_infos = socket.getaddrinfo(host, port or 443, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise ValueError(f"Could not resolve media host {host!r}: {exc}") from exc

    if not addr_infos:
        raise ValueError(f"No IP addresses resolved for media host {host!r}")

    for info in addr_infos:
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            not ip_obj.is_global
            or ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise ValueError(
                f"Refused media download from non-public IP address ({ip_str}) for host {host!r}"
            )
    return text


def download_public_media(
    url: str,
    timeout: float = 300.0,
    max_redirects: int = 3,
) -> bytes:
    """Download public signed media bytes over verified public HTTPS without forwarding API credentials."""
    current = validate_public_https_url(url)
    media_session = requests.Session()
    media_session.headers.update({"User-Agent": USER_AGENT})
    try:
        for _ in range(max_redirects + 1):
            resp = media_session.get(current, timeout=timeout, allow_redirects=False)
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = (resp.headers.get("Location") or "").strip()
                if not loc:
                    raise RuntimeError(f"Media redirect missing Location header (HTTP {resp.status_code})")
                current = validate_public_https_url(urljoin(current, loc))
                continue
            if not resp.ok:
                raise RuntimeError(f"Media download failed (HTTP {resp.status_code}): {resp.text[:300]}")
            return resp.content
        raise RuntimeError(f"Too many redirects while downloading media from {url!r}")
    finally:
        media_session.close()


def fetch_model_catalog(
    base_url: Optional[str] = None,
    timeout: float = 5.0,
    force_refresh: bool = False,
) -> List[Dict[str, Any]]:
    """Fetch public live model catalog from lxmone.xyz (zero-auth, cached 60s)."""
    url = catalog_url_from_base(base_url)
    now = time.time()
    if not force_refresh and url in _CATALOG_CACHE:
        ts, cached = _CATALOG_CACHE[url]
        if now - ts < CATALOG_CACHE_TTL_SEC:
            return cached

    try:
        resp = _API_SESSION.get(
            url,
            timeout=timeout,
            headers={"Accept": "application/json"},
            allow_redirects=False,
        )
        resp.raise_for_status()
        body = resp.json()
        payload = body.get("data") if isinstance(body, dict) and isinstance(body.get("data"), dict) else body
        raw_models = payload.get("models") if isinstance(payload, dict) else None
        if isinstance(raw_models, list) and raw_models:
            available = [
                m for m in raw_models
                if isinstance(m, dict) and m.get("name") and m.get("available") is True
            ]
            if available:
                _CATALOG_CACHE[url] = (now, available)
                return available
    except Exception:
        pass

    fallback = list(FALLBACK_VIDEO_MODELS) + list(FALLBACK_IMAGE_MODELS)
    _CATALOG_CACHE[url] = (now, fallback)
    return fallback


def get_model_names(purpose: str, base_url: Optional[str] = None) -> List[str]:
    models = fetch_model_catalog(base_url=base_url)
    names = [m["name"] for m in models if m.get("purpose") == purpose]
    if not names:
        fallback = FALLBACK_VIDEO_MODELS if purpose == "video" else FALLBACK_IMAGE_MODELS
        names = [m["name"] for m in fallback]
    # Keep popular flagship models near the top while preserving full live list
    preferred = (
        ["seedance2.5-720s", "seedance2.5-480s", "wan3.0-video", "minimax-h3-8s", "minimax-h3-15s", "kling-4.0"]
        if purpose == "video"
        else ["gpt-image-2", "gpt-image-2.6", "seedream-5.0-pro", "gpt-image-2a", "nana-banana-2.1"]
    )
    ordered = [m for m in preferred if m in names] + [m for m in names if m not in preferred]
    return ordered


def find_catalog_entry(model_name: str, base_url: Optional[str] = None) -> Dict[str, Any]:
    target = (model_name or "").strip().lower()
    for item in fetch_model_catalog(base_url=base_url):
        if str(item.get("name", "")).strip().lower() == target:
            return item
    return {"name": model_name, "protocol_id": "async-video-videos", "capabilities": {}}


def parse_reference_urls(raw_text: Optional[str]) -> Tuple[List[str], List[str], List[str]]:
    """Split newline-separated HTTPS URLs into (images, videos, audios)."""
    images: List[str] = []
    videos: List[str] = []
    audios: List[str] = []
    if not raw_text:
        return images, videos, audios

    for line in raw_text.splitlines():
        item = line.strip()
        if not item:
            continue
        lower = item.lower()
        if lower.startswith("video:"):
            videos.append(item[6:].strip())
        elif lower.startswith("audio:"):
            audios.append(item[6:].strip())
        elif lower.startswith("image:"):
            images.append(item[6:].strip())
        else:
            path = urlparse(item).path.lower()
            if path.endswith((".mp4", ".mov", ".webm", ".mkv")):
                videos.append(item)
            elif path.endswith((".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")):
                audios.append(item)
            else:
                images.append(item)
    return images, videos, audios


def pil_to_jpeg_base64(image: Image.Image, quality: int = 92) -> str:
    rgb = image.convert("RGB")
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def pil_to_png_bytes(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.convert("RGBA").save(buf, format="PNG")
    return buf.getvalue()


def _aspect_to_grok_size(aspect_ratio: str) -> str:
    mapping = {
        "16:9": "1280x720",
        "9:16": "720x1280",
        "1:1": "720x720",
        "4:3": "960x720",
        "3:4": "720x960",
    }
    return mapping.get(aspect_ratio, "1280x720")


def _ensure_seedance_prompt_tags(
    prompt: str,
    image_count: int,
    video_count: int,
    audio_count: int,
) -> str:
    """Seedance 2.5 A-group requires every asset to be referenced as @imageN / @videoN / @audioN."""
    text = (prompt or "").strip()
    missing_refs: List[str] = []
    for idx in range(1, image_count + 1):
        if not re.search(rf"@(image|图)\s*{idx}\b|@(image|图){idx}", text, re.IGNORECASE):
            missing_refs.append(f"@image{idx}")
    for idx in range(1, video_count + 1):
        if not re.search(rf"@(video|视频)\s*{idx}\b|@(video|视频){idx}", text, re.IGNORECASE):
            missing_refs.append(f"@video{idx}")
    for idx in range(1, audio_count + 1):
        if not re.search(rf"@(audio|音频)\s*{idx}\b|@(audio|音频){idx}", text, re.IGNORECASE):
            missing_refs.append(f"@audio{idx}")

    if not missing_refs:
        return text
    prefix = f"以 {'、'.join(missing_refs)} 为参考，"
    return f"{prefix}{text}" if text else f"{prefix}保持主体外观一致并自然运动"


def build_video_request(
    model_name: str,
    catalog_entry: Optional[Dict[str, Any]],
    prompt: str,
    duration: int = 8,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    image_b64_list: Optional[List[str]] = None,
    image_url_list: Optional[List[str]] = None,
    video_url_list: Optional[List[str]] = None,
    audio_url_list: Optional[List[str]] = None,
    last_frame_b64: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Build exact (endpoint_path, payload) matching lxmone.xyz model specifications."""
    name = (model_name or "").strip()
    lower = name.lower()
    entry = catalog_entry or {}
    caps = entry.get("capabilities") or {}
    protocol_id = entry.get("protocol_id") or "async-video-videos"

    img_b64 = list(image_b64_list or [])
    img_urls = list(image_url_list or [])
    vid_urls = list(video_url_list or [])
    aud_urls = list(audio_url_list or [])

    # 1. Seedance 2.5 Native Assets group (seedance2.5-480/480s/720/720s/720c)
    if lower in NATIVE_ASSETS_MODELS:
        assets: List[Dict[str, Any]] = []
        for raw_b64 in img_b64:
            clean_b64 = raw_b64.split(",", 1)[1] if raw_b64.startswith("data:") and "," in raw_b64 else raw_b64
            assets.append({"category": "image", "data_base64": clean_b64})
        for u in img_urls:
            assets.append({"category": "image", "url": u})
        for u in vid_urls:
            assets.append({"category": "video", "url": u})
        for u in aud_urls:
            assets.append({"category": "audio", "url": u})

        visual_count = len(img_b64) + len(img_urls) + len(vid_urls)
        if visual_count == 0:
            raise ValueError(
                f"Model '{name}' only supports reference-to-video and requires at least 1 reference image or video. "
                f"Connect 'reference_image' or provide an image/video URL. "
                f"（模型 {name} 仅支持参考生视频，请连接 reference_image 或填写参考图/参考视频 URL）"
            )

        final_prompt = _ensure_seedance_prompt_tags(
            prompt,
            image_count=len(img_b64) + len(img_urls),
            video_count=len(vid_urls),
            audio_count=len(aud_urls),
        )
        payload: Dict[str, Any] = {
            "model": name,
            "prompt": final_prompt,
            "duration": int(duration),
            "size": aspect_ratio,
            "assets": assets,
        }
        return "/videos", payload

    # 2. Grok Video (Protocol B: /videos/generations, URL-only image refs)
    if lower in GROK_VIDEO_MODELS:
        if img_b64 and not img_urls:
            raise ValueError(
                f"Model '{name}' requires public HTTPS reference image URLs and does not accept inline base64 tensors. "
                f"Provide URLs in 'reference_urls' or switch to a base64-capable model such as 'seedance2.5-720s' or 'wan3.0-video'."
            )
        payload = {
            "model": name,
            "prompt": prompt,
            "seconds": max(4, min(15, int(duration))),
            "size": _aspect_to_grok_size(aspect_ratio),
            "aspect_ratio": aspect_ratio,
        }
        if img_urls:
            role = "first_frame" if lower == "grok-imagine-video-1.5-lite" else "reference_image"
            payload["reference_images"] = [{"url": u, "role": role} for u in img_urls[:7]]
        return "/videos/generations", payload

    # 3. URL-only MegaBy models (kling-4.0, seedance2.5d)
    if lower in MEGABY_MODELS:
        if img_b64 and not img_urls:
            raise ValueError(
                f"Model '{name}' only accepts public HTTPS URLs (no base64). "
                f"Pass public URLs in 'reference_urls' or use 'seedance2.5-720s' / 'wan3.0-video' for direct ComfyUI tensor input."
            )
        payload = {
            "model": name,
            "prompt": prompt,
            "duration": int(duration),
            "resolution": resolution,
            "ratio": aspect_ratio,
        }
        if img_urls:
            payload["referenceImages"] = img_urls
        if vid_urls:
            payload["referenceVideos"] = vid_urls
        if aud_urls:
            payload["referenceAudios"] = aud_urls
        return "/videos", payload

    # 4. URL-only wan3-720 and URL-only Seedance 2.0 routes
    if lower == "wan3-720" or lower in URL_ONLY_SEEDANCE_MODELS:
        if img_b64 and not img_urls:
            raise ValueError(
                f"Model '{name}' only accepts public HTTPS URLs (no base64). "
                f"Pass public URLs in 'reference_urls' or use 'wan3.0-video' / 'seedance2.5-720s' for direct tensor input."
            )
        is_wan = lower == "wan3-720"
        payload = {
            "model": name,
            "prompt": prompt,
            "seconds": max(15, int(duration)) if is_wan else int(duration),
        }
        if is_wan:
            payload["aspect_ratio"] = aspect_ratio
        else:
            payload["ratio"] = aspect_ratio
            if lower != "seedance2.0-933":
                payload["resolution"] = "720p"
        if img_urls:
            payload["reference_image_urls" if is_wan else "image_urls"] = img_urls
        if vid_urls:
            payload["reference_video_urls" if is_wan else "video_urls"] = vid_urls
        if aud_urls:
            payload["reference_audio_urls" if is_wan else "audio_urls"] = aud_urls
        return "/videos", payload

    # Check remaining explicit URL-only models
    if lower in URL_ONLY_REFERENCE_MODELS and img_b64 and not img_urls:
        raise ValueError(
            f"Model '{name}' only accepts public HTTPS reference URLs (base64 is rejected upstream). "
            f"Provide HTTPS URLs in 'reference_urls' or switch to 'seedance2.5-720s', 'wan3.0-video', or 'minimax-h3-8s'."
        )

    # 5. General Protocol A (/videos) & Protocol B (/videos/generations) models
    endpoint = "/videos/generations" if protocol_id == "async-video-generations" else "/videos"
    use_seconds = lower in H3_TIER_MODELS or lower in {"seedance2.5h", "seedance2.5v", "seedance2.5n", "omni-flash-720p"}
    duration_key = "seconds" if use_seconds else ("duration_seconds" if protocol_id == "async-video-generations" else "duration")

    payload = {
        "model": name,
        "prompt": prompt,
        duration_key: int(duration),
        "aspect_ratio": aspect_ratio,
    }
    if resolution:
        payload["resolution"] = resolution

    # Combine inline base64 data URLs + public URLs
    all_images: List[str] = [
        b if b.startswith("data:") else f"data:image/jpeg;base64,{b}" for b in img_b64
    ] + img_urls

    if lower == "minimax-h3-8s" and last_frame_b64 and all_images:
        payload["first_frame"] = all_images[0]
        payload["last_frame"] = (
            last_frame_b64 if last_frame_b64.startswith("data:") else f"data:image/jpeg;base64,{last_frame_b64}"
        )
    elif all_images:
        payload["reference_images"] = all_images

    if vid_urls:
        payload["reference_videos"] = vid_urls
    if aud_urls:
        payload["reference_audios"] = aud_urls
    if caps.get("audio_output") is True:
        payload["generate_audio"] = True

    return endpoint, payload


def extract_task_id(body: Dict[str, Any]) -> str:
    for key in ("id", "task_id", "request_id"):
        val = body.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    data = body.get("data")
    if isinstance(data, dict):
        for key in ("id", "task_id", "request_id"):
            val = data.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    raise RuntimeError(f"Could not find task ID in response: {body}")


def extract_video_url(task_data: Dict[str, Any]) -> str:
    meta = task_data.get("metadata") if isinstance(task_data.get("metadata"), dict) else {}
    for candidate in (
        meta.get("direct_url"),
        task_data.get("video_url"),
        task_data.get("url"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return ""


def query_video_task(
    task_id: str,
    api_key: str,
    base_url: Optional[str] = None,
    timeout: float = 60.0,
) -> Dict[str, Any]:
    safe_tid = validate_task_id(task_id)
    base = normalize_base_url(base_url)
    headers = {"Authorization": f"Bearer {api_key}"}
    resp = _API_SESSION.get(
        f"{base}/videos/{safe_tid}",
        headers=headers,
        timeout=timeout,
        allow_redirects=False,
    )
    if not resp.ok:
        raise RuntimeError(f"Query video task {safe_tid} failed (HTTP {resp.status_code}): {resp.text[:500]}")
    return resp.json()


def download_video_bytes(
    task_id: str,
    api_key: str,
    base_url: Optional[str] = None,
    direct_url: str = "",
    timeout: float = 600.0,
) -> bytes:
    """Download completed MP4 from verified public signed URL or authenticated /v1/videos/{id}/content."""
    safe_tid = validate_task_id(task_id)
    base = normalize_base_url(base_url)
    headers = {"Authorization": f"Bearer {api_key}"}

    if direct_url and direct_url.startswith("https://") and not direct_url.endswith("/content"):
        try:
            data = download_public_media(direct_url, timeout=timeout)
            if len(data) > 1024:
                return data
        except Exception:
            pass

    resp = _API_SESSION.get(
        f"{base}/videos/{safe_tid}/content",
        headers=headers,
        timeout=timeout,
        allow_redirects=False,
    )
    if resp.status_code in (301, 302, 303, 307, 308):
        loc = (resp.headers.get("Location") or "").strip()
        if not loc:
            raise RuntimeError(f"Download video {safe_tid} redirect missing Location header")
        return download_public_media(urljoin(f"{base}/videos/{safe_tid}/content", loc), timeout=timeout)
    if not resp.ok:
        raise RuntimeError(f"Download video {safe_tid} failed (HTTP {resp.status_code}): {resp.text[:500]}")
    return resp.content


def submit_and_poll_video(
    endpoint_path: str,
    payload: Dict[str, Any],
    api_key: str,
    base_url: Optional[str] = None,
    poll_interval: float = 10.0,
    max_wait_sec: float = 1200.0,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> Tuple[str, Dict[str, Any], bytes, str]:
    """Submit video task, poll until completed, and download MP4 bytes."""
    if endpoint_path not in ("/videos", "/videos/generations"):
        raise ValueError(f"Unsupported video endpoint path: {endpoint_path!r}")
    base = normalize_base_url(base_url)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    created = _API_SESSION.post(
        f"{base}{endpoint_path}",
        headers=headers,
        json=payload,
        timeout=120,
        allow_redirects=False,
    )
    if not created.ok:
        raise RuntimeError(
            f"Video submission failed (HTTP {created.status_code}): {created.text[:600]}"
        )
    task_id = validate_task_id(extract_task_id(created.json()))

    task_data = poll_video_until_complete(
        task_id=task_id,
        api_key=api_key,
        base_url=base,
        poll_interval=poll_interval,
        max_wait_sec=max_wait_sec,
        progress_callback=progress_callback,
    )
    direct_url = extract_video_url(task_data)
    video_bytes = download_video_bytes(
        task_id=task_id,
        api_key=api_key,
        base_url=base,
        direct_url=direct_url,
    )
    return task_id, task_data, video_bytes, direct_url or f"{base}/videos/{task_id}/content"


def poll_video_until_complete(
    task_id: str,
    api_key: str,
    base_url: Optional[str] = None,
    poll_interval: float = 10.0,
    max_wait_sec: float = 1200.0,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> Dict[str, Any]:
    safe_tid = validate_task_id(task_id)
    base = normalize_base_url(base_url)
    headers = {"Authorization": f"Bearer {api_key}"}
    deadline = time.time() + max_wait_sec

    while True:
        if time.time() > deadline:
            raise TimeoutError(
                f"Polling timed out for task_id={safe_tid}. Do NOT re-submit blindly; "
                f"use WanYouVideoQuery with this task_id to check status later."
            )
        resp = _API_SESSION.get(
            f"{base}/videos/{safe_tid}",
            headers=headers,
            timeout=60,
            allow_redirects=False,
        )
        if resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", "15") or "15")
            time.sleep(max(5, retry_after))
            continue
        if resp.status_code == 409:
            time.sleep(poll_interval)
            continue
        if not resp.ok:
            raise RuntimeError(f"Query task {safe_tid} failed (HTTP {resp.status_code}): {resp.text[:500]}")

        task_data = resp.json()
        status = str(task_data.get("status", "")).strip().lower()
        progress = task_data.get("progress")
        if progress_callback and isinstance(progress, (int, float)):
            progress_callback(min(99, max(0, int(progress))), 100)

        if status in ("completed", "succeeded"):
            if progress_callback:
                progress_callback(100, 100)
            return task_data
        if status == "failed":
            err = task_data.get("error")
            msg = err.get("message") if isinstance(err, dict) else str(err or "unknown error")
            raise RuntimeError(f"Video task {safe_tid} failed: {msg}")
        if status == "unverified":
            raise RuntimeError(
                f"Video task {safe_tid} returned status 'unverified'. Save this task_id and check your "
                f"lxmone.xyz dashboard before retrying."
            )
        time.sleep(poll_interval)


def generate_or_edit_image(
    model_name: str,
    prompt: str,
    api_key: str,
    size: str = "1024x1024",
    source_images: Optional[List[Image.Image]] = None,
    base_url: Optional[str] = None,
    timeout: float = 180.0,
) -> Tuple[Image.Image, str]:
    """Call /v1/images/generations (text-to-image) or /v1/images/edits (multipart image editing)."""
    base = normalize_base_url(base_url)
    headers = {"Authorization": f"Bearer {api_key}"}
    src = list(source_images or [])[:3]

    if not src:
        payload = {
            "model": model_name,
            "prompt": prompt,
            "size": size,
            "n": 1,
            "response_format": "url",
        }
        resp = _API_SESSION.post(
            f"{base}/images/generations",
            headers={**headers, "Content-Type": "application/json"},
            json=payload,
            timeout=timeout,
            allow_redirects=False,
        )
    else:
        field_name = "image" if model_name.strip().lower() == "gpt-image-2a" and len(src) == 1 else "image[]"
        files = [
            (field_name, (f"source_{idx + 1}.png", pil_to_png_bytes(img), "image/png"))
            for idx, img in enumerate(src)
        ]
        form_data = {
            "model": model_name,
            "prompt": prompt,
            "size": size,
            "n": "1",
        }
        resp = _API_SESSION.post(
            f"{base}/images/edits",
            headers=headers,
            data=form_data,
            files=files,
            timeout=timeout,
            allow_redirects=False,
        )

    if not resp.ok:
        raise RuntimeError(f"Image request failed (HTTP {resp.status_code}): {resp.text[:600]}")

    body = resp.json()
    items = body.get("data") or []
    if not items or not isinstance(items[0], dict):
        raise RuntimeError(f"Unexpected image API response: {body}")

    first = items[0]
    if first.get("b64_json"):
        raw = base64.b64decode(first["b64_json"])
        return Image.open(io.BytesIO(raw)).convert("RGB"), ""
    img_url = str(first.get("url") or "").strip()
    if not img_url:
        raise RuntimeError(f"No url or b64_json in image response: {body}")

    img_bytes = download_public_media(img_url, timeout=120.0)
    return Image.open(io.BytesIO(img_bytes)).convert("RGB"), img_url
