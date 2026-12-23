import tempfile
import unittest
from pathlib import Path
from threading import Event
from foldorg.core.scan_cancellation import ScanCancelled
from foldorg.core.scanner import scan_folder
from foldorg.core.duplicate_detector import detect_duplicates, _sha256_file
from foldorg.core.taxonomy import build_taxonomy_plan

class ScanCancellationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
    def tearDown(self):
        self.temp.cleanup()
    def test_inventory_scan_stops_when_cancelled(self):
        (self.root / "sample.txt").write_text("sample", encoding="utf-8")
        event = Event(); event.set()
        with self.assertRaises(ScanCancelled):
            scan_folder(str(self.root), cancel_event=event)
    def test_duplicate_analysis_stops_when_cancelled(self):
        data = b"same content"
        (self.root / "one.bin").write_bytes(data)
        (self.root / "two.bin").write_bytes(data)
        files = [{"relative_path": "one.bin", "size_bytes": len(data)},
                 {"relative_path": "two.bin", "size_bytes": len(data)}]
        event = Event(); event.set()
        with self.assertRaises(ScanCancelled):
            detect_duplicates(str(self.root), files, cancel_event=event)
    def test_taxonomy_planning_stops_when_cancelled(self):
        event = Event()
        event.set()
        files = [{"relative_path": "slides.pptx", "extension": ".pptx"}]
        with self.assertRaises(ScanCancelled):
            build_taxonomy_plan(str(self.root), files, cancel_event=event)

    def test_hashing_stops_when_cancelled(self):
        path = self.root / "large.bin"
        path.write_bytes(b"x" * (1024 * 1024))
        event = Event(); event.set()
        with self.assertRaises(ScanCancelled):
            _sha256_file(path, cancel_event=event)

if __name__ == "__main__":
    unittest.main()
