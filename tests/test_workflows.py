import json
import os
import pathlib
import sys
import unittest

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import nodes  # noqa: E402

EXAMPLES_DIRS = [ROOT_DIR / "examples", ROOT_DIR / "examples_en"]

EXPECTED_MIN_NODES = {
    "short_drama_two_shot_workflow.json": 4,
    "ecommerce_one_to_three_video_pipeline.json": 16,
    "studio_short_drama_director_pipeline.json": 17,
    "ecommerce_white_bg_detail_page_suite.json": 21,
}

ALLOWED_NODE_TYPES = {
    "WanYouImageGenerate",
    "WanYouVideoGenerate",
    "WanYouVideoQuery",
    "WanYouModelCatalog",
    "LoadImage",
    "PreviewImage",
    "SaveImage",
    "ImageBatch",
    "Note",
}


class TestExampleWorkflows(unittest.TestCase):
    def test_all_expected_workflows_exist_and_valid(self):
        img_types = nodes.WanYouImageGenerate.INPUT_TYPES()
        vid_types = nodes.WanYouVideoGenerate.INPUT_TYPES()
        valid_img_sizes = set(img_types["required"]["size"][0])
        valid_aspect_ratios = set(vid_types["required"]["aspect_ratio"][0])
        valid_resolutions = set(vid_types["required"]["resolution"][0])

        for examples_dir in EXAMPLES_DIRS:
            for filename, min_nodes in EXPECTED_MIN_NODES.items():
                path = examples_dir / filename
                self.assertTrue(path.is_file(), f"Missing workflow file: {path}")
                raw_text = path.read_text(encoding="utf-8")
                self.assertNotRegex(raw_text, r"LXM[Oo]ne")

                data = json.loads(raw_text)
                wf_nodes = data["nodes"]
                wf_links = data["links"]
                self.assertGreaterEqual(len(wf_nodes), min_nodes, f"{path.name} has too few nodes")
                self.assertEqual(data["last_node_id"], max(n["id"] for n in wf_nodes))
                self.assertEqual(data["last_link_id"], max(l[0] for l in wf_links))

                node_by_id = {n["id"]: n for n in wf_nodes}
                self.assertEqual(len(node_by_id), len(wf_nodes), f"Duplicate node IDs in {path.name}")

                link_by_id = {l[0]: l for l in wf_links}
                self.assertEqual(len(link_by_id), len(wf_links), f"Duplicate link IDs in {path.name}")

                # Verify every link matches source output and destination input
                for lid, src_id, src_slot, dst_id, dst_slot, dtype in wf_links:
                    self.assertIn(src_id, node_by_id, f"{path.name}: missing src node {src_id}")
                    self.assertIn(dst_id, node_by_id, f"{path.name}: missing dst node {dst_id}")
                    src_out = node_by_id[src_id]["outputs"][src_slot]
                    dst_in = node_by_id[dst_id]["inputs"][dst_slot]
                    self.assertEqual(src_out["type"], dtype)
                    self.assertEqual(dst_in["type"], dtype)
                    self.assertIn(lid, src_out.get("links") or [], f"{path.name}: link {lid} missing on src output")
                    self.assertEqual(dst_in.get("link"), lid, f"{path.name}: link {lid} mismatch on dst input")

                # Verify every node type, widget contract, and no node overlaps
                rects = []
                for n in wf_nodes:
                    ntype = n["type"]
                    self.assertIn(ntype, ALLOWED_NODE_TYPES, f"{path.name}: unexpected node type {ntype}")
                    x, y = n["pos"]
                    w, h = n["size"]
                    rects.append((n["id"], n["title"], x, y, x + w, y + h))

                    if ntype == "WanYouImageGenerate":
                        wv = n["widgets_values"]
                        self.assertEqual(len(wv), 5, f"{path.name}: bad WanYouImageGenerate widgets_values")
                        self.assertIn(wv[2], valid_img_sizes, f"{path.name}: invalid image size {wv[2]}")
                    elif ntype == "WanYouVideoGenerate":
                        wv = n["widgets_values"]
                        self.assertEqual(len(wv), 8, f"{path.name}: bad WanYouVideoGenerate widgets_values")
                        self.assertIn(wv[2], valid_aspect_ratios, f"{path.name}: invalid aspect_ratio {wv[2]}")
                        self.assertIn(wv[3], valid_resolutions, f"{path.name}: invalid resolution {wv[3]}")

                for i in range(len(rects)):
                    id1, t1, x1a, y1a, x1b, y1b = rects[i]
                    for j in range(i + 1, len(rects)):
                        id2, t2, x2a, y2a, x2b, y2b = rects[j]
                        overlaps = not (x1b <= x2a or x2b <= x1a or y1b <= y2a or y2b <= y1a)
                        self.assertFalse(overlaps, f"{path.name}: nodes {id1}({t1}) and {id2}({t2}) overlap!")


if __name__ == "__main__":
    unittest.main()
