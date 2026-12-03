import json
import joblib
import requests

def create_embedding(text):
    r = requests.post(
        "http://localhost:11434/api/embed",
         headers={"Content-Type": "application/json"},
        json={
            "model": "bge-m3",
            "input": text
        }
    )
    
    

    embedding = r.json()['embeddings'][0]
    return embedding
  # make sure this is defined

chunk_id = 0
my_dicts = []

# -----------------------------
# Only one JSON file
# -----------------------------
json_file = "json/mp3.json"  # replace with your JSON file name

with open(json_file) as f:
    content = json.load(f)

print(f"Creating Embeddings for {json_file}")

# Extract all chunk texts
text_list = [c['text'] for c in content['chunks']]

# Create embeddings for all chunks
embeddings = [create_embedding(text) for text in text_list]

# Attach embeddings to chunks
print(embeddings)
for i, chunk in enumerate(content['chunks']):
    print(chunk)
    chunk['chunk_id'] = chunk_id
    chunk['embedding'] = embeddings[i]
    chunk_id += 1
    my_dicts.append(chunk)

# -----------------------------
# Save all chunks with embeddings

import pandas as pd
df = pd.DataFrame(my_dicts)
print(df)
joblib.dump(df, "embeddings.joblib")
print("Saved embeddings for one file successfully!")