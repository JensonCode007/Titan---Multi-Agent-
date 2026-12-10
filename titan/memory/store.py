def embed_and_store(client, conn, content, source_agent):
    embedding = client.embed("search_document: " + content)
    vector = "[" + ",".join(str(float(v)) for v in embedding) + "]"
    with conn.cursor() as cur:
        cur.execute("INSERT INTO memory_facts (content, embedding, source_agent) VALUES (%s, %s::vector, %s)", (content, vector, source_agent))
    conn.commit()
