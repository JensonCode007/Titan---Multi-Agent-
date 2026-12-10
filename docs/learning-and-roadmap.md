# Titan V2: how this milestone works

## 1. Planner and specialists

Your V1 uses Gemini function declarations as handoffs. Titan V2 keeps that idea: the planner sees the conversation and selects a named route. Titan maps the route to a specialist. The planner's function call does not itself execute a tool; it is a structured suggestion. If no valid route is returned, Titan uses the general recall agent.

A specialist is a model call with a role, instructions, and a specific tool set. The current agents share one model; they are not independently trained models. The planner picks one specialist per request, so this milestone is routing, not yet a collaborative team workflow.

## 2. Tool calling and MCP

A tool declaration describes a function's name, purpose, and argument schema. The model chooses a function and arguments; Python validates the tool name against the available set and performs the call. Titan sends the result back to Gemini, which can answer or request another call. The loop stops after five rounds.

MCP is a protocol that standardizes discovery and execution of tools on a separate server. Titan starts the configured filesystem server, asks it for tool descriptions, converts their schemas to Gemini declarations, and invokes the selected tool. This prototype reconnects for each call; a persistent connection can be added later.

## 3. Governance and approvals

Titan checks the tool name in code, outside the model. Note reads and a small list of filesystem reads are allowed; other tool calls display their arguments and need the user to type `yes`. Unknown tools are rejected. Decisions and results are recorded in `activity_events`. This is an action-control mechanism, not a claim of legal or ethical certification. Read access can still expose sensitive data, and model instructions are not a security boundary.

## 4. Session history and long-term memory

Session history is an ordered sequence of user and assistant messages saved in PostgreSQL. When a session resumes, Titan reconstructs that sequence.

Optional long-term memory works differently. Gemini extracts a short potential fact from a message and converts it to an embedding: a list of numbers representing the text. Titan stores the embedding in pgvector. For a new prompt it embeds the prompt, calculates cosine distance, and retrieves nearby facts below a threshold. A smaller cosine distance means the vectors point in more similar directions; it does not prove relevance, truth, or currentness. The 0.32 threshold is an initial heuristic, not a measured accuracy guarantee. Titan labels retrieved facts as potentially outdated and untrusted. Memory is opt-in because it creates persistent personal data and uses an external API.

## 5. Observability

Titan records the selected route, tool approval decision and result. Prometheus counters and timing histograms show usage and latency. These events explain observable actions, not hidden model reasoning or proof that an answer is correct.

## Roadmap

1. Validate the first slice with real Gemini, PostgreSQL/pgvector, and the filesystem server; add integration tests and migrations.
2. Add a verifier with explicit evidence and uncertainty, plus a user-facing activity viewer.
3. Add memory inspection, correction, deletion, provenance, and project boundaries.
4. Add multi-agent plans with task dependencies and review between agents.
5. Measure cost and quality before adding credits, reputation, adaptive routing and broader integrations.
6. Define the deployment, security, and usability requirements for a first release.
