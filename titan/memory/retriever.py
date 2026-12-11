from titan.memory.vectors import serialize_vector


def search_memory(client, conn, query_text, top_k=3, threshold=0.32):
    embedding = client.embed("search_query: " + query_text)
    vector = serialize_vector(embedding)
    with conn.cursor() as cur:
        cur.execute("""SELECT id, content, source_agent, source_session_id, created_at,
                              embedding <=> %s::vector AS distance
                       FROM memory_facts WHERE embedding_model = %s
                       ORDER BY distance LIMIT %s""", (vector, client.embed_model, top_k))
        result = [{"id": memory_id, "content": content, "source_agent": agent,
                   "source_session_id": str(session_id) if session_id else None,
                   "created_at": created_at.isoformat(), "distance": distance}
                  for memory_id, content, agent, session_id, created_at, distance in cur.fetchall()
                  if distance is not None and distance < threshold]
    conn.commit()
    return result
