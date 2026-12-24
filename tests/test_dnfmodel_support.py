"""World-space support regressions. Synthetic masks only, no game or project required."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from dnfmodel.support import analyze, blocks  # noqa: E402


def sprite(l=220, r=260, ly=385, ry=385, shin=None, width=9):
    im = np.zeros((500, 500, 4), np.uint8)
    im[260:321, 226:265] = 255
    for x, y in ((l, ly), (r, ry)):
        im[y-8:y+1, x:x+width] = 255
    if shin:
        for x in shin:
            im[367:370, x:x+6] = 255
    return im


def checks(result):
    json.dumps(result, allow_nan=False)
    return {f["check"] for f in result["findings"]}


class SupportTests(unittest.TestCase):
    def test_source_required_and_turns_free(self):
        self.assertIn((24, 55), blocks("gunner", 215))
        self.assertEqual(blocks("gunner", 216), [])
        ids = [*range(31, 35), *range(47, 51)]
        o = {f: sprite() for f in ids}
        n = {f: sprite(r=220+f) for f in ids}
        result = analyze("gunner", 215, o, n)
        self.assertEqual(result["measurements"]["turns"], ids)
        self.assertFalse(checks(result))
        moving = {25: sprite(), 26: sprite(l=224)}
        r = analyze("gunner", 215, moving, {25: sprite(), 26: sprite(l=236)})
        self.assertFalse(checks(r))
        self.assertTrue(r["measurements"]["missing"])
        self.assertFalse(checks(analyze("other", 100, moving, moving)))

    def test_whole_slide_and_shins(self):
        base = sprite(shin=(225, 265))
        base.flags.writeable = False
        o = {f: base for f in (27, 28, 29, 53, 54)}
        n = {27: base, 28: sprite(224, 264), 29: sprite(232, 272),
             53: base, 54: sprite(shin=(222, 275))}
        r = analyze("gunner", 215, o, n)
        self.assertTrue({"support_slide", "support_stance"} <= checks(r))
        self.assertEqual(r["findings"][0]["frames"], [27, 29])
        self.assertEqual(r["measurements"]["groups"][1]["pairs"][0]["shin_span"], 13)
        self.assertFalse(checks(analyze("gunner", 215, o, o)))

    def test_cross_group_same_phase(self):
        base = sprite(ry=383)
        o = {i: base for i in (26, 42, 83, 91, 99)}
        n = {**o, 42: sprite(r=266, ry=383), 91: sprite(ry=370)}
        r = analyze("gunner", 215, o, n)
        self.assertTrue({"support_phase_right", "support_variant_right"} <= checks(r))
        self.assertNotIn("support_phase_left", checks(r))
        self.assertEqual(r["findings"][-1]["frames"], [83, 91, 99])
        row = r["measurements"]["groups"][-1]["rows"][1]
        self.assertEqual(row["original"]["bottom"], row["patch"]["bottom"])
        self.assertEqual(row["patch"]["right"]["bottom"], 370)

    def test_generic_depth_and_bounce(self):
        o = {i: sprite(ry=378) for i in range(1, 5)}
        n = {i: sprite(ly=385-i%2, ry=385-i%2) for i in o}
        self.assertEqual(checks(analyze("other", 100, o, n)), {"support_depth", "support_bounce"})
        shifted = {i: sprite(220+i, 260+i, ry=378) for i in o}
        self.assertIn("support_slide", checks(analyze("other", 100, o, shifted)))
        edge = {**o, 2: sprite(l=223, r=263, ry=378)}
        self.assertIn("support_edge_flash", checks(analyze("other", 100, o, edge)))

    def test_mage_heel_and_combat_seam(self):
        o = {i: sprite(ly=385, ry=381) for i in range(11, 19)}
        n = {i: sprite(l=220-4*(i%2), ly=385, ry=381) for i in range(11, 15)}
        n.update({i: sprite(l=220+i-15, r=260+i-15, ly=385, ry=381) for i in range(15, 19)})
        r = analyze("mage", 174, o, n)
        self.assertEqual(checks(r), {"support_heel", "support_edges"})
        self.assertEqual(r["findings"][-1]["frames"], [18, 15])

    def test_mage_vertical_float_and_half_pixel(self):
        o = {i: sprite(l=220, r=238, ly=377+d, ry=374+d) for i, d in enumerate((0, -1, 0, 1), 19)}
        n = {i: a.copy() for i, a in o.items()}
        n[20][373, 246] = 0
        r = analyze("mage", 174, o, n)
        self.assertFalse(checks(r))
        self.assertFalse(r["measurements"]["missing"])
        n[22] = sprite(l=220, r=232, ly=378, ry=370)
        r = analyze("mage", 174, o, n)
        self.assertEqual(checks(r), {"support_hover_right"})
        seam = r["measurements"]["groups"][0]["pairs"][-1]
        self.assertEqual(seam["frames"], [22, 19])
        self.assertEqual((seam["right"]["dx"], seam["right"]["dy"]), (6, 5))

    def test_overlaps_and_gaps_are_not_passes(self):
        a = {1: sprite(), 2: sprite()}
        r = analyze("other", 10, a, {1: sprite(), 2: sprite(r=223)})
        self.assertFalse(checks(r))
        self.assertTrue(r["measurements"]["missing"])
        self.assertTrue(analyze("mage", 174, {}, {})["measurements"]["missing"])
        self.assertFalse(checks(analyze("other", 10, {1: sprite(), 3: sprite()}, {1: sprite(), 3: sprite(r=267)})))


if __name__ == "__main__":
    unittest.main()
