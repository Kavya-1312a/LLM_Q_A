from openai import OpenAI

from backend.config import GROQ_API_KEY

def ask_groq(context, question):
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured on the backend.")

    client = OpenAI(
        api_key=GROQ_API_KEY,
        base_url="https://api.groq.com/openai/v1"
    )

    grounded_instruction = (
        "You are a document question-answering assistant. Answer only using the provided document context. "
        "If the context does not contain the answer, say: \"I don't know from the provided document.\" "
        "Do not use outside knowledge and do not invent details."
    )

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        temperature=0,
        messages=[
            {"role": "system", "content": grounded_instruction},
            {
                "role": "user",
                "content": (
                    "Document context:\n"
                    f"{context}\n\n"
                    "Question:\n"
                    f"{question}"
                ),
            },
        ]
    )
    return response.choices[0].message.content
