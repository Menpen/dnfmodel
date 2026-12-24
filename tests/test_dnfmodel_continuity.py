"""Synthetic controls for full playback, before/after comparisons and opaque matte."""
import hashlib
from pathlib import Path
import sys
import tempfile
from unittest import TestCase, mock
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from dnfmodel import continuity, matte, motion
from dnfmodel.common import UserError


class FullReview(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.p = Path(temp.name)
        self.bodies = [Image.new("RGBA", (14, 14), (64, 16, 36, 255)) for _ in range(4)]
        for i, im in enumerate(self.bodies):
            im.save(self.p / f"{i:04}.png")
        self.patch = list(self.bodies)
        self.ctx = mock.Mock(data={"frames":4}, row={"id":"demo"}, have=set(range(4)),
                             groups={"a":[0,1],"b":[2,3]})
        self.ctx.image.side_effect = lambda side, i: (self.patch if side == "new" else self.bodies)[i]
        self.ctx.sha.side_effect = lambda i: hashlib.sha256(self.patch[i].tobytes()).hexdigest()

    def scan(self):
        with mock.patch.object(motion,"Context",return_value=self.ctx):
            return continuity.scan("demo", self.p)

    def test_colour_change_even_at_the_boundary_and_adjacent_evidence(self):
        base = self.scan()
        self.assertTrue(base["covered"])
        self.assertEqual(base["changed"], [])
        self.patch[2] = Image.new("RGBA",(14,14),(244,218,160,255))
        report = self.scan()
        self.assertNotEqual(base["frame_digest"], report["frame_digest"])
        self.assertEqual(report["changed"], [3])
        self.assertEqual(report["style_review"], [3])
        self.assertEqual(report["review_frames"], [2,3,4])
        self.assertEqual(report["palette_transitions"], [[2,3],[3,4]])
        self.assertTrue(report["rows"][2]["boundary"])

    def test_missing_tail_and_ambiguous_group_cannot_pass(self):
        self.ctx.have.remove(3)
        self.ctx.groups["a"].append(2)
        report = self.scan()
        self.assertFalse(report["covered"])
        self.assertEqual(report["missing"], [4])
        self.assertEqual(report["unassigned_or_duplicate"], [3])

    def test_no_incomplete_baseline(self):
        (self.p / "0003.png").unlink()
        with self.assertRaises(UserError):
            self.scan()

    def test_no_source_matte_needs_a_disappearing_neutral_strip(self):
        pic = np.array(self.bodies[0])
        pic[3:7,5,:3] = 130
        self.assertFalse(matte.series({0:pic, 1:pic})[0]["review"])
        alt = pic.copy()
        alt[3:7,5,3] = 0
        self.assertTrue(matte.series({0:pic,1:alt})[0]["review"])
        pic[3:7,5,:3] = [255,200,32]
        self.assertFalse(matte.series({0:pic,1:alt})[0]["review"])
