import io
import json
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path

from foldorg.core.ai_client import (
    AIError, request_key, request_plan, request_plan_in_batches, reuse_or_request,
)
from foldorg.core.ai_payload import AI_BATCH_SIZE, build_payload
from foldorg.core.ai_plan import build_ai_plan
from foldorg.core.file_operations import apply_moves, undo_moves
from foldorg.core.scanner import scan_folder


class AIOrganizerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def _payload(self, include_excerpts=False):
        return build_payload(str(self.root), scan_folder(str(self.root))["files"], include_excerpts)

    def test_excerpts_are_sent_only_when_opted_in(self):
        with zipfile.ZipFile(self.root / "a.docx", "w") as archive:
            archive.writestr("word/document.xml", "<w:p><w:r><w:t>Bud</w:t></w:r><w:r>"
                                                  "<w:t>get &amp; plan</w:t></w:r></w:p>")
        (self.root / "broken.pdf").write_bytes(b"not a pdf")
        (self.root / ".env").write_text("SECRET=1", encoding="utf-8")

        without = self._payload()
        with_text = self._payload(include_excerpts=True)

        self.assertEqual([item["path"] for item in without["files"]], ["a.docx", "broken.pdf"])
        self.assertFalse(any("excerpt" in item for item in without["files"]))
        self.assertEqual(with_text["files"][0]["excerpt"], "Budget & plan")
        self.assertNotIn("excerpt", with_text["files"][1])
        self.assertNotIn(str(self.root), json.dumps(with_text))

    def test_unsafe_suggestions_are_rejected(self):
        for name in ("a.txt", "b.txt", "c.txt", "d.txt", "e.txt", "taken.txt"):
            (self.root / name).write_text(name, encoding="utf-8")
        payload = self._payload()
        suggestions = [
            (0, "..", "a.txt"), (1, "", "b.exe"), (2, "", "CON.txt"),
            (3, "Notes", "same.txt"), (4, "notes", "SAME.txt"), (99, "", "ghost.txt"),
        ]
        response = {"naming_convention": "x", "files": [
            {"id": i, "folder": folder, "name": name, "reason": ""}
            for i, folder, name in suggestions
        ] + [{"id": 5, "folder": "", "name": "a.txt", "reason": ""}]}

        plan = build_ai_plan(str(self.root), payload, response)

        self.assertEqual([move["source"] for move in plan["moves"]], ["d.txt"])
        self.assertEqual({item["source"] for item in plan["conflicts"]},
                         {"a.txt", "b.txt", "c.txt", "e.txt", "taken.txt"})

    def test_accepted_rename_can_be_applied_and_undone(self):
        (self.root / "final_v2.txt").write_text("report", encoding="utf-8")
        response = {"naming_convention": "Project_Type", "files": [
            {"id": 0, "folder": "Alpha/Reports", "name": "Alpha_Report.txt", "reason": ""}]}
        plan = build_ai_plan(str(self.root), self._payload(), response)

        journal = apply_moves(str(self.root), plan["moves"])
        self.assertTrue((self.root / "Alpha" / "Reports" / "Alpha_Report.txt").is_file())
        undo_moves(str(self.root), journal)

        self.assertTrue((self.root / "final_v2.txt").is_file())
        self.assertFalse((self.root / "Alpha").exists())

    def test_client_reads_structured_output_without_storing(self):
        plan = {"naming_convention": "x", "files": []}
        sent = {}

        def opener(request, timeout):
            sent.update(json.loads(request.data))
            return io.BytesIO(json.dumps({"status": "completed", "output": [
                {"type": "reasoning"},
                {"type": "message", "content": [{"type": "output_text", "text": json.dumps(plan)}]},
            ]}).encode())

        self.assertEqual(request_plan("key", "model", {"files": []}, opener=opener), plan)
        self.assertFalse(sent["store"])

    def test_large_folders_are_sent_in_batches_with_one_convention(self):
        payload = {"folder_name": "x", "files": [{"id": i} for i in range(AI_BATCH_SIZE + 1)]}
        calls = []

        def send(key, model, part, instructions):
            calls.append((len(part["files"]), instructions))
            # An id from outside the batch must be ignored.
            return {"naming_convention": "A_B", "files": [{"id": part["files"][0]["id"]}, {"id": -1}]}

        result = request_plan_in_batches("key", "model", payload, send=send)

        self.assertEqual([size for size, _ in calls], [AI_BATCH_SIZE, 1])
        self.assertIn("A_B", calls[1][1])
        self.assertEqual([item["id"] for item in result["files"]], [0, AI_BATCH_SIZE])

    def test_an_unchanged_request_reuses_the_saved_answer(self):
        cache, calls = self.root / "cache.json", []

        def fetch():
            calls.append(1)
            return {"files": [len(calls)]}

        key = request_key("model", {"files": []})
        first = reuse_or_request(cache, key, fetch)
        second = reuse_or_request(cache, key, fetch)

        self.assertEqual(first, ({"files": [1]}, False))
        self.assertEqual(second, ({"files": [1]}, True))
        self.assertNotEqual(request_key("model", {"files": []}, "by year"), key)

    def test_client_explains_a_rejected_key(self):
        def opener(request, timeout):
            body = io.BytesIO(b'{"error": {"message": "bad key"}}')
            raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", {}, body)

        with self.assertRaisesRegex(AIError, "rejected the API key"):
            request_plan("key", "model", {"files": []}, opener=opener)


if __name__ == "__main__":
    unittest.main()
