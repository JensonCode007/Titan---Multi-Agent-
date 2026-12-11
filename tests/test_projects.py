from datetime import datetime, timezone
from io import StringIO
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from titan.projects.commands import handle_project_command
from titan.projects.handover import format_handover, format_records
from titan.state import ConversationState


class ProjectHandoverTests(unittest.TestCase):
    def test_handover_shows_recorded_context_and_missing_references(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        entries = [
            (1, "decision", "Use PostgreSQL", "Supports transactions", "design.md", "open", created),
            (2, "blocker", "Waiting for credentials", "", "", "open", created),
            (3, "next_step", "Already completed", "", "", "done", created),
        ]
        result = format_handover((5, "Titan"), entries)
        self.assertIn("Use PostgreSQL", result)
        self.assertIn("Supports transactions", result)
        self.assertIn("design.md", result)
        self.assertIn("Reference: Not provided.", result)
        self.assertIn("references have not been verified", result)
        self.assertNotIn("Already completed", result)
        self.assertIn("Already completed", format_records((5, "Titan"), entries))

    @patch("titan.projects.commands.add_entry", return_value=4)
    def test_record_requires_selected_project_and_records_provenance(self, add):
        session = ConversationState(session_id=uuid4())
        with patch("sys.stdout", new_callable=StringIO):
            handle_project_command("/decision Use PostgreSQL", MagicMock(), session)
        add.assert_not_called()
        session.project_id = 42
        conn = MagicMock()
        answers = iter(["Reliable transactions", "architecture.md"])
        with patch("sys.stdout", new_callable=StringIO):
            handle_project_command("/decision Use PostgreSQL", conn, session, input_fn=lambda _: next(answers))
        add.assert_called_once_with(conn, 42, "decision", "Use PostgreSQL", "Reliable transactions", "architecture.md", session.session_id)

    @patch("titan.projects.commands.get_project", return_value=None)
    def test_unknown_project_does_not_change_selection(self, get):
        session = ConversationState(session_id=uuid4(), project_id=1)
        with patch("sys.stdout", new_callable=StringIO):
            handle_project_command("/project use 999", MagicMock(), session)
        self.assertEqual(session.project_id, 1)


if __name__ == "__main__":
    unittest.main()
