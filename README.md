# Project Titan V2

An early local-first multi-agent assistant and learning project. This first milestone connects an Ollama planner, specialist agents, PostgreSQL session history and notes, optional pgvector memory, an MCP filesystem server, and human approval for changes. The first product workflow will be project knowledge and handover, a stepping stone toward the broader multi-agent operating environment in the original draft.

This is a foundation, not the complete Titan vision. The roadmap and a walkthrough of the concepts are in [docs/learning-and-roadmap.md](docs/learning-and-roadmap.md).

## What works in this milestone

- The planner chooses notes, filesystem, or general recall. A fallback handles an absent or unknown handoff.
- The notes agent can create, list, search and delete notes; mutations require explicit approval.
- The filesystem agent discovers tools from the official MCP filesystem server; tools outside a fixed read-only list require approval for each call.
- Session messages and tool decisions are saved in PostgreSQL. Sessions can be resumed.
- Optional long-term memory stores facts explicitly supplied by the user, saves Ollama embeddings in pgvector, and retrieves similar facts on later prompts. Saved facts include their source session and embedding model.
- Project handovers organize user-entered decisions, blockers and next steps by project and display their context and references.
- Project records can be edited with a change history and linked to snapshots of local Markdown or text sources.
- Prometheus metrics are exposed on localhost port 8000 by default.

## Prerequisites

Python 3.11+, PostgreSQL, and a running local Ollama installation with `qwen3:4b` (or another tool-capable model). Run `ollama pull qwen3:4b` if needed. For optional memory, PostgreSQL must have the pgvector extension installed and Ollama needs `nomic-embed-text` (`ollama pull nomic-embed-text`). For the filesystem agent, install Node.js/npm and set the sandbox path; the first use of `npx` may download the official filesystem MCP server.

1. Create a PostgreSQL database for Titan. The configured database user must be able to create tables. For memory it must also be able to create the `vector` extension (or an administrator must create it).
2. Create a virtual environment, activate it, and install `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env`. Set the database URL and Ollama model. Each setting must be a single `KEY=value` line; a database URL must not be split across lines. Keep the file private.
4. Optional: set `MCP_SANDBOX_PATH` to an existing directory you want the filesystem server to access.
5. Optional: set `TITAN_MEMORY_ENABLED=true` and `MEMORY_DATABASE_URL` to a pgvector-enabled database. It can be the same database as `DATABASE_URL`. Saved facts remain in the database. The default schema and retrieval prefixes are designed for 768-dimensional `nomic-embed-text` embeddings; changing models requires a migration and re-embedding, and the retrieval threshold needs evaluation.
6. Run `python -m titan.main`. Choose a previous session or start a new one. Enter `/quit` to exit.

When memory is enabled, use `/remember TEXT` to save a fact verbatim, `/memories` to inspect up to the 100 most recent facts, and `/forget ID` to delete one. Regular conversation is not automatically stored as long-term memory. Deleting a memory does not delete the original conversation or activity records. Memory is shared across sessions in the configured database and does not yet have project or user isolation.

Commands such as `/remember` belong to Titan's interactive prompt, not PowerShell. Start Titan first, choose a session if prompted, and enter the command after `You:` appears. Running `python titan/main.py` (including VS Code's “Run Python File” button) is also supported.

## Project handover

At Titan's `You:` prompt, try the following:

1. `/project new Titan` creates and selects a project. Use `/project list` and `/project use ID` to select it again later.
2. `/decision Use PostgreSQL` records a decision. Titan then asks for its context or rationale and an optional reference; press Enter to leave either blank.
3. `/blocker Waiting for access` and `/next Request access` record open work in the same way.
4. `/handover` displays recorded decisions, open blockers and next steps for the selected project. `/records` also shows completed work; `/done ID` marks a blocker or next step as done.

Projects and records persist in PostgreSQL. Project selection lasts for the current run, so select the project again after restarting. References are user-entered text and are not fetched or verified. The handover is assembled directly from records without an AI summary. Project selection scopes these project commands; it does not scope existing `/remember` facts or isolate users.

### Edit records and add sources

After selecting a project:

1. Enter `/records` to find a record ID, then `/edit ID`. Leave a field blank to keep it; enter `:clear` to clear its context or reference. `/history ID` shows before-and-after edits and status changes.
2. Enter `/source add "C:\path\design notes.md"` to import a UTF-8 `.md` or `.txt` file up to 256 KiB. `/source list` shows source IDs; `/source show ID` shows the saved contents.
3. Enter `/link ENTRY_ID SOURCE_ID` to connect one source snapshot to a record, then `/handover` to see that link. Use the IDs printed by Titan. `/unlink ENTRY_ID` removes the link; `/reopen ID` reopens completed work.

Each import stores a copy of the decoded text, its path, a SHA-256 hash of the original bytes, and the session in PostgreSQL. Changes to the original file do not update the saved snapshot: import it again and relink if you need a newer version. Imported text and edit history remain in the database, including any sensitive content; source deletion and history deletion are not yet available. A source link identifies material you chose; Titan does not verify its claims or automatically provide it to the model. Project selection is not user access control.

Tables are created on startup. Use a fresh database for this milestone: pre-existing tables from the prototype may have incompatible schemas. Conversation and activity records, including tool arguments and results, are stored in plaintext in your database; use a database you control.

## Test

```powershell
python -m unittest discover -s tests -v
```

These tests use fakes and do not require Ollama, a database, or MCP server. A real end-to-end run requires all relevant services.

To run the opt-in local integration checks (they use the configured database and MCP sandbox):

```powershell
$env:TITAN_LIVE_TESTS='1'
$env:TITAN_LIVE_MCP_TESTS='1'
$env:TITAN_LIVE_MEMORY_TESTS='1'
$env:TITAN_LIVE_PROJECT_TESTS='1'
python -m unittest discover -s tests -p test_live.py -v
```

The notes check creates and removes a test session and reads the notes in the configured database. The MCP check discovers filesystem tools and lists allowed directories. The memory check writes one synthetic fact, reconnects, retrieves it using a rephrased query, and removes it. The project checks create and remove isolated test projects and verify handovers, edit history, source snapshots and project boundaries. The model may take a while to load or answer on a CPU.

To additionally check the `/remember` command and delivery to a later session, set `TITAN_LIVE_MEMORY_WORKFLOW=1` before running the command. That test uses the local embedding model, mocks the planner and response agent, and removes its own synthetic records afterward.

## Limits

The application is a CLI prototype. Source imports currently support UTF-8 Markdown and text snapshots only; there is no document search, source deletion, verified citation, or AI-generated handover. It also lacks independent verification, organizational knowledge graphs, adaptive budgets or reputation, multi-user isolation, memory editing, and policy/legal compliance checks. Tool approvals cover the configured filesystem server and notes tools; they do not make arbitrary model outputs safe or establish a security boundary around the host. The MCP server is an external dependency, so use a sandbox directory containing only files you intend to expose. The default Ollama endpoint is local; a remote endpoint or cloud model has different privacy implications.
