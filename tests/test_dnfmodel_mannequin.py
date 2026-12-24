"""Optional native-body reference. All images and client layers in these tests are synthetic."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel_review3 import PID, Review  # noqa: E402


class Mannequin(Review):
    def setUp(self):
        super().setUp()
        self.design, self.native = self.project()
        self.patch = self.design / "patch.json"
        data = json.loads(self.patch.read_text("utf-8"))
        data.update(title="Synthetic", body="skin/ft_body0000", figure_layers=[], cover_layers=[],
                    composite_order=["skin/ft_body0000", "coat/ft_coat0000a"], standing_frames=[0, 3])
        data["review_frames"]["1"]["estimated"] = True
        self.patch.write_text(json.dumps(data), "utf-8")

    def model(self, failure=""):
        return self.py(f"""
            from dnfmodel import sheet
            from unittest.mock import patch
            from PIL import Image, ImageDraw
            sheet._kit()
            failure = {failure!r}
            def body(layer, slot):
                assert layer == 'skin/ft_body0000'
                im = Image.new('RGBA', (500, 500))
                if slot == 2 and failure == 'empty':
                    return im
                x = 100 if slot == 2 and failure == 'shifted' else 255 + slot
                ImageDraw.Draw(im).rectangle([x, 306, x + 4, 318], fill=(191, 120, 84, 255))
                return im
            with patch('dnf_paths.require_game', return_value='mock'), patch('kit.class_survey.Layers') as layers:
                layers.return_value.archive.return_value.count = 19 if failure == 'count' else 20
                layers.return_value.layer_world.side_effect = body
                result = sheet.plan('flowchar', actions=['待机'], batch='model', mannequin=True)
                print(json.dumps(result))
        """)

    def test_pose_only_preserves_geometry_original_boards_and_checked_grips(self):
        before = self.patch.read_bytes()
        original = self.json_cli("sheet", "plan", PID, "--clip", "待机", "--batch", "original")
        model = self.model()
        self.assertEqual(before, self.patch.read_bytes())
        self.assertEqual(model["pose_source"], "mannequin")
        self.assertIn("mannequin_grip.png", (self.work / model["prompt"]).read_text("utf-8"))
        a, b = (self.work / r["folder"] for r in (original, model))
        for name in ("pose.png", "pose_grip.png", "key.png"):
            self.assertEqual((a / name).read_bytes(), (b / name).read_bytes())
        old, new = [json.loads((p / "batch.json").read_text("utf-8")) for p in (a, b)]
        for key in ("cells", "world_window", "board", "zoom"):
            self.assertEqual(old[key], new[key])
        gray = np.asarray(Image.open(b / "mannequin.png"))
        self.assertTrue((gray[..., 0] == gray[..., 1]).all() and (gray[..., 1] == gray[..., 2]).all())
        self.assertTrue((gray != 128).any())
        marks = [(np.asarray(Image.open(b / f)) == [255, 0, 255]).all(axis=-1)
                 for f in ("pose_grip.png", "mannequin_grip.png")]
        self.assertTrue(marks[0].any() and np.array_equal(*marks))
        x, y, r, t = new["cells"][1]["cell"]
        self.assertFalse(marks[1][y:t, x:r].any())

    def test_unusable_layer_falls_back_for_the_entire_batch(self):
        for reason in ("empty", "shifted", "count", "offline"):
            with self.subTest(reason=reason):
                r = self.json_cli("sheet", "plan", PID, "--clip", "待机", "--batch", "model", "--mannequin") if (
                    reason == "offline") else self.model(reason)
                self.assertEqual(r["pose_source"], "pose")
                self.assertEqual(r["pose"], r["original_pose"])
                self.assertTrue(any("整批使用原版" in msg for msg in r["warnings"]))
                self.assertNotIn("mannequin_grip", (self.work / r["prompt"]).read_text("utf-8"))
                self.assertFalse((self.work / r["folder"] / "mannequin.png").exists())
