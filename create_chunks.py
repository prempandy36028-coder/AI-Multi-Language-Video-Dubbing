import whisper
import json
import os

# Load model
model = whisper.load_model("large-v2")

# Get all audio files
audio_files = os.listdir("audio")

for a in audio_files:
    if "_" in a and a.endswith(".mp3"):

        # Split filename
        name = a.replace(".mp3", "")
        parts = name.split("_", 1)

        if len(parts) < 2:
            continue

        number = parts[0]
        title = parts[1]

        print("Processing:", a)

        # Transcribe
        result = model.transcribe(
            audio=f"audio/{a}",
            language="hi",
            task="translate",
            word_timestamps=False
        )

        # Create chunks
        chunks = []
        for segment in result["segments"]:
            chunks.append({
                "number": number,
                "title": title,
                "start": segment["start"],
                "end": segment["end"],
                "text": segment["text"]
            })

        # Metadata dictionary
        chunks_with_metadata = {
            "chunks": chunks,
            "text": result["text"]
        }

        # Make json folder if not exists
        os.makedirs("json", exist_ok=True)

        # Save JSON
        with open(f"json/{name}.json", "w", encoding="utf-8") as f:
            json.dump(chunks_with_metadata, f, indent=4, ensure_ascii=False)

        print("Saved:", f"json/{name}.json")
        