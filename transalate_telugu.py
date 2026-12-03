import whisper
import os
import subprocess
from deep_translator import GoogleTranslator
from gtts import gTTS

# ================= SETTINGS =================
VIDEO_PATH = "video/day_4.mp4"
TEMP_AUDIO = "temp_audio.mp3"
TEL_AUDIO = "telugu_audio.mp3"
TEMP_MERGED = "temp_merged.mp4"
SRT_FILE = "subtitle.srt"
FINAL_VIDEO = "final_telugu_video.mp4"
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

print("🔹 Step 3: English → Telugu + subtitles...")
translator = GoogleTranslator(source="en", target="te")

def format_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

srt_lines = []
full_telugu_text = ""

for i, seg in enumerate(result["segments"], start=1):
    en_text = seg["text"].strip().replace(":", " ")
    try:
        te_text = translator.translate(en_text)
    except Exception:
        te_text = en_text
    full_telugu_text += te_text + " "
    start = format_time(seg["start"])
    end = format_time(seg["end"])
    srt_lines.append(f"{i}\n{start} --> {end}\n{te_text}\n")

with open(SRT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(srt_lines))

print("🔹 Step 4: Generating Telugu voice...")
full_telugu_text = full_telugu_text.replace(":", " ")
tts = gTTS(full_telugu_text, lang="te")
tts.save(TEL_AUDIO)

print("🔹 Step 5: Merging video + audio...")
subprocess.run([
    "ffmpeg", "-y",
    "-i", VIDEO_PATH,
    "-i", TEL_AUDIO,
    "-map", "0:v:0",
    "-map", "1:a:0",
    "-c:v", "copy",
    "-c:a", "aac",
    "-b:a", "192k",
    "-ar", "44100",
    "-ac", "2",
    "-shortest",
    TEMP_MERGED
], check=True)

print("🔹 Step 6: Burning subtitles...")

# ✅ FIX: Sirf filename use karo, absolute path nahi
# Script ke saath same folder mein subtitle.srt hona chahiye
subtitle_filter = (
    f"subtitles={SRT_FILE}:force_style="
    f"'FontName=Gautami,FontSize=18,PrimaryColour=&HFFFFFF,OutlineColour=&H000000,Outline=2,Alignment=2'"
)

subprocess.run([
    "ffmpeg", "-y",
    "-i", TEMP_MERGED,
    "-vf", subtitle_filter,
    "-c:v", "libx264",
    "-c:a", "copy",
    FINAL_VIDEO
], check=True)

print("🔹 Step 7: Cleaning up...")
os.remove(TEMP_AUDIO)
os.remove(TEL_AUDIO)
os.remove(TEMP_MERGED)
os.remove(SRT_FILE)

print("\n✅ DONE!")
print(f"   📁 Output: {FINAL_VIDEO}")
print("   ✔ Telugu audio")
print("   ✔ Telugu subtitles")
print("   ✔ Single file")