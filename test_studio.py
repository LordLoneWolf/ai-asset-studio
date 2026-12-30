"""Run from the repository root with python -m unittest -v test_studio."""
import contextlib
import runpy
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parent / "ai_asset_studio"
core = runpy.run_path(str(SRC / "core.py"))
Queue = core["Queue"]
arrange = runpy.run_path(str(SRC / "layout.py"))["arrange"]


def glb(chunks):
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


# A JSON-only GLB with one space of padding to align the chunk.
JSON_DATA = b'{"asset":{"version":"2.0"}} '
JSON_CHUNK = struct.pack("<I4s", len(JSON_DATA), b"JSON") + JSON_DATA


class LayoutTests(unittest.TestCase):
    def test_row_clearance_uses_deepest_asset(self):
        items = [("deep", 2, 6), ("short", 4, 2), ("next", 2, 2)]
        result = arrange(items, gap=1, columns=2)
        self.assertEqual(result["short"], (5, 1, 0))
        self.assertEqual(result["next"], (1, 8, 0))

    def test_incomplete_last_row_restarts_at_left_edge(self):
        items = [("a", 2, 2), ("deepest", 4, 6), ("c", 2, 4), ("d", 6, 2), ("e", 2, 4)]
        result = arrange(items, gap=1, columns=3)
        self.assertEqual(result, {
            "a": (1, 1, 0),
            "deepest": (5, 3, 0),
            "c": (9, 2, 0),
            # Row two starts at y = 7: the deepest asset (6) plus the gap (1).
            "d": (3, 8, 0),
            "e": (8, 9, 0),
        })

    def test_axis_modes_override_columns(self):
        items = [("a", 2, 4), ("b", 4, 2)]
        self.assertEqual(arrange(items, 1, 1, "x")["b"], (5, 1, 0))
        self.assertEqual(arrange(items, 1, 9, "y")["b"], (2, 6, 0))

    def test_no_offset_and_empty(self):
        self.assertEqual(arrange([]), {})
        self.assertEqual(arrange([("a", 2, 3)], mode="none"), {"a": (0, 0, 0)})


class QueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.image = Path(tmp.name) / "house.png"
        self.image.write_bytes(b"queue fixture, never decoded")
        self.q = Queue(Path(tmp.name) / "workspace")
        self.assertEqual(self.q.add([self.image]), 1)
        self.job = self.q.jobs[0]

    def test_reopen_preserves_reference_and_skips_duplicates(self):
        reopened = Queue(self.q.root)
        self.assertEqual(reopened.add([self.image]), 0)
        self.assertEqual(reopened.jobs[0]["id"], self.job["id"])
        self.assertEqual(Path(self.job["reference"]).read_bytes(), self.image.read_bytes())

    def test_same_filename_in_another_folder(self):
        other = self.image.parent / "other" / self.image.name
        other.parent.mkdir()
        other.write_bytes(b"another image")
        self.assertEqual(self.q.add([other]), 1)
        self.assertNotEqual(self.job["reference"], self.q.jobs[1]["reference"])

    def test_add_reports_skipped_paths(self):
        new = self.image.parent / "tree.png"
        new.write_bytes(b"new image")
        text = self.image.parent / "notes.txt"
        text.write_text("not an image", encoding="utf-8")
        missing = self.image.parent / "missing.png"
        result = self.q.add([new, new, text, missing])
        self.assertIsInstance(result, int)
        self.assertEqual(result, 1)
        self.assertEqual((result.added, result.duplicates, result.unsupported, result.missing),
                         (1, 1, 1, 1))
        self.assertEqual(len(self.q.jobs), 2)
        self.assertEqual(result.summary(),
                         "Added 1 image(s); skipped 1 duplicate, 1 unsupported, 1 missing.")
        self.assertNotIn(str(self.image.parent), result.summary())

        fresh = self.image.parent / "bush.png"
        fresh.write_bytes(b"fresh image")
        clean = self.q.add([fresh])
        self.assertEqual(clean, 1)
        self.assertEqual(clean.summary(), "Added 1 image(s).")

    def test_job_counts_follow_active_stages_without_changing_checkpoints(self):
        stages = self.job["stages"]
        for stage in core["STAGES"][:-1]:
            stages[stage]["state"] = "done"
        stages["paint"] = {"state": "failed", "error": "paint error"}
        self.q.save()

        self.assertEqual(self.q.job_counts(core["STAGES"][:1]), (1, 0))
        self.assertEqual(self.q.job_counts(core["STAGES"]), (0, 1))
        self.assertEqual(self.q.jobs, Queue(self.q.root).jobs)
        self.assertEqual(stages["paint"], {"state": "failed", "error": "paint error"})

    def test_multiple_failed_stages_count_as_one_job(self):
        stages = self.job["stages"]
        self.assertEqual(self.q.job_counts(core["STAGES"]), (0, 0))
        stages["trellis"]["state"] = "failed"
        stages["paint"]["state"] = "failed"
        self.assertEqual(self.q.job_counts(core["STAGES"]), (0, 1))
        self.assertEqual(self.q.job_counts(core["STAGES"][:1]), (0, 1))

        other = self.image.parent / "tree.png"
        other.write_bytes(b"second image")
        self.q.add([other])
        for record in self.q.jobs[1]["stages"].values():
            record["state"] = "done"
        self.assertEqual(self.q.job_counts(core["STAGES"]), (1, 1))
        self.assertEqual(self.q.job_counts(core["STAGES"][:1]), (1, 1))

    def test_retry_respects_stage_order(self):
        stages = self.job["stages"]
        stages["trellis"]["state"] = "done"
        stages["scale"]["state"] = "failed"
        self.q.retry(self.job)
        self.assertEqual(self.q.eligible("scale"), [self.job])
        self.assertEqual(self.q.eligible("ultra"), [])
        self.assertEqual(self.q.eligible("trellis"), [])

    def test_glb_requires_a_complete_first_json_chunk(self):
        path = self.q.checkpoint(self.job, "trellis")
        path.write_bytes(glb(JSON_CHUNK))
        self.assertTrue(core["is_glb"](path))

        for case, data in [
            ("partial file header", b"truncated"),
            ("header only", glb(b"")),
            ("partial chunk header", glb(JSON_CHUNK[:4])),
            ("empty JSON", glb(struct.pack("<I4s", 0, b"JSON"))),
            ("truncated JSON", glb(JSON_CHUNK[:-4])),
            ("wrong type", glb(struct.pack("<I4s", len(JSON_DATA), b"BIN\0") + JSON_DATA)),
            ("unaligned JSON", glb(struct.pack("<I4s", len(JSON_DATA) - 1, b"JSON") + JSON_DATA[:-1])),
        ]:
            with self.subTest(case=case):
                path.write_bytes(data)
                self.assertFalse(core["is_glb"](path))

    def test_glb_checkpoint_reads_only_the_header(self):
        path = self.q.checkpoint(self.job, "trellis")
        json_data = b'{"asset":{"version":"2.0"},"buffers":[{"byteLength":3}]}'
        json_data += b" " * (-len(json_data) % 4)
        json_chunk = struct.pack("<I4s", len(json_data), b"JSON") + json_data
        bin_data = b"\x01\x02\x03\x00"  # Three bytes plus zero padding.
        bin_chunk = struct.pack("<I4s", len(bin_data), b"BIN\0") + bin_data
        path.write_bytes(glb(json_chunk + bin_chunk))

        with path.open("rb") as stream:
            recording = mock.Mock(wraps=stream)
            with mock.patch.object(Path, "open", return_value=contextlib.nullcontext(recording)):
                self.assertTrue(core["is_glb"](path))

        reads = recording.read.call_args_list
        self.assertTrue(reads)
        sizes = []
        for call in reads:
            size = call.args[0] if call.args else call.kwargs.get("size", -1)
            self.assertGreaterEqual(size, 0, "unbounded GLB read")
            sizes.append(size)
        self.assertLessEqual(sum(sizes), 20)
        recording.fileno.assert_called()

    def test_corrupt_scale_invalidates_downstream_only(self):
        for stage in core["STAGES"]:
            self.job["stages"][stage]["state"] = "done"
            self.q.checkpoint(self.job, stage).write_bytes(glb(JSON_CHUNK))
        self.q.checkpoint(self.job, "scale").write_bytes(glb(b""))
        self.job["dimensions"] = [1, 2, 3]
        self.q.validate_checkpoints()
        saved = Queue(self.q.root).jobs[0]
        self.assertIsNone(saved["dimensions"])
        self.assertEqual([saved["stages"][s]["state"] for s in core["STAGES"]],
                         ["done", "pending", "pending", "pending"])
