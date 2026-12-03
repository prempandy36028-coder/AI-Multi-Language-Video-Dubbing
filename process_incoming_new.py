import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from read_chunks import create_embedding
import numpy as np
import joblib
import requests


def create_embedding(text_list):
    r = requests.post("http://localhost:11434/api/embed", json={
        "model": "bge-m3",
        "input": text_list
    })
    embedding = r.json()["embeddings"]  # Fixed: 'embedding' -> 'embeddings'
    return embedding


df = joblib.load('embeddings.joblib')

incoming_query = input("Ask a question: ")
question_embedding = create_embedding(incoming_query)[0]  # Fixed: added [0]

# Find similarities of question_embedding with other embeddings
similarities = cosine_similarity(np.vstack(df['embedding']), [question_embedding]).flatten()
print(similarities.shape)

top_results = 3
max_indx = similarities.argsort()[::-1][0:top_results]
print(max_indx)

new_df = df.loc[max_indx]
print(new_df[["title", "number", "text"]])
