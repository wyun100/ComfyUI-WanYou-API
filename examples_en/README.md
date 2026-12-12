# ComfyUI-WanYou-API - 4 Studio Workflows Pack (v0.1.4 Pure English Edition)

Zero local GPU VRAM and zero third-party custom node dependencies (only ComfyUI built-in nodes + `ComfyUI-WanYou-API` v0.1.4).

## Quick Setup
1. Install the custom node pack via ComfyUI Official Registry or Git:
   ```bash
   comfy node install comfyui-wanyou-api
   ```
   Or clone into `ComfyUI/custom_nodes/`:
   ```bash
   git clone https://github.com/wyun100/ComfyUI-WanYou-API.git
   ```
2. Create an account and get a unified multimodal API key at https://lxmone.xyz/register (pay-as-you-go via Alipay or USDT/USDC, zero monthly subscription; English API docs: https://lxmone.xyz/docs/)
3. Save your key cleanly to `ComfyUI/user/lxmone_api_key.txt` (single line, no shell env hacks needed in v0.1.4) **or** paste it into any node's `api_key` widget.
4. Drag and drop any `.json` workflow file from this ZIP directly onto your ComfyUI canvas.

## Included Workflows (All 100% Pure English, v0.1.4 Hardened Schema)
1. `ecommerce_white_bg_detail_page_suite.json` (21 nodes, 24 links, 4 groups)
   1 white-background product photo -> 6 aligned `1024x1536` commercial detail screens + 6-screen QA contact sheet.
2. `studio_short_drama_director_pipeline.json` (17 nodes, 18 links, 4 groups)
   3-image identity fusion -> `last_frame` RGB tensor relay across Seedance 2.5 -> Alibaba Wan 3.0 -> MiniMax H3 (first+last frame + synced dialogue).
3. `ecommerce_one_to_three_video_pipeline.json` (16 nodes, 14 links)
   1 product photo + 1 model photo -> 3 parallel 9:16 commercial videos.
4. `short_drama_two_shot_workflow.json` (4 nodes)
   30-second minimal API key smoke test.

## Preview Diagrams Included (`previews/`)
- `previews/01_short_drama_17node_relay_en.png`
- `previews/02_ecommerce_21node_6screen_detail_en.png`
- `previews/03_mcp_and_comfyui_architecture_en.png`

## Links
- GitHub Source (MIT): https://github.com/wyun100/ComfyUI-WanYou-API
- ComfyUI Official Registry: https://registry.comfy.org/nodes/comfyui-wanyou-api
- MCP Server for Claude Code / Cursor (`npx -y lxmone-mcp-server`): https://github.com/wyun100/lxmone-mcp-server
- Unified API Docs: https://lxmone.xyz/docs/
- Online Infinite Canvas Studio: https://wyyl.pro/
