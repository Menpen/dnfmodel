"""Offline CLI regression for seal. Each test creates tiny, real V2 IMG entries in synthetic NPKs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import unittest
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel import ROOT, Workspace  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from dnf_resources import write_npk, write_v2  # noqa: E402


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")


def load(path):
    return json.loads(path.read_text("utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files(folder):
    return {p.relative_to(folder).as_posix(): digest(p) for p in folder.rglob("*") if p.is_file()}


class Seal(Workspace):
    def setUp(self):
        super().setUp()
        self.run_cli("workspace")
        self.release = self.base / "封版 成品"
        self.moved = self.base / "已迁移 副本"
        self.design = self.work / "design" / "red"
        self.out = self.make("red", "bodyA")
        self.frame = self.out / "native_frames/0000.png"

    def make(self, pid, body, stem=None):
        stem = stem or pid
        design = self.work / "design" / pid
        out = self.work / "output" / (pid + "_v01")
        ref = self.work / "materials" / (pid + "_source") / "reference_composite" / "frames"
        native = out / "native_frames"
        for folder in (design, ref, native):
            folder.mkdir(parents=True)
        registry = self.work / "design/projects.json"
        rows = load(registry)
        rows["projects"].append(dict(id=pid, name=pid, current=pid, designs=[pid]))
        save(registry, rows)
        patch = dict(frames=2, out=out.name, npk_stem=stem, version=1, canvas=32, body=body, equipment="equipment",
                     materials=pid + "_source", **{"class": "fighter"})
        save(design / "patch.json", patch)
        save(design / "clips.json", dict(clips=[dict(action="待机", name="待机", start=0, end=1)]))
        tiles, metadata = [], []
        for i in range(2):
            tile = Image.new("RGBA", (8, 12), (205, 40, 15 + i, 255))
            tiles.append(tile)
            metadata.append(dict(x=3+i, y=6, canvas_width=32, canvas_height=32))
            # Invisible RGB may legitimately differ between the native frame and the cropped IMG.
            canvas = Image.new("RGBA", (32, 32), (16, 22, 28, 0))
            canvas.paste(tile, (3+i, 6))
            canvas.save(native / f"{i:04d}.png")
            canvas.save(ref / f"{i:04d}.png")
        batch = design / "sheets" / "final"
        batch.mkdir(parents=True)
        source = batch / "art.png"
        tiles[0].save(source)
        signature = hashlib.sha1((native / "0000.png").read_bytes()).hexdigest()[:16]
        saved = dict(source_copy=source.relative_to(self.work).as_posix(), source_sha256=digest(source),
                     frames=[dict(slot=0, sha=signature, sheet_box=[0, 0, 8, 12], offset=[3, 6], scale=1)])
        save(batch / "placement.json", dict(imports=[saved]))
        tiles[1].save(batch / "unused.png")
        npk = out / (stem + "_v01.NPK")
        entry = f"sprite/character/fighter/equipment/avatar/{body}.img"
        npk.write_bytes(write_npk([(entry, write_v2(tiles, metadata))]))
        save(out / "validation.json", dict(sha256=digest(npk), package=str(npk), frames=2,
                                           decoded_frames_match_rendered_pngs=True))
        return out

    def refuse(self, *args):
        r = self.run_cli("seal", *args, "--json", ok=False)
        self.assertNotEqual(r.returncode, 0, r)
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse(json.loads(r.stdout)["ok"])

    def test_portable_verified_copy_preserves_original_and_selected_sources(self):
        original = files(self.work)
        result = self.json_cli("seal", "create", "red", "--to", str(self.release), "--accepted", "已确认红衣")
        self.assertEqual(original, files(self.work))
        self.assertEqual(result, self.json_cli("seal", "verify", str(self.release)))
        item = result["projects"][0]
        self.assertTrue(item["offline_readback"])
        self.assertFalse(item["in_game"])
        self.assertEqual(item["appearance"], "已确认红衣")
        self.assertEqual(item["source_bound"], 1)
        self.assertEqual(item["sha256"], digest(self.out / item["package"]))
        migrated = self.json_cli("seal", "migrate", str(self.release), "--to", str(self.moved))
        self.assertEqual(migrated, self.json_cli("seal", "verify", str(self.moved)))
        self.assertEqual(files(self.release), files(self.moved))
        work = Path(migrated["workspace"])
        folder = work / "design/red"
        sources = load(folder / "final_sources.json")
        self.assertTrue((work / sources["1"]["source"]).is_file())
        self.assertFalse(sources["2"]["bound"])
        self.assertFalse((folder / "sheets/final/unused.png").exists())
        self.assertTrue((work / item["snapshot"] / "manifest.json").is_file())
        report = load(work / "output/red_v01/validation.json")
        self.assertEqual(digest(work / report["package"]), item["sha256"])
        self.assertFalse(Path(report["package"]).is_absolute())
        self.assertEqual(original, files(self.work))
        # An editable copy must be self-contained even when exported a second time.
        second = self.base / "再次封版"
        resealed = json.loads(self.run_cli("seal", "create", "red", "--to", str(second), "--json",
                                           env={"DNFMODEL_HOME": str(work)}).stdout)
        self.assertEqual(resealed["projects"][0]["source_bound"], 1)
        self.assertEqual(load(Path(resealed["workspace"]) / "design/red/sheets/final/placement.json"),
                         load(folder / "sheets/final/placement.json"))

    def test_moved_resume_separates_signoff_and_invalidates_stale_pixels(self):
        self.json_cli("seal", "create", "red", "--to", str(self.release), "--accepted", "外观通过")
        moved = self.json_cli("seal", "migrate", str(self.release), "--to", str(self.moved))
        home = Path(moved["workspace"])

        def resume():
            return json.loads(self.run_cli("resume", "red", "--json", env={"DNFMODEL_HOME": str(home)}).stdout)

        current = resume()
        self.assertEqual(current["stage"], "已封版")
        self.assertTrue(current["seal"]["current"])
        self.assertFalse(current["seal"]["in_game"])
        self.assertEqual(current["last_snapshot"]["frames"], 2)
        self.assertEqual("封版回读", current["last_export"]["label"])
        self.assertEqual(moved, self.json_cli("seal", "verify", str(self.moved)))
        path = home / "output/red_v01/native_frames/0001.png"
        path.write_bytes(self.frame.read_bytes())
        changed = resume()
        self.assertFalse(changed["seal"]["current"])
        self.assertNotEqual(changed["stage"], "已封版")
        self.assertIn("旧签收不适用", changed["next"])
        self.refuse("verify", str(self.moved))
        self.assertTrue(self.json_cli("seal", "verify", str(self.release))["ok"])

    def test_conflicts_split_on_resources_or_package_name(self):
        self.make("blue", "bodya")
        self.make("gold", "bodyB")
        self.make("white", "bodyC", stem="RED")
        result = self.json_cli("seal", "create", "red", "blue", "gold", "white", "--game-ok", "blue", "--to", str(self.release))
        self.assertEqual(result["default"], ["red", "gold"])
        self.assertEqual(result["alternates"], ["blue", "white"])
        self.assertEqual([r["id"] for r in result["projects"] if r["in_game"]], ["blue"])
        self.assertEqual({tuple(c["pair"]): c["overlap"] for c in result["conflicts"]},
                         {("red", "blue"): 1, ("red", "white"): 0})
        for name, ids in (("可共存合集", result["default"]), ("替换_blue", ["blue"]), ("替换_white", ["white"])):
            with zipfile.ZipFile(self.release / "交付" / (name + ".zip")) as archive:
                entries = [r for r in result["projects"] if r["id"] in ids]
                self.assertEqual(archive.namelist(), [r["package"] for r in entries])
                for row in entries:
                    self.assertEqual(hashlib.sha256(archive.read(row["package"])).hexdigest(), row["sha256"])

    def test_modified_pixels_or_invalid_provenance_cannot_be_published(self):
        for file in (self.frame, self.design / "sheets/final/art.png", self.out / "red_v01.NPK"):
            with self.subTest(path=file):
                original = file.read_bytes()
                if file == self.frame:
                    with Image.open(file) as image:
                        edited = image.copy()
                    edited.putpixel((3, 6), (1, 2, 3, 255))
                    edited.save(file)
                else:
                    file.write_bytes(original + b"changed")
                self.refuse("create", "red", "--to", str(self.release))
                self.assertFalse(self.release.exists())
                file.write_bytes(original)
        self.assertFalse(list(self.base.glob(".dnf-seal-*")))

    def test_corrupt_seal_refuses_verify_and_migration(self):
        result = self.json_cli("seal", "create", "red", "--to", str(self.release))
        root = self.release
        frame = Path(result["workspace"]) / "output/red_v01/native_frames/0000.png"
        for path in (root / "seal.json", root / "交付/可共存合集.zip", frame):
            data = path.read_bytes()
            path.write_bytes(data + b"changed")
            self.refuse("verify", str(root))
            self.refuse("migrate", str(root), "--to", str(self.moved))
            self.assertFalse(self.moved.exists())
            path.write_bytes(data)
        for name in ("extra.NPK", "extra.log"):
            extra = root / "交付" / name
            extra.write_bytes(b"extra")
            self.refuse("verify", str(root))
            extra.unlink()
        frame.unlink()
        self.refuse("verify", str(root))

    def test_no_overwrite_or_recursive_migration(self):
        self.json_cli("seal", "create", "red", "--to", str(self.release))
        before = files(self.release)
        self.refuse("create", "red", "--to", str(self.release))
        self.refuse("migrate", str(self.release), "--to", str(self.release / "copy"))
        self.moved.mkdir()
        (self.moved / "keep.txt").write_bytes(b"original")
        self.refuse("migrate", str(self.release), "--to", str(self.moved))
        self.assertEqual((self.moved / "keep.txt").read_bytes(), b"original")
        self.assertEqual(before, files(self.release))

    def test_source_output_and_workspace_settings_must_stay_private(self):
        patch = self.design / "patch.json"
        data = load(patch)
        save(self.work / ".local/dnf.json", dict(game="fixture"))
        for changed in (dict(out=str(self.out)), dict(out="../output/red_v01"),
                        dict(character=dict(reference_image=".local/dnf.json"))):
            with self.subTest(settings=changed):
                save(patch, dict(data, **changed))
                original = files(self.work)
                self.refuse("create", "red", "--to", str(self.release))
                self.assertEqual(original, files(self.work))
                self.assertFalse(self.release.exists())

    def test_workbench_pixel_edit_must_be_present_in_package(self):
        edit = self.design / "workbench/frame_edits/0000.json"
        save(edit, dict(schema=1, slot=0, offset=[0, 0], pixels=dict(picture=[[3, 6, 91, 2, 3, 255]])))
        original = files(self.work)
        self.refuse("create", "red", "--to", str(self.release))
        self.assertEqual(original, files(self.work))
        self.assertFalse(self.release.exists())


if __name__ == "__main__":
    unittest.main()
