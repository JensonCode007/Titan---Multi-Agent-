import json
import unittest
from unittest.mock import MagicMock, patch

from titan.agents.planner import choose_agent
from titan.governance.approvals import user_approval
from titan.governance.policies import requires_approval
from titan.integrations.mcp_client import declarations_from_tools, serialize_result
from titan.integrations.ollama_client import OllamaClient
from titan.orchestrator import execute_tool, run_agent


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


if __name__ == "__main__":
    unittest.main()
