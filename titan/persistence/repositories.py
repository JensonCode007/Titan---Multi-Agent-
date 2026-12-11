from psycopg2.extras import Json


def save_turn(conn, session_id, turn_number, role, content):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO conversation_turns (session_id, turn_number, role, content) VALUES (%s, %s, %s, %s)",
                    (str(session_id), turn_number, role, Json(content)))
    conn.commit()


def log_event(conn, session_id, event_type, details):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO activity_events (session_id, event_type, details) VALUES (%s, %s, %s)",
                    (str(session_id), event_type, Json(details)))
    conn.commit()


def reload_prev_sessionData(conn):
    with conn.cursor() as cur:
        cur.execute("""SELECT DISTINCT ON (session_id) session_id, content->>'text', created_at
                       FROM conversation_turns WHERE role = 'user'
                       ORDER BY session_id, turn_number ASC""")
        result = cur.fetchall()
    conn.commit()
    return result


def get_last_turn_number(conn, session_id):
    with conn.cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(turn_number), 0) FROM conversation_turns WHERE session_id = %s", (str(session_id),))
        result = cur.fetchone()[0]
    conn.commit()
    return result


def get_content(conn, session_id):
    with conn.cursor() as cur:
        cur.execute("SELECT role, content FROM conversation_turns WHERE session_id = %s ORDER BY turn_number", (str(session_id),))
        result = [{"role": "assistant" if role in ("model", "assistant") else "user", "content": content["text"]}
                  for role, content in cur.fetchall() if role in ('user', 'model', 'assistant') and 'text' in content]
    conn.commit()
    return result


def save_notes(conn, note):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO notes (content) VALUES (%s) RETURNING id", (note,))
        note_id = cur.fetchone()[0]
    conn.commit()
    return {"id": note_id, "content": note}


def reload_notes(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT id, content FROM notes ORDER BY id")
        result = [{"id": row[0], "content": row[1]} for row in cur.fetchall()]
    conn.commit()
    return result


def find_notes_by_content(conn, search_term):
    with conn.cursor() as cur:
        cur.execute("SELECT id, content FROM notes WHERE content ILIKE %s ORDER BY id", (f"%{search_term}%",))
        result = [{"id": row[0], "content": row[1]} for row in cur.fetchall()]
    conn.commit()
    return result


def delete_note_by_id(conn, note_id):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM notes WHERE id = %s RETURNING id", (note_id,))
        deleted = cur.fetchone()
    conn.commit()
    return {"deleted": bool(deleted), "id": note_id}
