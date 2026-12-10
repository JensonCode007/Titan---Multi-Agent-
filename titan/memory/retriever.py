def search_memory(client, conn, query_text, top_k=3, threshold=0.32):
    embedding = client.embed("search_query: " + query_text)
    vector = "[" + ",".join(str(float(v)) for v in embedding) + "]"
    with conn.cursor() as cur:
        cur.execute("SELECT content, embedding <=> %s::vector AS distance FROM memory_facts ORDER BY distance LIMIT %s", (vector, top_k))
        return [content for content, distance in cur.fetchall() if distance is not None and distance < threshold]
