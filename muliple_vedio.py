import whisper
import os
import subprocess
from deep_translator import GoogleTranslator
from gtts import gTTS

# ================= SETTINGS =================
VIDEO_FOLDER = "video"           # folder jisme saari videos hain
OUTPUT_FOLDER = "output"         # folder jisme output videos jayengi
LANGUAGE = "te"                  # "te"=Telugu, "ja"=Japanese, "ko"=Korean
FONT_NAME = "Gautami"            # Telugu=Gautami, Japanese=MS Gothic
# ============================================

# Output folder create karo agar nahi hai
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Saari MP4 files dhundho video folder mein
video_files = [f for f in os.listdir(VIDEO_FOLDER) if f.endswith(".mp4")]

if not video_files:
    print("❌ Koi MP4 file nahi mili video folder mein!")
    exit()

print(f"✅ {len(video_files)} videos mili: {video_files}\n")

# Whisper model ek baar load karo
print("🔹 Whisper model load ho raha hai...")
model = whisper.load_model("base")
translator = GoogleTranslator(source="en", target=LANGUAGE)

def format_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

# ========== HAR VIDEO KE LIYE LOOP ==========
for idx, video_file in enumerate(video_files, start=1):
    VIDEO_PATH   = os.path.join(VIDEO_FOLDER, video_file)
    video_name   = os.path.splitext(video_file)[0]
    TEMP_AUDIO   = f"temp_audio_{video_name}.mp3"
    LANG_AUDIO   = f"lang_audio_{video_name}.mp3"
    TEMP_MERGED  = f"temp_merged_{video_name}.mp4"
    SRT_FILE     = f"subtitle_{video_name}.srt"
    FINAL_VIDEO  = os.path.join(OUTPUT_FOLDER, f"{video_name}_{LANGUAGE}.mp4")

    print(f"\n{'='*50}")
    print(f"🎬 Video {idx}/{len(video_files)}: {video_file}")
    print(f"{'='*50}")

    try:
        # STEP 1: Audio extract
        print("  🔹 Step 1: Extracting audio...")
        subprocess.run([
            "ffmpeg", "-y", "-i", VIDEO_PATH,
            "-vn", "-acodec", "mp3", TEMP_AUDIO
        ], check=True, capture_output=True)

        # STEP 2: Transcribe
        print("  🔹 Step 2: Hindi → English (Whisper)...")
        result = model.transcribe(TEMP_AUDIO, language="hi", task="translate")

        # STEP 3: Translate + SRT
        print(f"  🔹 Step 3: English → {LANGUAGE} + subtitles...")
        srt_lines = []
        full_text = ""

        for i, seg in enumerate(result["segments"], start=1):
            en_text = seg["text"].strip().replace(":", " ")
            try:
                translated = translator.translate(en_text)
            except Exception:
                translated = en_text
            full_text += translated + " "
            start = format_time(seg["start"])
            end = format_time(seg["end"])
            srt_lines.append(f"{i}\n{start} --> {end}\n{translated}\n")

        with open(SRT_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(srt_lines))

        # STEP 4: TTS Audio
        print("  🔹 Step 4: Generating voice...")
        full_text = full_text.replace(":", " ")
        tts = gTTS(full_text, lang=LANGUAGE)
        tts.save(LANG_AUDIO)

        # STEP 5: Video + Audio merge
        print("  🔹 Step 5: Merging video + audio...")
        subprocess.run([
            "ffmpeg", "-y",
            "-i", VIDEO_PATH,
            "-i", LANG_AUDIO,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
            "-ac", "2",
            "-shortest",
            TEMP_MERGED
        ], check=True, capture_output=True)

        # STEP 6: Subtitles burn
        print("  🔹 Step 6: Burning subtitles...")
        subtitle_filter = (
            f"subtitles={SRT_FILE}:force_style="
            f"'FontName={FONT_NAME},FontSize=18,"
            f"PrimaryColour=&HFFFFFF,OutlineColour=&H000000,Outline=2,Alignment=2'"
        )
        subprocess.run([
            "ffmpeg", "-y",
            "-i", TEMP_MERGED,
            "-vf", subtitle_filter,
            "-c:v", "libx264",
            "-c:a", "copy",
            FINAL_VIDEO
        ], check=True, capture_output=True)

        print(f"  ✅ Done! → {FINAL_VIDEO}")

    except Exception as e:
        print(f"  ❌ Error: {video_file} → {e}")

    finally:
        # Cleanup temp files
        for f in [TEMP_AUDIO, LANG_AUDIO, TEMP_MERGED, SRT_FILE]:
            if os.path.exists(f):
                os.remove(f)

print(f"\n{'='*50}")
print(f"🎉 SARE VIDEOS COMPLETE!")
print(f"📁 Output folder: {OUTPUT_FOLDER}/")
print(f"{'='*50}")
