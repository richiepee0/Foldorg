import tempfile
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

from foldorg.core.large_files import find_large_files
from foldorg.core.scanner import scan_folder
from foldorg.core.duplicate_detector import detect_duplicates
from foldorg.core.taxonomy import build_taxonomy_plan
from foldorg.core.file_operations import apply_moves, load_history, save_history, undo_moves
from foldorg.ui.compare_trees import after_structure
from foldorg.ui.main_window import analyze_folder


class FoldorgCoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_scan_collects_inventory(self):
        (self.root / "sample.pptx").write_bytes(b"slide")
        (self.root / "photo.png").write_bytes(b"image")
        (self.root / "sub").mkdir()
        result = scan_folder(str(self.root))
        self.assertEqual(result["file_count"], 2)
        self.assertEqual(result["folder_count"], 1)
        self.assertEqual(result["total_bytes"], 10)
        self.assertEqual({item["extension"] for item in result["files"]}, {".pptx", ".png"})

    def test_scan_rejects_a_folder_over_the_file_limit(self):
        for name in ("a.txt", "b.txt"):
            (self.root / name).write_text(name, encoding="utf-8")
        self.assertEqual(scan_folder(str(self.root), max_files=2)["file_count"], 2)
        with self.assertRaisesRegex(ValueError, "more than 1 files"):
            scan_folder(str(self.root), max_files=1)

    def test_taxonomy_leaves_hidden_and_system_files_in_place(self):
        for name in ("desktop.ini", ".env", "~$draft.docx", "notes.txt"):
            (self.root / name).write_text("x", encoding="utf-8")
        settings = {"duplicate_detection": False, "taxonomy": True}
        results = analyze_folder(str(self.root), settings, lambda *_: None, Event())
        self.assertEqual([move["source"] for move in results["taxonomy"]["moves"]], ["notes.txt"])



    def test_after_preview_drops_folders_the_moves_empty(self):
        moves = [{"source": "old/a.txt", "destination": "Documents/a.txt"}]
        self.assertEqual(after_structure(["b.xyz", "old/a.txt"], moves), ["Documents/a.txt", "b.xyz"])

    def test_apply_removes_emptied_folders_and_history_undoes_in_reverse(self):
        (self.root / "old" / "deep").mkdir(parents=True)
        (self.root / "old" / "deep" / "a.txt").write_text("a", encoding="utf-8")
        (self.root / "keep").mkdir()
        before = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*"))

        first = apply_moves(str(self.root), [{"source": "old/deep/a.txt", "destination": "Docs/a.txt"}])
        second = apply_moves(str(self.root), [{"source": "Docs/a.txt", "destination": "Final/b.txt"}])
        self.assertFalse((self.root / "old").exists())
        self.assertFalse((self.root / "Docs").exists())
        self.assertTrue((self.root / "keep").is_dir())

        state = self.root.parent / f"{self.root.name}-history.json"
        self.addCleanup(state.unlink, missing_ok=True)
        save_history(str(state), [{"root": str(self.root), "journal": j} for j in (first, second)])
        for entry in reversed(load_history(str(state))):
            undo_moves(entry["root"], entry["journal"])

        after = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*"))
        self.assertEqual(after, before)

    def test_large_files_are_filtered_and_sorted_largest_first(self):
        files = [
            {"relative_path": "small.bin", "size_bytes": 9},
            {"relative_path": "edge.bin", "size_bytes": 10},
            {"relative_path": "big.bin", "size_bytes": 30},
        ]
        result = find_large_files(str(self.root), files, threshold_bytes=10)
        self.assertEqual([item["relative_path"] for item in result["files"]], ["big.bin", "edge.bin"])
        self.assertEqual(result["large_total_bytes"], 40)

    def test_low_disk_space_is_flagged_below_ten_percent_free(self):
        for free, expected in ((9, True), (10, False)):
            usage = SimpleNamespace(total=100, used=100 - free, free=free)
            with patch("foldorg.core.large_files.shutil.disk_usage", return_value=usage):
                result = find_large_files(str(self.root), [])
            self.assertEqual(result["low_disk_space"], expected)

    def test_duplicate_detection_uses_content_not_name(self):
        content = b"same bytes"
        (self.root / "first.pdf").write_bytes(content)
        (self.root / "different-name.pdf").write_bytes(content)
        (self.root / "not-duplicate.pdf").write_bytes(b"other")
        inventory = scan_folder(str(self.root))
        result = detect_duplicates(str(self.root), inventory["files"])
        self.assertEqual(result["duplicate_group_count"], 1)
        self.assertEqual(set(result["groups"][0]["files"]), {"first.pdf", "different-name.pdf"})

    def test_taxonomy_proposes_extension_based_destinations(self):
        (self.root / "slides.pptx").write_bytes(b"slide")
        (self.root / "picture.PNG").write_bytes(b"image")
        (self.root / "song.mp3").write_bytes(b"audio")
        (self.root / "unknown.xyzabc").write_bytes(b"unknown")
        inventory = scan_folder(str(self.root))
        result = build_taxonomy_plan(str(self.root), inventory["files"])
        destinations = {item["source"]: item["destination"] for item in result["moves"]}
        self.assertEqual(destinations["slides.pptx"], "Presentations/slides.pptx")
        self.assertEqual(destinations["picture.PNG"], "Images/picture.PNG")
        self.assertEqual(destinations["song.mp3"], "Audio/song.mp3")
        self.assertEqual(result["uncategorized"], ["unknown.xyzabc"])

    def test_apply_and_undo_moves(self):
        (self.root / "report.pdf").write_bytes(b"report")
        inventory = scan_folder(str(self.root))
        taxonomy = build_taxonomy_plan(str(self.root), inventory["files"])
        journal = apply_moves(str(self.root), taxonomy["moves"])
        self.assertTrue((self.root / "PDFs" / "report.pdf").exists())
        self.assertFalse((self.root / "report.pdf").exists())
        undo_moves(str(self.root), journal)
        self.assertTrue((self.root / "report.pdf").exists())
        self.assertFalse((self.root / "PDFs" / "report.pdf").exists())

    def test_undo_removes_empty_destination_directories_created_by_foldorg(self):
        (self.root / "receipt.pdf").write_bytes(b"receipt")
        inventory = scan_folder(str(self.root))
        taxonomy = build_taxonomy_plan(str(self.root), inventory["files"])
        journal = apply_moves(str(self.root), taxonomy["moves"])

        self.assertTrue((self.root / "PDFs").is_dir())
        self.assertTrue(journal[0].get("created_directories"))

        removed = undo_moves(str(self.root), journal)

        self.assertTrue((self.root / "receipt.pdf").is_file())
        self.assertFalse((self.root / "PDFs").exists())
        self.assertIn("PDFs", removed)

    def test_undo_preserves_created_folder_if_user_puts_content_inside(self):
        (self.root / "receipt.pdf").write_bytes(b"receipt")
        inventory = scan_folder(str(self.root))
        taxonomy = build_taxonomy_plan(str(self.root), inventory["files"])
        journal = apply_moves(str(self.root), taxonomy["moves"])

        (self.root / "PDFs" / "user-note.txt").write_text("keep me", encoding="utf-8")
        removed = undo_moves(str(self.root), journal)

        self.assertTrue((self.root / "receipt.pdf").is_file())
        self.assertTrue((self.root / "PDFs" / "user-note.txt").is_file())
        self.assertNotIn("PDFs", removed)

    def test_undo_keeps_preexisting_destination_category_folder(self):
        (self.root / "Images").mkdir()
        (self.root / "photo.png").write_bytes(b"image")
        inventory = scan_folder(str(self.root))
        taxonomy = build_taxonomy_plan(str(self.root), inventory["files"])
        journal = apply_moves(str(self.root), taxonomy["moves"])

        undo_moves(str(self.root), journal)

        self.assertTrue((self.root / "Images").is_dir())
        self.assertTrue((self.root / "photo.png").is_file())


if __name__ == "__main__":
    unittest.main()
