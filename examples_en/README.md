# ComfyUI-WanYou-API — 4 Pure-English Studio Workflows (v0.2.1)

Zero local GPU VRAM and zero third-party custom node dependencies (only ComfyUI built-in nodes + `ComfyUI-WanYou-API` v0.2.1).

## Quick Setup
1. Install the custom node pack via ComfyUI Official Registry or Git:
   ```bash
   comfy node install comfyui-wanyou-api
   ```
   Or clone into `ComfyUI/custom_nodes/`:
   ```bash
   git clone https://github.com/wyun100/ComfyUI-WanYou-API.git
   ```
2. Create an account and generate a unified multimodal API key at [https://lxmone.xyz/register](https://lxmone.xyz/register) (pay-as-you-go via Alipay or USDT/USDC, no monthly subscription, failed jobs auto-refunded — see [Live USD Pricing](https://lxmone.xyz/pricing) & [API Docs](https://lxmone.xyz/docs/)).
3. Save your key cleanly to `ComfyUI/user/lxmone_api_key.txt` (single line, zero secret leaks when sharing `.json` graphs) **or** paste it into any node's `api_key` widget.
4. Drag and drop any `.json` workflow file from `examples_en/` directly onto your ComfyUI canvas.

## Included Workflows (100% Pure English, Validated Schema)

1. **`ecommerce_white_bg_detail_page_suite.json`** (21 nodes, 24 links, 4 groups)
   1 white-background product photo -> 6 aligned `1024x1536` commercial detail screens + 6-screen QA contact sheet (`gpt-image-2` + `seedream-5.0-pro`, or swap in `gpt-image-2.6` at `$0.0044/image` and `seedream-5.5` at `$0.0264/image`).
2. **`studio_short_drama_director_pipeline.json`** (17 nodes, 18 links, 4 groups)
   3-image identity fusion -> `last_frame` RGB tensor relay across [Seedance 2.5](https://lxmone.xyz/models/seedance-2-5-api) (`seedance2.5-720s`) -> [Alibaba Wan 3.0](https://lxmone.xyz/models/wan-3-0-api) (`wan3.0-video`) -> [MiniMax H3](https://lxmone.xyz/models/minimax-h3-api) (`minimax-h3-8s` first+last frame + synced dialogue).
3. **`ecommerce_one_to_three_video_pipeline.json`** (16 nodes, 14 links, 4 groups)
   1 product photo + 1 model photo -> 3 commercial keyframes -> 3 parallel 9:16 commercial videos (`seedance2.5-720s`, `wan3.0-video`, `minimax-h3-8s`).
4. **`short_drama_two_shot_workflow.json`** (4 nodes)
   30-second minimal API key smoke test chaining Shot 1 `last_frame` directly into Shot 2.

## 2026 Model Matrix & Transparent USD Pricing

Estimate full batch or episode costs in advance with the **[AI Video API Cost Calculator](https://lxmone.xyz/tools/ai-video-api-cost-calculator)** or view all 80+ models at **[lxmone.xyz/pricing](https://lxmone.xyz/pricing)**.

| Model Family | Live Model IDs | Transparent USD Price | Model Guide & Specs |
| :--- | :--- | :--- | :--- |
| **Seedance 2.5** | `seedance2.5-720s`, `seedance2.5h`, `seedance2.5-480s` | `seedance2.5h` from `$0.0552/sec`; `seedance2.5-720s` `$0.0993/sec` | [Seedance 2.5 API](https://lxmone.xyz/models/seedance-2-5-api) |
| **Wan 3.0** | `wan3.0-video`, `wan3.0-fixed` | `wan3.0-video` from `$0.0332/sec` (`720p` `$0.0573/s`); `wan3.0-fixed` `$1.2132/req` | [Wan 3.0 API](https://lxmone.xyz/models/wan-3-0-api) |
| **Kling 4.5 / 4.0 Flash** | `kling-4.5-preview`, `kling-4.0-flash` | `kling-4.5-preview` from `$0.0552/sec`; `kling-4.0-flash` `$0.3309/req` | [Kling 4.5 API](https://lxmone.xyz/models/kling-4-5-api) |
| **MiniMax H3** | `minimax-h3-8s`, `minimax-h3-15s`, `minimax-h3-30s` | `$0.0662` (`8s`) / `$0.0882` (`15s`) / `$0.1323` (`30s`) flat per request | [MiniMax H3 API](https://lxmone.xyz/models/minimax-h3-api) |
| **PixVerse V7** | `pixverse-v7` | From `$0.0552/sec` (`4–60s`, up to `2K`, native audio) | [PixVerse V7 API](https://lxmone.xyz/models/pixverse-v7-api) |
| **HappyWan** | `happywan`, `happywan-prime-fixed` | `happywan` from `$0.0398/sec`; `happywan-prime-fixed` `$1.0589/req` | [HappyWan API](https://lxmone.xyz/models/happywan-api) |
| **Seedream 5.5** | `seedream-5.5`, `seedream-5.0-pro` | `$0.0264 / image` (`seedream-5.5`); `$0.0773 / image` (`5.0-pro`) | [Seedream 5.5 API](https://lxmone.xyz/models/seedream-5-5-api) |
| **GPT Image 2.6** | `gpt-image-2.6`, `gpt-image-2` | `$0.0044 / image` (`1K / 2K / 4K` generation & multi-image editing) | [GPT Image 2.6 API](https://lxmone.xyz/models/gpt-image-2-6-api) |
| **Nano Banana 3** | `nano-banana-3`, `nana-banana-2.1` | `$0.0441 / image` (`nano-banana-3`, `1K–8K` RGBA); `$0.0332 / image` (`2.1`) | [Nano Banana 3 API](https://lxmone.xyz/models/nano-banana-3-api) |

## Ecosystem & Links
- **GitHub Source (MIT):** [https://github.com/wyun100/ComfyUI-WanYou-API](https://github.com/wyun100/ComfyUI-WanYou-API)
- **ComfyUI Official Registry:** [https://registry.comfy.org/nodes/comfyui-wanyou-api](https://registry.comfy.org/nodes/comfyui-wanyou-api)
- **n8n Community Node (`n8n-nodes-lxmone`):** [https://github.com/wyun100/n8n-nodes-lxmone](https://github.com/wyun100/n8n-nodes-lxmone)
- **MCP Server v0.3.0 (`npx -y lxmone-mcp-server`):** [https://github.com/wyun100/lxmone-mcp-server](https://github.com/wyun100/lxmone-mcp-server)
- **Live Pricing & Cost Calculator:** [https://lxmone.xyz/pricing](https://lxmone.xyz/pricing) · [https://lxmone.xyz/tools/ai-video-api-cost-calculator](https://lxmone.xyz/tools/ai-video-api-cost-calculator)
- **Unified API Docs:** [https://lxmone.xyz/docs/](https://lxmone.xyz/docs/)
- **Online Infinite Canvas Studio:** [https://wyyl.pro/](https://wyyl.pro/)
