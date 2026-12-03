import requests
import os
import json
import math
import pandas as pd
import joblib

def clean_text(text):
    if text is None or (isinstance(text, float) and math.isnan(text)) or str(text).strip() == "":
        return None
    return str(text).strip()

def embed_single(text):
    try:
        r = requests.post(
            "http://localhost:11434/api/embed",
            json={"model": "bge-m3", "input": [text]},
            timeout=60
        )
        response = r.json()
        if 'embeddings' in response:
            return response['embeddings'][0]
        return None
    except Exception as e:
        print(f"  ⚠ Single embed failed: {e}")
        return None

def embed_batch(texts, batch_size=500):
    all_embeddings = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        try:
            r = requests.post(
                "http://localhost:11434/api/embed",
                json={"model": "bge-m3", "input": batch},
                timeout=120
            )
            response = r.json()

            if 'embeddings' in response:
                all_embeddings.extend(response['embeddings'])
            else:
                print(f"  ⚠ Batch {i}-{i+len(batch)} failed, retrying one-by-one...")
                for text in batch:
                    emb = embed_single(text)
                    all_embeddings.append(emb)

        except Exception as e:
            print(f"  ⚠ Batch error: {e}, retrying one-by-one...")
            for text in batch:
                emb = embed_single(text)
                all_embeddings.append(emb)

    return all_embeddings


def main():
    json_dir = "json"
    jsons = sorted(os.listdir(json_dir))

    print(f"Total files found: {len(jsons)}\n")

    chunk_id = 0
    skipped = 0
    my_dicts = []

    for file_num, json_file in enumerate(jsons, 1):
        filepath = os.path.join(json_dir, json_file)

        try:
            with open(filepath, encoding="utf-8") as f:
                content = json.load(f)
        except Exception as e:
            print(f"[{file_num}/{len(jsons)}] ❌ Could not read {json_file}: {e}")
            continue

        chunks = content.get('chunks', [])
        if not chunks:
            print(f"[{file_num}/{len(jsons)}] ⏭ Skipping {json_file} — no chunks")
            continue

        # Clean texts
        text_list = []
        valid_chunks = []
        for chunk in chunks:
            text = clean_text(chunk.get('text'))
            if text is None:
                skipped += 1
                continue
            text_list.append(text)
            valid_chunks.append(chunk)

        if not text_list:
            print(f"[{file_num}/{len(jsons)}] ⏭ Skipping {json_file} — all chunks empty")
            continue

        print(f"[{file_num}/{len(jsons)}] Embedding {json_file} ({len(text_list)} chunks)...")

        embeddings = embed_batch(text_list, batch_size=20)

        for i, chunk in enumerate(valid_chunks):
            emb = embeddings[i] if i < len(embeddings) else None
            if emb is None:
                skipped += 1
                continue
            chunk['chunk_id'] = chunk_id
            chunk['embedding'] = emb
            my_dicts.append(chunk)
            chunk_id += 1

    if not my_dicts:
        print("\n❌ No embeddings created. Check your JSON files.")
        return

    df = pd.DataFrame.from_records(my_dicts)
    joblib.dump(df, 'embeddings.joblib')

    print(f"\n✅ Done!")
    print(f"   Embedded : {len(df)} chunks")
    print(f"   Skipped  : {skipped} chunks")
    print(f"   Saved to : embeddings.joblib")
    print(f"\n{df[['chunk_id', 'text']].head()}")


if __name__ == "__main__":
    
    main()
    
    
    
    
    
    
    
    




    