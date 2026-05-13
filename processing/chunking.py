def chunk_documents(documents, chunk_size=800, overlap=120):
    chunks = []

    for doc in documents:
        text = doc["text"]
        source = doc["source"]
        start = 0
        chunk_index = 0

        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end].strip()

            if chunk:
                chunks.append({
                    "text": chunk,
                    "source": source,
                    "chunk_index": chunk_index
                })

            chunk_index += 1
            start += chunk_size - overlap

    return chunks