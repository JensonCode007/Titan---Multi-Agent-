import json
import unittest
from unittest.mock import MagicMock, patch

from titan.agents.planner import choose_agent
from titan.governance.approvals import user_approval
from titan.governance.policies import requires_approval
from titan.integrations.mcp_client import declarations_from_tools, serialize_result
from titan.integrations.ollama_client import OllamaClient
from titan.orchestrator import execute_tool, run_agent
from titan.memory.vectors import serialize_vector


class GovernanceTests(unittest.TestCase):
    def test_mutating_and_unknown_tools_require_approval(self):
        self.assertFalse(requires_approval("notes", "list_notes"))
        self.assertTrue(requires_approval("notes", "save_note"))
        self.assertTrue(requires_approval("mcp", "write_file"))
        self.assertTrue(requires_approval("mcp", "unknown_tool"))

    def test_confirmation_must_be_explicit(self):
        self.assertFalse(user_approval("delete", {}, lambda _: "y"))
        self.assertTrue(user_approval("delete", {}, lambda _: " YES "))

    @patch("titan.orchestrator.log_event")
    def test_denied_tool_is_not_executed(self, log):
        with patch.dict("titan.orchestrator.NOTE_TOOLS", {"delete_note_by_id": MagicMock()}):
            from titan.tools.registry import NOTE_TOOLS
            result = execute_tool("notes", "delete_note_by_id", {"note_id": 7},
                                  MagicMock(), "session", {"delete_note_by_id"}, lambda *_: False)
            self.assertIn("declined", result["error"])
            NOTE_TOOLS["delete_note_by_id"].assert_not_called()
            self.assertFalse(log.call_args.args[3]["approved"])

    @patch("titan.orchestrator.log_event")
    def test_unknown_tool_cannot_be_called_even_if_approved(self, log):
        result = execute_tool("notes", "unknown", {}, MagicMock(), "session", set(), lambda *_: True)
        self.assertEqual(result["error"], "Tool is not available.")


class ModelFlowTests(unittest.TestCase):
    def test_planner_falls_back_when_model_does_not_handoff(self):
        client = MagicMock()
        client.chat.return_value = {"role": "assistant", "content": ""}
        self.assertEqual(choose_agent(client, []), "recall")

    def test_planner_selects_notes(self):
        client = MagicMock()
        client.chat.return_value = {"tool_calls": [{"function": {"name": "handoff_to_notes_agent", "arguments": {}}}]}
        self.assertEqual(choose_agent(client, []), "notes")

    @patch("titan.orchestrator.log_event")
    def test_agent_sends_tool_result_back_to_model(self, log):
        first = {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "list_notes", "arguments": {}}}]}
        client = MagicMock()
        client.chat.side_effect = [first, {"role": "assistant", "content": "You have one note."}]
        with patch.dict("titan.orchestrator.NOTE_TOOLS", {"list_notes": lambda conn: [{"id": 1, "content": "hello"}]}):
            answer = run_agent(client, "notes", [{"role": "user", "content": "List notes"}], [], MagicMock(), "session")
        self.assertEqual(answer, "You have one note.")
        response = client.chat.call_args.args[0][-1]
        self.assertEqual(response["tool_name"], "list_notes")
        self.assertEqual(json.loads(response["content"])["result"][0]["content"], "hello")

    def test_ollama_chat_and_embedding_use_native_api(self):
        client = OllamaClient()
        with patch.object(client, "_post", side_effect=[{"message": {"role": "assistant", "content": "hello"}}, {"embeddings": [[0.1, 0.2]]}]) as post:
            self.assertEqual(client.chat([{"role": "user", "content": "hi"}])["content"], "hello")
            self.assertEqual(client.embed("hi"), [0.1, 0.2])
        self.assertEqual(post.call_args_list[0].args[0], "/api/chat")
        self.assertEqual(post.call_args_list[1].args[0], "/api/embed")

class MCPTests(unittest.TestCase):
    def test_discovery_and_result_use_mcp_sdk_fields(self):
        from mcp.types import Tool, CallToolResult, TextContent
        tools = [Tool(name="read_file", description="Read a file", inputSchema={"type": "object", "properties": {}})]
        declarations, names = declarations_from_tools(tools)
        result = serialize_result(CallToolResult(content=[TextContent(type="text", text="hello")], isError=False))
        self.assertEqual(names, {"read_file"})
        self.assertEqual(declarations[0]["function"]["parameters"]["type"], "object")
        self.assertFalse(result["is_error"])
        self.assertEqual(result["content"][0]["text"], "hello")


class MemoryTests(unittest.TestCase):
    def test_rejects_invalid_embeddings(self):
        for vector in ([1.0] * 767, [0.0] * 768, [float("nan")] + [1.0] * 767):
            with self.assertRaises(ValueError):
                serialize_vector(vector)

    def test_retrieval_filters_by_embedding_model(self):
        from titan.memory.retriever import search_memory
        client = MagicMock(embed_model="nomic-embed-text")
        client.embed.return_value = [1.0] * 768
        conn = MagicMock()
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = []
        self.assertEqual(search_memory(client, conn, "test"), [])
        query, args = cursor.execute.call_args.args
        self.assertIn("embedding_model = %s", query)
        self.assertEqual(args[1], "nomic-embed-text")

    @patch("titan.orchestrator.embed_and_store")
    @patch("titan.orchestrator.run_agent", return_value="A response")
    @patch("titan.orchestrator.choose_agent", return_value="recall")
    @patch("titan.orchestrator.log_event")
    @patch("titan.orchestrator.search_memory", return_value=[{"id": 4, "content": "An earlier fact"}])
    @patch("titan.orchestrator.save_turn")
    @patch("titan.orchestrator.MEMORY_ENABLED", True)
    def test_normal_prompt_retrieves_memory_without_automatically_saving(self, save, search, log, choose, agent, store):
        from uuid import uuid4
        from titan.orchestrator import handle_prompt
        from titan.state import ConversationState
        session = ConversationState(session_id=uuid4())
        client, main_conn, memory_conn = MagicMock(), MagicMock(), MagicMock()
        handle_prompt(client, main_conn, memory_conn, session, "A prompt")
        self.assertEqual(agent.call_args.args[3][0]["id"], 4)
        store.assert_not_called()

    @patch("titan.orchestrator.handle_prompt")
    @patch("titan.orchestrator.embed_and_store", return_value=10)
    @patch("titan.orchestrator.delete_memory", return_value=True)
    @patch("titan.orchestrator.list_memories", return_value=[])
    @patch("builtins.input", side_effect=["/remember Project Atlas uses PostgreSQL.", "/remember", "/memories", "/forget 5", "/forget 0", "/quit"])
    def test_memory_commands_do_not_invoke_the_chat_model(self, prompt, listing, delete, store, handle):
        from titan.orchestrator import run_cli
        memory_conn = MagicMock()
        client, session = MagicMock(), MagicMock()
        run_cli(client, MagicMock(), memory_conn, session)
        store.assert_called_once_with(client, memory_conn, "Project Atlas uses PostgreSQL.", "user", session.session_id)
        listing.assert_called_once_with(memory_conn)
        delete.assert_called_once_with(memory_conn, 5)
        handle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
