"""Opt-in smoke test against the configured Ollama model and PostgreSQL database."""
import os
import unittest
from unittest.mock import patch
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


@unittest.skipUnless(os.getenv("TITAN_LIVE_MEMORY_TESTS") == "1", "set TITAN_LIVE_MEMORY_TESTS=1 to run memory test")
class LiveMemoryTests(unittest.TestCase):
    def test_store_reconnect_and_retrieve_with_provenance(self):
        from titan.config import MEMORY_DATABASE_URL
        from titan.integrations.ollama_client import OllamaClient
        from titan.memory.retriever import search_memory
        from titan.memory.store import embed_and_store, list_memories, delete_memory
        from titan.persistence.database import create_memory_connection, initialize_memory

        client = OllamaClient()
        source_session = uuid4()
        project = f"Neptune-{uuid4().hex[:8]}"
        fact = f"Project {project} uses PostgreSQL for task storage."
        conn = create_memory_connection(MEMORY_DATABASE_URL)
        memory_id = None
        try:
            initialize_memory(conn)
            memory_id = embed_and_store(client, conn, fact, "integration_test", source_session)
            conn.close()
            conn = create_memory_connection(MEMORY_DATABASE_URL)
            results = search_memory(client, conn, f"What database does Project {project} use to store tasks?", top_k=20)
            match = next((item for item in results if item["id"] == memory_id), None)
            self.assertIsNotNone(match, "The stored fact was not retrieved after reconnecting")
            self.assertEqual(match["source_session_id"], str(source_session))
            self.assertEqual(match["source_agent"], "integration_test")
            self.assertLess(match["distance"], 0.32)
            self.assertTrue(any(row[0] == memory_id for row in list_memories(conn)))
            self.assertTrue(delete_memory(conn, memory_id))
            self.assertFalse(delete_memory(conn, memory_id))
        finally:
            conn.rollback()
            if memory_id is not None:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM memory_facts WHERE id=%s", (memory_id,))
                conn.commit()
            conn.close()


@unittest.skipUnless(os.getenv("TITAN_LIVE_MEMORY_WORKFLOW") == "1", "set TITAN_LIVE_MEMORY_WORKFLOW=1 to run memory workflow")
class LiveMemoryWorkflowTests(unittest.TestCase):
    def test_explicit_memory_delivery_to_later_session(self):
        from titan.config import DATABASE_URL, MEMORY_DATABASE_URL
        from titan.integrations.ollama_client import OllamaClient
        from titan.orchestrator import handle_prompt, run_cli
        from titan.persistence.database import create_main_connection, create_memory_connection, initialize_main, initialize_memory
        from titan.state import ConversationState

        client = OllamaClient()
        main_conn = create_main_connection(DATABASE_URL)
        memory_conn = create_memory_connection(MEMORY_DATABASE_URL)
        first, second = ConversationState(session_id=uuid4()), ConversationState(session_id=uuid4())
        project = f"Atlas-{uuid4().hex[:8]}"
        fact = f"Project {project} uses PostgreSQL for task storage."
        try:
            initialize_main(main_conn)
            initialize_memory(memory_conn)
            with patch("builtins.input", side_effect=[f"/remember {fact}", "/quit"]):
                run_cli(client, main_conn, memory_conn, first)
            with patch("titan.orchestrator.MEMORY_ENABLED", True), \
                 patch("titan.orchestrator.choose_agent", return_value="recall"), \
                 patch("titan.orchestrator.run_agent", return_value="Test response") as run_agent:
                with memory_conn.cursor() as cur:
                    cur.execute("SELECT content FROM memory_facts WHERE source_session_id=%s", (str(first.session_id),))
                    saved = cur.fetchall()
                self.assertEqual(saved, [(fact,)])
                handle_prompt(client, main_conn, memory_conn, second,
                              f"What database does Project {project} use to store tasks?")
                memories = run_agent.call_args.args[3]
                self.assertTrue(any(item["source_session_id"] == str(first.session_id) for item in memories),
                                "The stored memory was not provided to the later session")
                with memory_conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) FROM memory_facts WHERE source_session_id=%s", (str(second.session_id),))
                    self.assertEqual(cur.fetchone()[0], 0, "A regular question should not be saved as memory")
        finally:
            main_conn.rollback()
            memory_conn.rollback()
            with main_conn.cursor() as cur:
                for session in (first.session_id, second.session_id):
                    cur.execute("DELETE FROM activity_events WHERE session_id=%s", (str(session),))
                    cur.execute("DELETE FROM conversation_turns WHERE session_id=%s", (str(session),))
            main_conn.commit()
            with memory_conn.cursor() as cur:
                cur.execute("DELETE FROM memory_facts WHERE source_session_id=%s", (str(first.session_id),))
            memory_conn.commit()
            main_conn.close()
            memory_conn.close()


