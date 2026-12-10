def embed_and_store(client, conn, content, source_agent):
    response = client.models.embed_content(model="gemini-embedding-001", contents=content)
    vector = "[" + ",".join(str(float(v)) for v in response.embeddings[0].values) + "]"
    with conn.cursor() as cur:
        cur.execute("INSERT INTO memory_facts (content, embedding, source_agent) VALUES (%s, %s::vector, %s)", (content, vector, source_agent))
    conn.commit()
