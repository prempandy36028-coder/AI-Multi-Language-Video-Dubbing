import whisper
import  json
model = whisper.load_model("base")
result = model.transcribe(
    audio="audio/audio/mp4_day3.mp3",
    language="english",
    task="translate",
    word_timesstamps=Flase
)

print(result["text"])
with open("output.json", "w") as f:
    json.dump(f, result)

