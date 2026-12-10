"""Opt-in smoke test against the configured Ollama model and PostgreSQL database."""
import os
import unittest
from uuid import uuid4


@unittest.skipUnless(os.getenv("TITAN_LIVE_TESTS") == "1", "set TITAN_LIVE_TESTS=1 to run local integration test")
class LiveWorkflowTests(unittest.TestCase):
    def test_notes_route_and_session_restore(self):
        from titan.config import DATABASE_URL
        from titan.integrations.ollama_client import OllamaClient
        from titan.orchestrator import handle_prompt
        from titan.persistence.database import create_main_connection, initialize_main
        from titan.persistence.repositories import get_content
        from titan.state import ConversationState

        conn = create_main_connection(DATABASE_URL)
        session_id = uuid4()
        try:
            initialize_main(conn)
            state = ConversationState(session_id=session_id)
            agent, answer = handle_prompt(OllamaClient(), conn, None, state, "Please list my saved notes using the notes tool.")
            self.assertEqual(agent, "notes")
            self.assertTrue(answer)
            self.assertEqual([row["role"] for row in get_content(conn, session_id)], ["user", "assistant"])
            with conn.cursor() as cur:
                cur.execute("SELECT details FROM activity_events WHERE session_id = %s AND event_type = 'tool_result'", (str(session_id),))
                results = [row[0] for row in cur.fetchall()]
            self.assertTrue(any(row.get("tool") == "list_notes" for row in results), "No notes tool result was recorded")
        finally:
            conn.rollback()
            with conn.cursor() as cur:
                cur.execute("DELETE FROM activity_events WHERE session_id = %s", (str(session_id),))
                cur.execute("DELETE FROM conversation_turns WHERE session_id = %s", (str(session_id),))
            conn.commit()
            conn.close()


@unittest.skipUnless(os.getenv("TITAN_LIVE_MCP_TESTS") == "1", "set TITAN_LIVE_MCP_TESTS=1 to run MCP smoke test")
class LiveMCPTests(unittest.TestCase):
    def test_filesystem_discovery_and_read_only_call(self):
        import asyncio
        from titan.integrations.mcp_client import call_tool, discover_tools

        async def run():
            _, names = await asyncio.wait_for(discover_tools(), timeout=120)
            self.assertIn("list_allowed_directories", names)
            result = await asyncio.wait_for(call_tool("list_allowed_directories", {}), timeout=120)
            self.assertFalse(result["is_error"])

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
