from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")

def get_embeddings(chunks):
    if not chunks:
        return []

    texts = [chunk["text"] for chunk in chunks]
    return model.encode(texts)