import hashlib
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from titan.projects.commands import handle_project_command
from titan.projects.sources import MAX_SOURCE_BYTES, read_source
from titan.state import ConversationState


class SourceTests(unittest.TestCase):
    def test_import_captures_text_and_hash_from_a_path_with_spaces(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "design notes.md"
            data = "# Architecture\nPostgreSQL stores decisions.\n".encode("utf-8")
            path.write_bytes(data)
            name, resolved, content, digest = read_source(f'"{path}"')
            self.assertEqual(name, path.name)
            self.assertEqual(resolved, str(path.resolve()))
            self.assertEqual(content, data.decode("utf-8"))
            self.assertEqual(digest, hashlib.sha256(data).hexdigest())

    def test_rejects_oversized_binary_and_non_text_files(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, data in [("large.md", b"a" * (MAX_SOURCE_BYTES + 1)),
                               ("binary.txt", b"text\x00data"), ("invalid.txt", b"\xff"), ("pdf.pdf", b"text")]:
                path = Path(directory) / name
                path.write_bytes(data)
                with self.subTest(name=name), self.assertRaises(ValueError):
                    read_source(str(path))

    @patch("titan.projects.commands.update_entry", return_value=True)
    @patch("titan.projects.commands.get_entry", return_value={"title": "Old", "details": "Old detail", "reference": "ref", "source_id": None})
    def test_edit_keeps_blank_fields_and_can_clear_context(self, get, update):
        session = ConversationState(session_id=uuid4(), project_id=4)
        conn = MagicMock()
        answers = iter(["New title", ":clear", ""])
        with patch("sys.stdout", new_callable=StringIO):
            handle_project_command("/edit 7", conn, session, input_fn=lambda _: next(answers))
        update.assert_called_once_with(conn, 4, 7, {"title": "New title", "details": ""}, session.session_id,
                                       expected=get.return_value)

    @patch("titan.projects.commands.update_entry")
    @patch("titan.projects.commands.get_entry", return_value=None)
    def test_cannot_edit_or_link_a_record_from_another_project(self, get, update):
        session = ConversationState(session_id=uuid4(), project_id=1)
        with patch("sys.stdout", new_callable=StringIO):
            handle_project_command("/link 7 3", MagicMock(), session)
            handle_project_command("/edit 7", MagicMock(), session)
        update.assert_not_called()

    def test_migration_lock_timeout_reports_actionable_error(self):
        import psycopg2
        from titan.persistence.database import initialize_main
        conn = MagicMock()
        with patch("titan.persistence.database._initialize_main", side_effect=psycopg2.errors.LockNotAvailable("locked")):
            with self.assertRaisesRegex(RuntimeError, "Close other Titan sessions"):
                initialize_main(conn)
        conn.rollback.assert_called_once()


if __name__ == "__main__":
    unittest.main()
