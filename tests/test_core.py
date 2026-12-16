import tempfile
import unittest
from pathlib import Path

from foldorg.core.scanner import scan_folder
from foldorg.core.duplicate_detector import detect_duplicates
from foldorg.core.taxonomy import build_taxonomy_plan
from foldorg.core.file_operations import apply_moves, undo_moves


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
