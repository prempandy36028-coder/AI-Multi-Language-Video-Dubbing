import requests
import joblib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity


# -----------------------------
# Create embedding
# -----------------------------
def create_embedding(text):
    r = requests.post(
        "http://localhost:11434/api/embed",
        json={
            "model": "bge-m3",
            "input": text
        }
    )

    embedding = r.json()['embeddings'][0]   # important fix
    return embedding






# -----------------------------
# Load embeddings
# -----------------------------
df = joblib.load("embeddings.joblib")

print("Embeddings loaded:", df.shape)





# -----------------------------
# Convert embeddings to matrix
# -----------------------------
embedding_matrix = np.vstack(df["embedding"].values)




# -----------------------------
# Ask question
# -----------------------------
incoming_query = input("Ask a question: ")

question_embedding = create_embedding(incoming_query)




# -----------------------------
# Calculate similarity
# -----------------------------
similarities = cosine_similarity(
    embedding_matrix,
    [question_embedding]
).flatten()


# -----------------------------
# Top results
# -----------------------------
top_results = 5
max_indx = similarities.argsort()[::-1][:top_results]

results = df.iloc[max_indx]


# -----------------------------
# Print results
# -----------------------------
print("\nTop matching chunks:\n")

for i, row in results.iterrows():
    print("Title:", row["title"])
    print("Number:", row["number"])
    print("Text:", row["text"])
    print("-" * 60)
    
