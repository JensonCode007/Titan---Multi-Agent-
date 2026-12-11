from titan.memory.vectors import serialize_vector


def embed_and_store(client, conn, content, source_agent, source_session_id=None):
    embedding = client.embed("search_document: " + content)
    vector = serialize_vector(embedding)
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO memory_facts
                       (content, embedding, source_agent, source_session_id, embedding_model)
                       VALUES (%s, %s::vector, %s, %s, %s) RETURNING id""",
                    (content, vector, source_agent, str(source_session_id) if source_session_id else None, client.embed_model))
        memory_id = cur.fetchone()[0]
    conn.commit()
    return memory_id


def list_memories(conn, limit=100):
    with conn.cursor() as cur:
        cur.execute("""SELECT id, content, source_agent, source_session_id, embedding_model, created_at
                       FROM memory_facts ORDER BY id DESC LIMIT %s""", (limit,))
        result = cur.fetchall()
    conn.commit()
    return result


def delete_memory(conn, memory_id):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM memory_facts WHERE id = %s RETURNING id", (memory_id,))
        deleted = cur.fetchone() is not None
    conn.commit()
    return deleted
