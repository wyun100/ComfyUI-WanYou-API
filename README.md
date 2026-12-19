# ComfyUI-WanYou-API

**Unified ComfyUI custom nodes for multimodal AI video & image generation via [lxmone.xyz](https://lxmone.xyz/) (万有引力 API)** — Seedance 2.5, Wan 3.0, MiniMax H3, Kling 4.0, Grok Imagine Video, GPT Image 2, Seedream 5.0 Pro, and Nano Banana with one API key.

> 🔑 **Create Account & Get API Key (Pay-as-you-go · Alipay & USDT/USDC):** [https://lxmone.xyz/register](https://lxmone.xyz/register) · 📖 **API Docs (EN/ZH):** [https://lxmone.xyz/docs/](https://lxmone.xyz/docs/) · 🧩 **Live Model Plaza:** [https://lxmone.xyz/model-plaza](https://lxmone.xyz/model-plaza)  
> 🎬 **Prefer a zero-code infinite canvas for AI short dramas & e-commerce videos?** Try **[WanYou Studio / 万有影力 (wyyl.pro)](https://wyyl.pro/)** ([Workflow Guides](https://wyyl.pro/guides/)).

---

## Why ComfyUI-WanYou-API?

- **One API key for 80+ cloud models**: Switch between `seedance2.5-720s`, `wan3.0-video`, `minimax-h3-8s` / `15s` / `30s`, `kling-4.0`, `grok-imagine-video-1.5-fast`, `gpt-image-2`, `seedream-5.0-pro`, and `nana-banana-2.1` inside a single node graph.
- **Automatic protocol translation**: Handles `lxmone.xyz` Protocol A (`/v1/videos`) and Protocol B (`/v1/videos/generations`), Seedance 2.5 native `assets` (`data_base64` + automatic `@image1` prompt tag injection), MiniMax H3 first/last frame parameters, and multipart image editing (`/v1/images/edits`) automatically.
- **Zero-auth live model catalog**: Automatically refreshes available model dropdowns from `GET https://lxmone.xyz/api/v1/docs/model-catalog` (cached 60s, with safe offline fallback).
- **Native shot-to-shot chaining**: `WanYouVideoGenerate` outputs both `preview_frames` and `last_frame` (`IMAGE` tensor) so you can wire Shot 1's last frame directly into Shot 2's `reference_image` for consistent short-drama continuity.
- **Safe task resumption**: `WanYouVideoQuery` lets you resume polling and download an existing `task_id` without ever re-submitting or double-billing.

---

## Installation / 安装方式

### Method 1: ComfyUI-Manager (Recommended)
1. Open **ComfyUI-Manager** -> **Custom Nodes Manager**.
2. Search for `WanYou` or `ComfyUI-WanYou-API`.
3. Click **Install** and restart ComfyUI.

### Method 2: Comfy CLI (Comfy Registry)
```bash
comfy node install comfyui-wanyou-api
```

### Method 3: Manual `git clone`
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/wyun100/ComfyUI-WanYou-API.git
cd ComfyUI-WanYou-API
pip install -r requirements.txt
```
Restart ComfyUI. All nodes appear under **`WanYou API (lxmone.xyz)`**.

---

## Configuration / 配置 API Key

1. Register and create an API Key (`sk-...`) at **[https://lxmone.xyz/register](https://lxmone.xyz/register)** (Pay-as-you-go via Alipay CNY or USDT/USDC USD, no monthly subscription — [English/Chinese Docs](https://lxmone.xyz/docs/)).
2. Configure your key in either way:
   - **Recommended (Local Key File — zero secret leaks in shared workflows):** Save your `sk-...` key as the single line of `ComfyUI/user/lxmone_api_key.txt` (or `ComfyUI/custom_nodes/ComfyUI-WanYou-API/lxmone_api_key.txt`).
   - **Per-Node Input:** Paste the key directly into the node's `api_key` field for quick testing.
3. All API calls are pinned directly to `https://lxmone.xyz/v1` over HTTPS (zero workflow SSRF risk and zero environment-variable reads).

---

## Nodes Included / 包含节点

| Node Class | Display Name | What It Does |
| :--- | :--- | :--- |
| `WanYouVideoGenerate` | WanYou Video Generate · 万有引力视频生成 | Generates videos with Seedance 2.5, Wan 3.0, MiniMax H3, Kling 4.0/4.5, PixVerse V7, Happy Wan, Muse 2, Gemini Omni 1.2 Flash, Grok Video (`360p`–`4K`, `1–60s`); outputs `preview_frames`, `last_frame`, local `video_path`, `video_url`, and `task_id`. |
| `WanYouImageGenerate` | WanYou Image Generate/Edit · 万有引力生图与多图编辑 | Text-to-image (`/v1/images/generations`) or 1–3 image multi-reference editing (`/v1/images/edits` multipart) with GPT Image 2, Seedream 5.0 Pro, Nano Banana. |
| `WanYouVideoQuery` | WanYou Video Query · 万有引力视频任务查询与下载 | Queries or resumes polling an existing `task_id` and downloads the completed MP4 without re-billing. |
| `WanYouAudioGenerate` | WanYou Audio & TTS Generate · 万有引力语音合成与配音 | Synthesizes speech/dubbing via `seed-tts-3.0`, `seed-audio-1.5` (`/v1/audio/generations`), or `gemini-3.8-flash-tts` (`/v1beta` raw PCM auto-wrapped into `.wav`). |
| `WanYouAudioQuery` | WanYou Audio Query · 万有引力音频任务查询与下载 | Queries or resumes polling an existing async audio `task_id` and downloads the MP3 without re-billing. |
| `WanYouMusicGenerate` | WanYou Music Generate · 万有引力 AI 音乐生成 | Generates AI music synchronously via `suno-v5.5` or `minimax-music-3` (600s timeout, zero auto-retry). |
| `WanYouModelCatalog` | WanYou Model Catalog · 万有引力在线模型目录 | Fetches the live available video/image/audio/LLM model table from `lxmone.xyz` with zero authentication required. |

---

## Popular Models & Input Modes / 常用模型对照

| Model ID | Purpose | Direct ComfyUI Tensor (`IMAGE`)? | Highlights |
| :--- | :--- | :--- | :--- |
| `seedance2.5-720s` | Video (720p, 5–30s) | Yes (native `assets` base64) | Best character & costume consistency, multi-reference `@image1` auto-tagging, audio output |
| `seedance2.5-480s` | Video (480p, 5–30s) | Yes (native `assets` base64) | Fast, low-cost preview iteration before 720p final render |
| `seedance2.5-720c` | Video (720p, 4–30s) | Yes (native `assets` base64) | 480p generation + AI MediaKit 720p super-resolution |
| `wan3.0-video` | Video (480p–1080p, 4–30s) | Yes (data URL base64) | Strong action dynamics, cinematography & Chinese prompt fidelity |
| `minimax-h3-8s` | Video (480p–2K, 2–8s) | Yes (supports `first_frame` + `last_frame`) | Native synced dialogue & sound effects, keyframe transition control |
| `minimax-h3-15s` / `30s` | Video (720p, 15s / 30s) | Yes (data URL base64) | Long-take narrative shots with native audio |
| `kling-4.0` / `seedance2.5d` | Video (720p–1080p) | HTTPS `reference_urls` only | High-motion rendering via public reference URLs |
| `grok-imagine-video-1.5-fast` | Video (720p, 4–15s) | HTTPS `reference_urls` only | Protocol B (`/v1/videos/generations`), fast creative generation |
| `gpt-image-2` / `gpt-image-2.6` | Image | Yes (up to 3 `IMAGE` inputs) | Text-to-image & high-precision multi-image editing |
| `seedream-5.0-pro` | Image | Yes | High-detail character sheets & commercial posters |

> **Tip:** Models that require public HTTPS URLs (`kling-4.0`, `wan3-720`, `grok-imagine-video-*`) will raise a clear validation message if you pass an inline ComfyUI tensor without URLs, guiding you to either fill `reference_urls` or switch to `seedance2.5-720s` / `wan3.0-video` / `minimax-h3-8s`.

---

## Ready-to-Use Example Workflows / 现成商业工作流（拖入即用）

> 📦 **1-Click Pure-English Workflow Bundle (`v0.1.4`, 4 Pure-English JSONs + 3 HD Architecture Diagrams, 0 Chinese chars):**  
> **[Download `ComfyUI-WanYou-4-Studio-Workflows.zip`](https://github.com/wyun100/ComfyUI-WanYou-API/releases/download/v0.1.4/ComfyUI-WanYou-4-Studio-Workflows.zip)** · Browse individual files: **[Pure-English `examples_en/`](./examples_en/)** | **[中文版 `examples/`](./examples/)**

Drag any `.json` file from [`examples_en/`](./examples_en/) (Pure English) or [`examples/`](./examples/) (Chinese) directly into ComfyUI (click **Install Missing Custom Nodes** if not yet installed):

| Workflow File | Scale | Models Used | Best For |
| :--- | :--- | :--- | :--- |
| **`ecommerce_white_bg_detail_page_suite.json`** ([English](./examples_en/ecommerce_white_bg_detail_page_suite.json) · [中文](./examples/ecommerce_white_bg_detail_page_suite.json)) | **21 nodes · 4 groups** | `gpt-image-2`, `seedream-5.0-pro` | **1 White-BG Product Photo -> Complete 6-Screen E-Commerce Detail Page Suite** (Hero KV, Model Wear, Macro Craft, Lifestyle Scene, 3-Angle Spec, Giftbox Unboxing + Master Consistency Wall) |
| **`studio_short_drama_director_pipeline.json`** ([English](./examples_en/studio_short_drama_director_pipeline.json) · [中文](./examples/studio_short_drama_director_pipeline.json)) | **17 nodes · 4 groups** | `gpt-image-2`, `seedream-5.0-pro`, `seedance2.5-720s`, `wan3.0-video`, `minimax-h3-8s` | **Studio AI Short-Drama Director Pipeline** (3-Asset Character+Scene Fusion -> Seedance 2.5 Face-Lock Shot -> Wan 3.0 Action Chase Shot -> MiniMax H3 First/Last Frame Dialogue & SFX Shot) |
| **`ecommerce_one_to_three_video_pipeline.json`** ([English](./examples_en/ecommerce_one_to_three_video_pipeline.json) · [中文](./examples/ecommerce_one_to_three_video_pipeline.json)) | **16 nodes · 4 groups** | `gpt-image-2`, `seedream-5.0-pro`, `seedance2.5-720s`, `wan3.0-video`, `minimax-h3-8s` | **E-Commerce 1-to-3 Parallel Video Factory** (White-BG Product + Model -> 3 Commercial Keyframes -> 3 Parallel 9:16 Videos: Hook / Macro / Lifestyle) |
| **`short_drama_two_shot_workflow.json`** ([English](./examples_en/short_drama_two_shot_workflow.json) · [中文](./examples/short_drama_two_shot_workflow.json)) | **4 nodes** | `gpt-image-2`, `seedance2.5-720s` | **Minimal Quickstart** — 30-second API Key test chaining Shot 1 `last_frame` directly into Shot 2 |

### Visual Previews / 工作流节点全景预览

#### 1. White-BG Product Photo -> 6-Screen E-Commerce Detail Page Suite (21 Nodes)
[Download JSON (`ecommerce_white_bg_detail_page_suite.json`)](./examples/ecommerce_white_bg_detail_page_suite.json)

![E-Commerce 6-Screen Detail Page Suite](https://raw.githubusercontent.com/wyun100/ComfyUI-WanYou-API/main/docs/images/workflow_detail_page_suite.png)

#### 2. Studio AI Short-Drama 3-Model Director Pipeline (17 Nodes)
[Download JSON (`studio_short_drama_director_pipeline.json`)](./examples/studio_short_drama_director_pipeline.json)

![Studio AI Short-Drama Director Pipeline](https://raw.githubusercontent.com/wyun100/ComfyUI-WanYou-API/main/docs/images/workflow_short_drama_director.png)

#### 3. E-Commerce 1-to-3 Parallel Video Pipeline (16 Nodes)
[Download JSON (`ecommerce_one_to_three_video_pipeline.json`)](./examples/ecommerce_one_to_three_video_pipeline.json)

![E-Commerce 1-to-3 Parallel Video Pipeline](https://raw.githubusercontent.com/wyun100/ComfyUI-WanYou-API/main/docs/images/workflow_ecom_one_to_three_video.png)

---

## 中文快速上手

1. 前往 **万有引力 API 注册页（[https://lxmone.xyz/register](https://lxmone.xyz/register)）** 注册并创建 API Key（`sk-...`，按量透明计费、无月费，支持支付宝与 USDT/USDC）。
2. 将 `sk-...` 单行保存到 `ComfyUI/user/lxmone_api_key.txt`（推荐，分享工作流 `.json` 不会泄露密钥），或在节点的 `api_key` 输入框中粘贴密钥（所有接口调用已安全锁定至 `https://lxmone.xyz/v1`）。
3. 按业务场景直接拖入 `examples/` 下的对应 `.json` 工作流（全部仅依赖 ComfyUI 原生节点 + 本插件，零额外第三方依赖）：
   - **电商出详情图**：拖入 `ecommerce_white_bg_detail_page_suite.json`（21 节点），上传 1 张白底商品图一键出齐 6 屏高清详情图 + 总览质检墙；
   - **电商出带货视频**：拖入 `ecommerce_one_to_three_video_pipeline.json`（16 节点），1 张白底图 + 模特图并行直出 3 段竖屏带货视频；
   - **AI 短剧工作室流水线**：拖入 `studio_short_drama_director_pipeline.json`（17 节点），三图融合定妆 + Seedance 2.5 / Wan 3.0 / MiniMax H3 三模型接力拍片；
   - **新手 30 秒极简测试**：拖入 `short_drama_two_shot_workflow.json`（4 节点）。
4. 如果不想折腾本地 ComfyUI 环境，也可以直接使用配套的在线无限画布创作工作台 **[万有影力（https://wyyl.pro/）](https://wyyl.pro/)**，开箱即用多模型对比、角色资产锁定和短剧分镜流水线。

---

## Development & Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT License — see [LICENSE](./LICENSE).
