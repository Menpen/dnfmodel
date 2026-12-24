"""Native-pixel portrait checks. These fixtures need no installed game or artwork."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from dnfmodel import portrait


def sprite(scale=1):
    a = np.zeros((100, 100, 4), np.uint8)
    x, y = np.meshgrid((np.arange(100)-50)/scale, (np.arange(100)-40)/scale)
    a[(abs(x) < 9) & (abs(y) < 10)] = [40, 40, 40, 255]
    a[(abs(x) < 8) & (abs(y) < 9)] = [218, 190, 160, 255]
    a[(abs(x-2) < 3) & (abs(y-1) < 2)] = [40, 25, 30, 255]
    a[(abs(x+5) < 3) & (y < 2) & (y > -8)] = [80, 20, 30, 255]
    a[(abs(x-2) < 4) & (abs(y-6) < 1)] = [150, 20, 30, 255]
    return a


def pair(b, *, reference=None, torso=False, hidden=False):
    a = sprite()
    visible = [[50, 40], None if hidden else [50, 40]]
    return portrait.analyze([7, 9], {7: a, 9: a if reference is None else reference},
                            {7: a, 9: b}, None if torso else visible, visible if torso else None,
                            'idle', False)


def checks(out):
    json.dumps(out, allow_nan=False)
    return [f['check'] for f in out['findings']]


class PortraitTests(unittest.TestCase):
    def test_translation_and_aligned_difference_are_independent(self):
        b = np.roll(sprite(), 3, axis=0)
        out = pair(b)
        self.assertEqual(checks(out), ['portrait_shift'])
        evidence = out['measurements']['pairs'][0]['face']
        self.assertEqual(evidence['residual'], [0, 3])
        self.assertEqual(evidence['patch']['tone']['aligned_mae'], 0)
        self.assertEqual(checks(pair(b, torso=True)), ['torso_shift'])
        self.assertEqual(checks(pair(np.roll(sprite(), 1, axis=0),
                                     reference=np.roll(sprite(), 1, axis=0))), [])

    def test_matching_reference_and_explicit_loop(self):
        seq = {8: sprite(), 5: np.roll(sprite(), 1, axis=0), 6: np.roll(sprite(), 2, axis=0)}
        centers = [[50, 40], [50, 41], [50, 42]]
        out = portrait.analyze(list(seq), seq, seq, centers, None, 'walk', True)
        self.assertEqual(checks(out), [])
        self.assertEqual([p['frames'] for p in out['measurements']['pairs']], [[8, 5], [5, 6], [6, 8]])
        self.assertTrue(out['measurements']['pairs'][-1]['seam'])

    def test_no_anchor_blank_and_reversal_are_not_verdicts(self):
        for out, state in [(pair(sprite(), hidden=True), 'no_data'),
                           (pair(np.flip(sprite(), axis=1)), 'turn'),
                           (pair(np.zeros_like(sprite())), 'no_texture')]:
            self.assertEqual(checks(out), [])
            self.assertEqual(out['measurements']['pairs'][0]['face']['state'], state)

    def test_texture_scale_fit(self):
        for ratio in [.8, 1.2]:
            self.assertIn('portrait_shape', checks(pair(sprite(ratio))))
            self.assertIn('torso_shape', checks(pair(sprite(ratio), torso=True)))

    def test_luma_colour_and_outline_separate_from_motion(self):
        for rgb, border in [([19, 19, 19], False), ([-30, 18, 0], False), ([45, 45, 45], True)]:
            b = sprite()
            mask = (b[..., 0] == 40) if border else (b[..., 3] > 0)
            b[mask, :3] = (b[mask, :3]+rgb).clip(0, 255)
            self.assertEqual(checks(pair(b)), ['portrait_tone'])
            self.assertEqual(checks(pair(b, reference=b)), [])

    def test_dark_stroke_does_not_measure_head_size(self):
        a = sprite()
        a[36:47, 48:56] = [120, 100, 95, 255]
        a[38:41, 49:54] = [30, 20, 10, 255]
        a[41:46, 49:55] = [220, 175, 154, 255]
        b = a.copy()
        b[38:41, 52:54] = [120, 100, 95, 255]
        detail = portrait._detail(a, [50, 40], True)
        self.assertIsNotNone(detail)
        self.assertEqual(detail['ink_width'], 5)
        self.assertEqual(portrait._detail(b, [50, 40], True)['ink_width'], 3)
        out = portrait.analyze([7, 8], {7: a, 8: a}, {7: a, 8: b},
                               [[50, 40]]*2, [[38, 60]]*2, 'run', False)
        self.assertIn('portrait_detail', checks(out))
        self.assertNotIn('portrait_shape', checks(out))

    def test_original_pose_change_and_missing_images_do_not_pass(self):
        a = sprite()
        b = np.roll(a, 4, axis=1)
        out = portrait.analyze([9, 10, 11], {9: a, 10: b}, {9: a, 10: a},
                               [[50, 40], [54, 40], [50, 40]], [], 'standard', False)
        self.assertEqual(checks(out), [])
        self.assertEqual([p['face']['state'] for p in out['measurements']['pairs']],
                         ['pose_change', 'no_data'])

    def test_ornament_projection_separate_from_head_scale(self):
        a = sprite()
        a[36:47, 48:56] = [120, 100, 95, 255]
        a[38:41, 49:54] = [30, 20, 10, 255]
        a[41:46, 49:55] = [220, 175, 154, 255]
        a[25:29, 41:44] = a[25:29, 57:60] = [200, 200, 200, 255]
        b = a.copy()
        b[25:29, 57:60] = 0
        b[25:29, 55:58] = [200, 200, 200, 255]
        out = portrait.analyze([24, 25], {24: a, 25: a}, {24: a, 25: b},
                               [[50, 40]]*2, [[38, 60]]*2, 'run', False)
        self.assertEqual(checks(out), ['portrait_detail'])
        self.assertEqual([r['candidate']['span'] for r in out['measurements']['frames']], [16, 14])


if __name__ == '__main__':
    unittest.main()
