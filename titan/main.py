import sys
from pathlib import Path
from uuid import uuid4

# VS Code's "Run Python File" launches this file directly. In that mode Python
# puts titan/ rather than its parent on sys.path, so make the package importable.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from titan.integrations.ollama_client import OllamaClient
from titan.config import PROMETHEUS_PORT, DATABASE_URL, MEMORY_DATABASE_URL, MEMORY_ENABLED
from titan.persistence.database import create_main_connection, create_memory_connection, initialize_main, initialize_memory
from titan.persistence.repositories import reload_prev_sessionData, get_last_turn_number, get_content
from titan.observability.metrics import start_metrics_server
from titan.state import ConversationState
from titan.orchestrator import run_cli


def select_session(conn):
    sessions = reload_prev_sessionData(conn)
    if not sessions:
        print("No previous conversations found.")
        return None
    for index, (_, title, created_at) in enumerate(sessions):
        print(f"{index}. {title} | {created_at}")
    while True:
        choice = input("Enter an index or 'new': ").strip().lower()
        if choice == "new":
            return None
        try:
            index = int(choice)
            if 0 <= index < len(sessions):
                return sessions[index][0]
        except ValueError:
            pass
        print("Invalid selection.")


def main():
    missing = [name for name, value in [("DATABASE_URL", DATABASE_URL),
               ("MEMORY_DATABASE_URL", MEMORY_DATABASE_URL if MEMORY_ENABLED else "disabled")] if not value]
    if missing:
        raise SystemExit("Missing configuration: " + ", ".join(missing))
    main_conn = memory_conn = None
    try:
        main_conn = create_main_connection(DATABASE_URL)
        initialize_main(main_conn)
        if MEMORY_ENABLED:
            memory_conn = create_memory_connection(MEMORY_DATABASE_URL)
            initialize_memory(memory_conn)
        start_metrics_server(PROMETHEUS_PORT)
        session_id = select_session(main_conn)
        conversation = (ConversationState(session_id=session_id, turn_number=get_last_turn_number(main_conn, session_id),
                                          conversation_history=get_content(main_conn, session_id))
                        if session_id else ConversationState(session_id=uuid4()))
        run_cli(OllamaClient(), main_conn, memory_conn, conversation)
    finally:
        if main_conn:
            main_conn.close()
        if memory_conn:
            memory_conn.close()


if __name__ == "__main__":
    main()
