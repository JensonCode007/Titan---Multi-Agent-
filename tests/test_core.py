import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from google.genai import types
from titan.agents.planner import choose_agent
from titan.governance.approvals import user_approval
from titan.governance.policies import requires_approval
from titan.orchestrator import execute_tool, run_agent
from titan.integrations.mcp_client import declarations_from_tools, serialize_result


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
    def test_planner_falls_back_to_recall_when_model_does_not_handoff(self):
        client = MagicMock()
        client.models.generate_content.return_value.function_calls = None
        self.assertEqual(choose_agent(client, []), "recall")

    @patch("titan.orchestrator.log_event")
    def test_agent_sends_tool_result_back_to_model(self, log):
        call = types.FunctionCall(name="list_notes", args={})
        content = types.Content(role="model", parts=[types.Part(function_call=call)])
        first = SimpleNamespace(function_calls=[call], candidates=[SimpleNamespace(content=content)])
        second = SimpleNamespace(function_calls=None, text="You have one note.")
        client = MagicMock()
        client.models.generate_content.side_effect = [first, second]
        with patch.dict("titan.orchestrator.NOTE_TOOLS", {"list_notes": lambda conn: [{"id": 1, "content": "hello"}]}):
            answer = run_agent(client, "notes", [types.Content(role="user", parts=[types.Part.from_text(text="List notes")])],
                               [], MagicMock(), "session")
        self.assertEqual(answer, "You have one note.")
        contents = client.models.generate_content.call_args.kwargs["contents"]
        response = contents[-1].parts[0].function_response
        self.assertEqual(response.name, "list_notes")
        self.assertEqual(response.response["result"][0]["content"], "hello")


class MCPTests(unittest.TestCase):
    def test_discovery_and_result_use_mcp_sdk_fields(self):
        from mcp.types import Tool, CallToolResult, TextContent
        tools = [
            Tool(name="read_file", description="Read a file", inputSchema={"type": "object", "properties": {}})
        ]
        declaration, names = declarations_from_tools(tools)
        result = serialize_result(CallToolResult(content=[TextContent(type="text", text="hello")], isError=False))
        self.assertEqual(names, {"read_file"})
        self.assertEqual(declaration.function_declarations[0].parameters_json_schema["type"], "object")
        self.assertFalse(result["is_error"])
        self.assertEqual(result["content"][0]["text"], "hello")


if __name__ == "__main__":
    unittest.main()
