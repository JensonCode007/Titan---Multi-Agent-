# Titan V2: how this milestone works

## The original vision and RAG

The original draft describes an AI operating environment: specialized agents share organizational memory, plan and execute work, verify outputs, apply governance, and request human approval for important actions. Project handover is our first workflow for testing those ideas, not a replacement for that vision.

Retrieval-augmented generation (RAG) means retrieving relevant information and supplying it to a model as context for an answer. A sourced project question-answering feature would use RAG. A handover workflow can also coordinate work, create traceable deliverables, request approval, and record decisions. Those capabilities must be implemented and tested; they are not present merely because we call the system multi-agent. Existing products and frameworks already support parts of this vision, so differentiation remains a hypothesis to test with real users, not a claim of uniqueness.

See [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling), [Glean Agents](https://docs.glean.com/agents/overview/about-agents), and [Microsoft Agent Framework](https://learn.microsoft.com/agent-framework/overview).

## 1. Planner and specialists

Your V1 uses Gemini function declarations as handoffs. Titan V2 keeps that idea using Ollama tool schemas: the planner sees the conversation and selects a named route. Titan maps the route to a specialist. The planner's function call does not itself execute a tool; it is a structured suggestion. If no valid route is returned, Titan uses the general recall agent.

A specialist is a model call with a role, instructions, and a specific tool set. The current agents share one model; they are not independently trained models. The planner picks one specialist per request, so this milestone is routing, not yet a collaborative team workflow.

## 2. Tool calling and MCP

A tool declaration describes a function's name, purpose, and argument schema. The model chooses a function and arguments; Python validates the tool name against the available set and performs the call. Titan sends the result back to Ollama, which can answer or request another call. The loop stops after five rounds.

MCP is a protocol that standardizes discovery and execution of tools on a separate server. Titan starts the configured filesystem server, asks it for tool descriptions, converts their schemas to Ollama tool declarations, and invokes the selected tool. This prototype reconnects for each call; a persistent connection can be added later.

## 3. Governance and approvals

Titan checks the tool name in code, outside the model. Note reads and a small list of filesystem reads are allowed; other tool calls display their arguments and need the user to type `yes`. Unknown tools are rejected. Decisions and results are recorded in `activity_events`. This is an action-control mechanism, not a claim of legal or ethical certification. Read access can still expose sensitive data, and model instructions are not a security boundary.

## 4. Session history and long-term memory

Session history is an ordered sequence of user and assistant messages saved in PostgreSQL. When a session resumes, Titan reconstructs that sequence.

Optional long-term memory works differently. You enter a fact using `/remember`; the local `nomic-embed-text` model converts it to an embedding, a list of numbers representing the text. Titan stores the fact and embedding in pgvector. For a new prompt it embeds the prompt, calculates cosine distance, and retrieves nearby facts below a threshold. A smaller cosine distance means the vectors point in more similar directions; it does not prove relevance, truth, or currentness. The 0.32 threshold was inherited from the earlier prototype and is not calibrated on a representative evaluation set for this model. Titan labels retrieved facts as potentially outdated and untrusted. Memory is opt-in because it creates persistent personal data.

For example, Titan can store “Project Neptune uses PostgreSQL for task storage” and later retrieve it for “What database does Project Neptune use to store tasks?” The database also keeps the source session identifier, source, and embedding model. A session with no conversation turns may not appear in the session list, so the identifier is not yet a complete citation or audit trail. Titan only compares memories bearing the currently configured embedding model name: different models can produce incompatible vector spaces even when their dimensions match. Older records without a model name remain in the database but are not retrieved until they are re-embedded and labeled. Replacing a model under the same name is not automatically detected.

We tried automatic model-based extraction during this milestone. A structured JSON response made the format predictable, but the model still sometimes saved a general-knowledge question as a fact or omitted details. For now, an explicit `/remember` command saves exactly what you provide. Automatic extraction can be revisited after evaluating it against a representative test set.

On the local setup, pgvector runs inside the existing PostgreSQL container and V2 has a separate database from V1. `/remember TEXT` saves a fact; `/memories` lists saved facts; `/forget ID` removes a selected fact. These operations don't erase the original conversation. The storage is shared across sessions, so it is not ready for multiple users or separate projects.

## 5. Observability

Titan records the selected route, tool approval decision and result. Prometheus counters and timing histograms show usage and latency. These events explain observable actions, not hidden model reasoning or proof that an answer is correct.

## 6. Project knowledge and handover

Organizational memory needs more structure than a list of similar sentences. Titan now stores a project and links decisions, blockers and next steps to that project using a relational database key. When you request a handover, Titan reads records for that exact project and assembles a report. This step does not call a model, infer a reason, or verify a reference; missing context and references are explicitly shown as missing.

Each record includes its type, text, optional rationale and reference, creation time and source session. Blockers and next steps can be marked done; completed items remain visible in `/records`. This is a starting point for evidence and coordination, not yet a knowledge graph, agent collaboration, source verification, or access control. Project selection affects the handover commands and lasts only for the current run; global `/remember` retrieval is not project-scoped.

Edits now produce a before-and-after history in the same database transaction as the update. If another session changes a record while you are editing, Titan asks you to retry instead of silently overwriting the newer value. `/history` shows changes, source-link changes and blocker/next-step status changes; `/reopen` reverses a completion without erasing the earlier event. A session identifier is recorded, but it is not authenticated user identity.

You can also import a `.md` or `.txt` source. Titan stores a snapshot of its decoded text and a SHA-256 hash of the imported bytes. A hash helps identify which bytes were imported; it does not prove the document is true or support a particular claim. A project record can link to one snapshot from the same project, enforced by the database as well as the application. The handover displays that link; it does not read, search or verify the source and the model does not automatically receive it. This is provenance groundwork for a future evidence-review workflow.

## Roadmap

1. Expand live tests and migrations for Ollama, PostgreSQL/pgvector, and the filesystem server, and evaluate retrieval on a representative question set.
2. Add source search, verified excerpts and evidence-based handover review, including evaluation against real examples.
3. Add project-scoped memory and enforce user and project access boundaries.
4. Add multi-agent plans with task dependencies and review between agents.
5. Measure cost and quality before adding credits, reputation, adaptive routing and broader integrations.
6. Define the deployment, security, and usability requirements for a first release.
