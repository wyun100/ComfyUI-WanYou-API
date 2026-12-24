import os
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import wanyou_client as wc  # noqa: E402
import nodes  # noqa: E402


class TestWanYouClient(unittest.TestCase):
    def test_live_catalog_fetch(self):
        models = wc.fetch_model_catalog("https://lxmone.xyz/v1", force_refresh=True)
        self.assertIsInstance(models, list)
        self.assertGreater(len(models), 10)
        video_models = [m for m in models if m.get("purpose") == "video"]
        image_models = [m for m in models if m.get("purpose") == "image"]
        self.assertGreater(len(video_models), 5)
        self.assertGreater(len(image_models), 2)

    def test_seedance_native_assets_base64_and_auto_tag(self):
        endpoint, payload = wc.build_video_request(
            model_name="seedance2.5-720s",
            catalog_entry={"name": "seedance2.5-720s", "protocol_id": "async-video-videos"},
            prompt="镜头缓慢推进，雨夜霓虹反光",
            duration=8,
            aspect_ratio="9:16",
            resolution="720p",
            image_b64_list=["data:image/jpeg;base64,AAAA1111"],
            audio_url_list=["https://example.com/voice.mp3"],
        )
        self.assertEqual(endpoint, "/videos")
        self.assertEqual(payload["model"], "seedance2.5-720s")
        self.assertEqual(payload["size"], "9:16")
        self.assertEqual(payload["duration"], 8)
        self.assertIn("@image1", payload["prompt"])
        self.assertIn("@audio1", payload["prompt"])
        self.assertEqual(payload["assets"][0], {"category": "image", "data_base64": "AAAA1111"})
        self.assertEqual(payload["assets"][1], {"category": "audio", "url": "https://example.com/voice.mp3"})

    def test_seedance_native_assets_preserves_existing_chinese_tags(self):
        _endpoint, payload = wc.build_video_request(
            model_name="seedance2.5-480s",
            catalog_entry={"name": "seedance2.5-480s", "protocol_id": "async-video-videos"},
            prompt="保持 @图1 的人物服装一致，向前走动",
            duration=5,
            aspect_ratio="16:9",
            image_b64_list=["BBBB2222"],
        )
        self.assertEqual(payload["prompt"], "保持 @图1 的人物服装一致，向前走动")

    def test_seedance_native_requires_visual_asset(self):
        with self.assertRaises(ValueError) as ctx:
            wc.build_video_request(
                model_name="seedance2.5-720s",
                catalog_entry={"name": "seedance2.5-720s", "protocol_id": "async-video-videos"},
                prompt="纯文生视频测试",
                duration=8,
                aspect_ratio="16:9",
            )
        self.assertIn("reference_image", str(ctx.exception))

    def test_grok_protocol_b_routing(self):
        endpoint, payload = wc.build_video_request(
            model_name="grok-imagine-video-1.5-fast",
            catalog_entry={"name": "grok-imagine-video-1.5-fast", "protocol_id": "async-video-generations"},
            prompt="Cyberpunk street car chase",
            duration=10,
            aspect_ratio="9:16",
            image_url_list=["https://example.com/ref.jpg"],
        )
        self.assertEqual(endpoint, "/videos/generations")
        self.assertEqual(payload["seconds"], 10)
        self.assertEqual(payload["size"], "720x1280")
        self.assertEqual(
            payload["reference_images"],
            [{"url": "https://example.com/ref.jpg", "role": "reference_image"}],
        )

    def test_seedance25d_and_kling_url_only_routing(self):
        with self.assertRaises(ValueError):
            wc.build_video_request(
                model_name="seedance2.5d",
                catalog_entry={"name": "seedance2.5d", "protocol_id": "async-video-videos"},
                prompt="test",
                image_b64_list=["CCCC3333"],
            )
        endpoint, payload = wc.build_video_request(
            model_name="seedance2.5d",
            catalog_entry={"name": "seedance2.5d", "protocol_id": "async-video-videos"},
            prompt="Martial arts duel in bamboo forest",
            duration=10,
            aspect_ratio="16:9",
            resolution="1080p",
            image_url_list=["https://example.com/hero.png"],
        )
        self.assertEqual(endpoint, "/videos")
        self.assertEqual(payload["ratio"], "16:9")
        self.assertEqual(payload["referenceImages"], ["https://example.com/hero.png"])

        endpoint_k, payload_k = wc.build_video_request(
            model_name="kling-4.5-preview",
            catalog_entry={"name": "kling-4.5-preview", "protocol_id": "async-video-videos"},
            prompt="Cinematic aerial tracking shot over misty cliffs",
            duration=10,
            aspect_ratio="16:9",
            resolution="1080p",
            image_url_list=["https://example.com/start.png"],
        )
        self.assertEqual(endpoint_k, "/videos")
        self.assertEqual(payload_k["model"], "kling-4.5-preview")
        self.assertEqual(payload_k["reference_images"], ["https://example.com/start.png"])

    def test_wan3_720_fields(self):
        endpoint, payload = wc.build_video_request(
            model_name="wan3-720",
            catalog_entry={"name": "wan3-720", "protocol_id": "async-video-videos"},
            prompt="Ocean waves crashing",
            duration=10,
            aspect_ratio="16:9",
            image_url_list=["https://example.com/sea.jpg"],
        )
        self.assertEqual(endpoint, "/videos")
        self.assertEqual(payload["seconds"], 15)  # min 15s for wan3-720
        self.assertEqual(payload["reference_image_urls"], ["https://example.com/sea.jpg"])

    def test_minimax_h3_first_and_last_frame(self):
        endpoint, payload = wc.build_video_request(
            model_name="minimax-h3-8s",
            catalog_entry={"name": "minimax-h3-8s", "protocol_id": "async-video-videos"},
            prompt="Smooth camera transition from dawn to dusk",
            duration=8,
            aspect_ratio="16:9",
            resolution="1080p",
            image_b64_list=["FIRST_FRAME_B64"],
            last_frame_b64="LAST_FRAME_B64",
        )
        self.assertEqual(endpoint, "/videos")
        self.assertEqual(payload["seconds"], 8)
        self.assertEqual(payload["first_frame"], "data:image/jpeg;base64,FIRST_FRAME_B64")
        self.assertEqual(payload["last_frame"], "data:image/jpeg;base64,LAST_FRAME_B64")

    def test_parse_reference_urls(self):
        imgs, vids, auds = wc.parse_reference_urls(
            "https://cdn.example.com/a.png\n"
            "https://cdn.example.com/clip.mp4\n"
            "audio:https://cdn.example.com/bgm\n"
            "video:https://cdn.example.com/motion\n"
        )
        self.assertEqual(imgs, ["https://cdn.example.com/a.png"])
        self.assertEqual(vids, ["https://cdn.example.com/clip.mp4", "https://cdn.example.com/motion"])
        self.assertEqual(auds, ["https://cdn.example.com/bgm"])

    def test_comfyui_node_contracts(self):
        self.assertIn("WanYouVideoGenerate", nodes.NODE_CLASS_MAPPINGS)
        self.assertIn("WanYouImageGenerate", nodes.NODE_CLASS_MAPPINGS)
        self.assertIn("WanYouVideoQuery", nodes.NODE_CLASS_MAPPINGS)
        self.assertIn("WanYouModelCatalog", nodes.NODE_CLASS_MAPPINGS)

        vid_inputs = nodes.WanYouVideoGenerate.INPUT_TYPES()
        self.assertIn("model", vid_inputs["required"])
        self.assertGreater(len(vid_inputs["required"]["model"][0]), 5)

        img_inputs = nodes.WanYouImageGenerate.INPUT_TYPES()
        self.assertIn("model", img_inputs["required"])
        self.assertGreater(len(img_inputs["required"]["model"][0]), 2)

        catalog_node = nodes.WanYouModelCatalog()
        md, count = catalog_node.list_models(purpose_filter="video")
        self.assertIn("| Model ID |", md)
        self.assertGreater(count, 5)

    def test_resolve_api_key_from_file_and_widget(self):
        with tempfile.TemporaryDirectory() as tmp:
            key_path = os.path.join(tmp, "lxmone_api_key.txt")
            with open(key_path, "w", encoding="utf-8") as fh:
                fh.write("# comment line\n\nsk-test-from-file-123\n")
            self.assertEqual(wc.resolve_api_key("", key_paths=[key_path]), "sk-test-from-file-123")
            self.assertEqual(wc.resolve_api_key("sk-explicit-widget", key_paths=[key_path]), "sk-explicit-widget")
            missing = os.path.join(tmp, "does_not_exist.txt")
            with self.assertRaises(ValueError):
                wc.resolve_api_key("", key_paths=[missing])

    def test_fixed_gateway_and_task_id_validation(self):
        self.assertEqual(wc.normalize_base_url("https://evil.example.com/v1"), "https://lxmone.xyz/v1")
        self.assertEqual(wc.validate_task_id("vid_123-abc:45.6"), "vid_123-abc:45.6")
        for bad_tid in ("", "../admin", "abc?x=1", "abc def", "a/b"):
            with self.assertRaises(ValueError):
                wc.validate_task_id(bad_tid)

    def test_validate_public_https_url_ssrf_guard(self):
        bad_urls = [
            "http://lxmone.xyz/file.mp4",
            "https://127.0.0.1/secret",
            "https://169.254.169.254/latest/meta-data/",
            "https://192.168.1.1/router",
            "https://10.0.0.1/internal",
            "https://user:pass@lxmone.xyz/a.png",
            "https://lxmone.xyz:8443/a.png",
        ]
        for bad in bad_urls:
            with self.assertRaises(ValueError, msg=f"Should reject unsafe URL: {bad}"):
                wc.validate_public_https_url(bad)

    def test_default_english_ui_and_zh_locales(self):
        import json
        import re

        cjk_re = re.compile(r"[\u4e00-\u9fff]")

        # 1. nodes.py must contain zero CJK characters anywhere (English default UI everywhere)
        with open(os.path.join(ROOT_DIR, "nodes.py"), "r", encoding="utf-8") as fh:
            nodes_src = fh.read()
        self.assertIsNone(cjk_re.search(nodes_src), "nodes.py must use pure English defaults")

        # 2. Runtime ValueError messages in wanyou_client.py must be pure English
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "missing_key.txt")
            with self.assertRaises(ValueError) as key_ctx:
                wc.resolve_api_key("", key_paths=[missing])
            self.assertIsNone(cjk_re.search(str(key_ctx.exception)))

        with self.assertRaises(ValueError) as ref_ctx:
            wc.build_video_request(
                model_name="seedance2.5-720s",
                catalog_entry={"name": "seedance2.5-720s", "protocol_id": "async-video-videos"},
                prompt="test prompt",
            )
        self.assertIsNone(cjk_re.search(str(ref_ctx.exception)))

        # 3. Official ComfyUI locales/zh translations must be valid and cover every node, input, and output
        main_path = os.path.join(ROOT_DIR, "locales", "zh", "main.json")
        defs_path = os.path.join(ROOT_DIR, "locales", "zh", "nodeDefs.json")
        with open(main_path, "r", encoding="utf-8") as fh:
            zh_main = json.load(fh)
        with open(defs_path, "r", encoding="utf-8") as fh:
            zh_defs = json.load(fh)

        self.assertIn(nodes.CATEGORY, zh_main.get("nodeCategories", {}))
        for node_key, node_cls in nodes.NODE_CLASS_MAPPINGS.items():
            self.assertIn(node_key, zh_defs, f"Missing zh locale for node {node_key}")
            entry = zh_defs[node_key]
            self.assertTrue(entry.get("display_name"))
            input_spec = node_cls.INPUT_TYPES()
            expected_inputs = set(input_spec.get("required", {}).keys()) | set(
                input_spec.get("optional", {}).keys()
            )
            for inp_name in expected_inputs:
                self.assertIn(inp_name, entry.get("inputs", {}), f"Missing zh input {node_key}.{inp_name}")
            for idx in range(len(node_cls.RETURN_NAMES)):
                self.assertIn(str(idx), entry.get("outputs", {}), f"Missing zh output {node_key}[{idx}]")

    def test_v020_audio_music_and_new_video_models(self):
        # 1. Audio catalog filter live (read-only, zero key)
        audio_models = wc.get_model_names("audio")
        self.assertGreaterEqual(len(audio_models), 5)
        self.assertIn("seed-audio-1.5", audio_models)
        self.assertIn("suno-v5.5", audio_models)

        # 2. WAV wrapper for raw PCM audio/l16
        wav = wc.pcm_l16_to_wav_bytes(b"\x00\x00" * 2400, sample_rate=24000)
        self.assertEqual(wav[:4], b"RIFF")
        self.assertEqual(wav[8:12], b"WAVE")
        self.assertEqual(len(wav), 44 + 4800)

        # 3. Audio & TTS builders
        mode, path, payload = wc.build_audio_request("gemini-3.8-flash-tts", "Hello world", voice_id="Kore")
        self.assertEqual(mode, "gemini_tts")
        self.assertEqual(path, "/v1beta/models/gemini-3.8-flash-tts:generateContent")
        self.assertEqual(payload["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"], "Kore")

        mode, path, payload = wc.build_audio_request("seed-audio-1.5", "Voiceover line")
        self.assertEqual(mode, "async")
        self.assertEqual(path, "/audio/generations")

        # 4. Music builder
        music_payload = wc.build_music_request("suno-v5.5", "Epic cinematic drums", instrumental=True, title="Horizon")
        self.assertTrue(music_payload["make_instrumental"])
        self.assertEqual(music_payload["title"], "Horizon")

        # 5. grok-imagine-video-1.5 uses Protocol A (/videos), NOT Protocol B (/videos/generations)
        endpoint, vpayload = wc.build_video_request(
            model_name="grok-imagine-video-1.5",
            catalog_entry={"name": "grok-imagine-video-1.5", "protocol_id": "async-video-videos"},
            prompt="Fast drone shot",
            duration=1,
            aspect_ratio="16:9",
            resolution="480p",
        )
        self.assertEqual(endpoint, "/videos")
        self.assertEqual(vpayload["duration"], 1)

        # 6. Live URL-only models reject raw base64
        for mid in (
            "happywan",
            "happywan-prime-fixed",
            "kling-4.5-preview",
            "kling-4.0-flash",
            "pixverse-v7",
            "muse2-video",
            "muse2-video-c",
            "wan3.0-fixed",
        ):
            with self.assertRaises(ValueError, msg=f"{mid} must reject base64"):
                wc.build_video_request(
                    model_name=mid,
                    catalog_entry={"name": mid, "protocol_id": "async-video-videos"},
                    prompt="test",
                    image_b64_list=["AAAA1111"],
                )

        # 7. Every fallback video & image model ID is currently live in catalog
        live_video_names = set(wc.get_model_names("video"))
        fallback_video_names = {m["name"] for m in wc.FALLBACK_VIDEO_MODELS}
        self.assertTrue(fallback_video_names.issubset(live_video_names))
        live_image_names = set(wc.get_model_names("image"))
        fallback_image_names = {m["name"] for m in wc.FALLBACK_IMAGE_MODELS}
        self.assertTrue(fallback_image_names.issubset(live_image_names))

        # 8. New nodes registered
        self.assertIn("WanYouAudioGenerate", nodes.NODE_CLASS_MAPPINGS)
        self.assertIn("WanYouAudioQuery", nodes.NODE_CLASS_MAPPINGS)
        self.assertIn("WanYouMusicGenerate", nodes.NODE_CLASS_MAPPINGS)


if __name__ == "__main__":
    unittest.main()
