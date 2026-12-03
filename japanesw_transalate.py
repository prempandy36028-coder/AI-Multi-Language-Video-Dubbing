import whisper
import os
import subprocess
from deep_translator import GoogleTranslator
from gtts import gTTS

# ================= SETTINGS =================
VIDEO_PATH = "video/day_4.mp4"
TEMP_AUDIO = "temp_audio.mp3"
JAP_AUDIO = "japanese_audio.wav"
SRT_FILE = "subtitle.srt"
FINAL_VIDEO = "final_japanese_video.mp4"
# ============================================

print("🔹 Step 1: Extracting audio...")
subprocess.run([
    "ffmpeg", "-y",
    "-i", VIDEO_PATH,
    "-vn", "-acodec", "mp3",
    TEMP_AUDIO
], check=True)

print("🔹 Step 2: Hindi → English (Whisper)...")
model = whisper.load_model("base")
result = model.transcribe(TEMP_AUDIO, language="hi", task="translate")

print("🔹 Step 3: English → Japanese + subtitles...")
translator = GoogleTranslator(source="en", target="ja")

def format_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

srt_lines = []
full_japanese_text = ""

for i, seg in enumerate(result["segments"], start=1):
    en_text = seg["text"].strip().replace(":", " ")
    try:
        ja_text = translator.translate(en_text)
    except Exception:
        ja_text = en_text
    full_japanese_text += ja_text + " "
    start = format_time(seg["start"])
    end = format_time(seg["end"])
    srt_lines.append(f"{i}\n{start} --> {end}\n{ja_text}\n")

with open(SRT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(srt_lines))

print("🔹 Step 4: Generating Japanese voice...")
full_japanese_text = full_japanese_text.replace(":", " ")

# gTTS se mp3 save karo
tts = gTTS(full_japanese_text, lang="ja")
tts.save("temp_jap.mp3")

# mp3 ko WAV mein convert karo - 44100Hz stereo
subprocess.run([
    "ffmpeg", "-y",
    "-i", "temp_jap.mp3",
    "-ar", "44100",
    "-ac", "2",
    JAP_AUDIO
], check=True)
os.remove("temp_jap.mp3")

print("🔹 Step 5: Merging video + audio + subtitles into one file...")
srt_path = SRT_FILE.replace("\\", "/").replace(":", "\\:")
subtitle_filter = (
    f"subtitles={srt_path}:force_style="
    f"'FontName=MS Gothic,FontSize=18,PrimaryColour=&HFFFFFF,OutlineColour=&H000000,Outline=2,Alignment=2'"
)

subprocess.run([
    "ffmpeg", "-y",
    "-i", VIDEO_PATH,
    "-i", JAP_AUDIO,
    "-map", "0:v:0",
    "-map", "1:a:0",
    "-vf", subtitle_filter,
    "-c:v", "libx264",
    "-c:a", "aac",
    "-b:a", "192k",
    "-ar", "44100",
    "-ac", "2",
    "-shortest",
    FINAL_VIDEO
], check=True)

print("🔹 Step 6: Cleaning up...")
os.remove(TEMP_AUDIO)
os.remove(JAP_AUDIO)
os.remove(SRT_FILE)

print("\n✅ DONE!")
print(f"   📁 Output: {FINAL_VIDEO}")
print("   ✔ Japanese audio + video ek file mein")
print("   ✔ Japanese subtitles (timed)")