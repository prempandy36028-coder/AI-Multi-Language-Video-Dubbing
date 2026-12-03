import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
import joblib
import requests


# 🔹 Embedding function (bge-m3)
def create_embedding(text_list):
    r = requests.post(
        "http://localhost:11434/api/embed",
        json={
            "model": "bge-m3",
            "input": text_list
        }
    )
    r.raise_for_status()
    return r.json()["embeddings"]


# 🔹 Answer generation (llama3)
def generate_answer(context, question):
    prompt = f"""
    Answer the question based only on the context below.

    Context:
    {context}

    Question:
    {question}

    Give a clear and helpful answer:
    """

    r = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": "llama3",
            "prompt": prompt,
            "stream": False
        }
    )

    result = r.json()

    if "response" in result:
        return result["response"]
    else:
        return f"Error: {result}"


# 🔹 Load embeddings file
df = joblib.load("embeddings.joblib")


# 🔁 Continuous question loop
while True:
    query = input("\nAsk a question (type 'exit' to stop): ")

    if query.lower() == "exit":
        print("Goodbye 👋")
        break

    # 🔹 Step 1: Query embedding
    q_embed = create_embedding([query])[0]

    # 🔹 Step 2: Similarity search
    embeddings_matrix = np.vstack(df["embedding"].values)

    similarities = cosine_similarity(
        embeddings_matrix,
        [q_embed]
    ).flatten()

    # 🔹 Step 3: Top results
    top_k = 3
    idx = similarities.argsort()[::-1][:top_k]

    top_chunks = df.loc[idx]["text"].tolist()

    # 🔹 Step 4: Context combine
    context = "\n".join(top_chunks)

    # 🔹 Step 5: Generate answer
    answer = generate_answer(context, query)

    print("\n=== AI Answer ===")
    print(answer)