@unittest.skipUnless(os.getenv("TITAN_LIVE_PROJECT_TESTS") == "1", "set TITAN_LIVE_PROJECT_TESTS=1 to run project handover test")
class LiveProjectTests(unittest.TestCase):
    def test_project_handover_persists_and_is_scoped(self):
        from io import StringIO
        from titan.config import DATABASE_URL
        from titan.persistence.database import create_main_connection, initialize_main
        from titan.persistence.projects import add_entry, create_project, get_project, list_entries, set_status, entry_history
        from titan.orchestrator import run_cli
        from titan.projects.handover import format_handover
        from titan.state import ConversationState

        conn = create_main_connection(DATABASE_URL)
        session = ConversationState(session_id=uuid4())
        project_ids = []
        try:
            initialize_main(conn)
            commands = [f"/project new Titan test {uuid4()}",
                        "/decision Use PostgreSQL", "Reliable transactions", "design.md",
                        "/blocker Waiting for credentials", "Need access", "",
                        "/next Request access", "Coordinate with the team", "ticket-123",
                        "/handover", "/quit"]
            with patch("sys.stdout", new_callable=StringIO) as output, patch("builtins.input", side_effect=commands):
                run_cli(None, conn, None, session)
                project_ids.append(session.project_id)
                self.assertIn("Use PostgreSQL", output.getvalue())
            other_id, _ = create_project(conn, f"Other test {uuid4()}")
            project_ids.append(other_id)
            add_entry(conn, other_id, "decision", "Other project's private decision", "", "", session.session_id)

            conn.close()

            conn = create_main_connection(DATABASE_URL)
            entries = list_entries(conn, project_ids[0])
            handover = format_handover(get_project(conn, project_ids[0]), entries)
            self.assertIn("Use PostgreSQL", handover)
            self.assertIn("design.md", handover)
            self.assertIn("Waiting for credentials", handover)
            self.assertIn("Request access", handover)
            self.assertNotIn("Other project's private decision", handover)
            blocker_id = next(row[0] for row in entries if row[1] == "blocker")
            decision_id = next(row[0] for row in entries if row[1] == "decision")
            self.assertFalse(set_status(conn, project_ids[0], decision_id, "done", session.session_id))
            self.assertFalse(set_status(conn, other_id, blocker_id, "done", session.session_id))
            self.assertTrue(set_status(conn, project_ids[0], blocker_id, "done", session.session_id))
            self.assertNotIn("Waiting for credentials", format_handover(get_project(conn, project_ids[0]), list_entries(conn, project_ids[0])))
            self.assertTrue(any(row[0] == blocker_id and row[5] == "done" for row in list_entries(conn, project_ids[0])))
            self.assertTrue(set_status(conn, project_ids[0], blocker_id, "open", session.session_id))
            self.assertEqual([row[3]["status"] for row in entry_history(conn, project_ids[0], blocker_id)], ["done", "open"])
        finally:
            conn.rollback()
            if session.project_id is not None and session.project_id not in project_ids:
                project_ids.append(session.project_id)
            if project_ids:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM projects WHERE id = ANY(%s)", (project_ids,))
                conn.commit()
            conn.close()


    def test_source_snapshot_edit_history_and_project_boundaries(self):
        from io import StringIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import psycopg2
        from titan.config import DATABASE_URL
        from titan.persistence.database import create_main_connection, initialize_main
        from titan.persistence.projects import (add_entry, add_source, create_project, entry_history, get_entry,
                                                get_source, list_entries, list_sources, update_entry)
        from titan.projects.commands import handle_project_command
        from titan.projects.handover import format_handover
        from titan.state import ConversationState

        conn = create_main_connection(DATABASE_URL)
        project_ids = []
        session = ConversationState(session_id=uuid4())
        try:
            initialize_main(conn)
            first, _ = create_project(conn, f"Source test {uuid4()}")
            project_ids.append(first)
            second, _ = create_project(conn, f"Other source test {uuid4()}")
            project_ids.append(second)
            session.project_id = first
            entry_id = add_entry(conn, first, "decision", "Old decision", "Original rationale", "", session.session_id)
            with TemporaryDirectory() as directory:
                path = Path(directory) / "design notes.md"
                path.write_text("# Evidence\nOriginal source text.", encoding="utf-8")
                with patch("sys.stdout", new_callable=StringIO):
                    handle_project_command(f'/source add "{path}"', conn, session)
                source_id = list_sources(conn, first)[0][0]
                path.write_text("Changed on disk", encoding="utf-8")
                self.assertIn("Original source text", get_source(conn, first, source_id)[3])
                self.assertIsNone(get_source(conn, second, source_id))

                answers = iter(["Updated decision", "Updated rationale", ""])
                old = get_entry(conn, first, entry_id)
                with patch("sys.stdout", new_callable=StringIO):
                    handle_project_command(f"/edit {entry_id}", conn, session, input_fn=lambda _: next(answers))
                    handle_project_command(f"/link {entry_id} {source_id}", conn, session)
                self.assertEqual(len(entry_history(conn, first, entry_id)), 2)
                history = entry_history(conn, first, entry_id)
                self.assertEqual(conn.info.transaction_status, psycopg2.extensions.TRANSACTION_STATUS_IDLE)
                self.assertEqual(history[0][2]["title"], "Old decision")
                self.assertEqual(history[0][3]["title"], "Updated decision")
                self.assertEqual(history[1][3]["source_id"], source_id)
                self.assertFalse(update_entry(conn, first, entry_id, {"source_id": source_id}, session.session_id))
                self.assertEqual(len(entry_history(conn, first, entry_id)), 2)
                handover = format_handover((first, "Test"), list_entries(conn, first))
                self.assertIn("Updated decision", handover)
                self.assertIn("design notes.md", handover)

                with patch("sys.stdout", new_callable=StringIO):
                    handle_project_command(f"/unlink {entry_id}", conn, session)
                    handle_project_command(f"/link {entry_id} {source_id}", conn, session)
                self.assertEqual(len(entry_history(conn, first, entry_id)), 4)

                other_source = add_source(conn, second, ("other.md", "other.md", "other", "0" * 64), session.session_id)
                with self.assertRaises(ValueError):
                    update_entry(conn, first, entry_id, {"source_id": other_source}, session.session_id)
                with self.assertRaises(ValueError):
                    update_entry(conn, first, entry_id, {"title": "Stale"}, session.session_id, expected=old)
                self.assertEqual(len(entry_history(conn, first, entry_id)), 4)
                with self.assertRaises(psycopg2.IntegrityError):
                    with conn.cursor() as cur:
                        cur.execute("UPDATE project_entries SET source_id = %s WHERE id = %s", (other_source, entry_id))
                conn.rollback()
                self.assertEqual(get_entry(conn, first, entry_id)["source_id"], source_id)
        finally:
            conn.rollback()
            if project_ids:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM projects WHERE id = ANY(%s)", (project_ids,))
                conn.commit()
            conn.close()

    def test_read_operations_release_transaction(self):
        import psycopg2
        from titan.config import DATABASE_URL
        from titan.persistence.database import create_main_connection, initialize_main
        from titan.persistence.projects import list_projects
        from titan.persistence.repositories import get_content, get_last_turn_number, reload_prev_sessionData

        conn = create_main_connection(DATABASE_URL)
        try:
            initialize_main(conn)
            for read in (lambda: reload_prev_sessionData(conn), lambda: get_last_turn_number(conn, uuid4()),
                         lambda: get_content(conn, uuid4()), lambda: list_projects(conn)):
                read()
                self.assertEqual(conn.info.transaction_status, psycopg2.extensions.TRANSACTION_STATUS_IDLE)
        finally:
            conn.close()

if __name__ == "__main__":
    unittest.main()
