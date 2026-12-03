import whisper
from deep_translator import GoogleTranslator
from gtts import gTTS
import srt
import os
import subprocess
from datetime import timedelta

# ============================================================
#  INSTALL:
#  pip install openai-whisper deep-translator gtts srt torch
#  FFmpeg: https://ffmpeg.org/download.html
# ============================================================

# ============================================================
#  SETTINGS
# ============================================================
VIDEO_PATH    = r"C:/Users/piyush ranjan\Desktop/youtube video download/video\day_1.mp4"
SOURCE_LANG   = "en"
OUTPUT_FOLDER = r"C:/Users/piyush ranjan/Desktop/youtube video download/output_videos"
WHISPER_MODEL = "base"

FONT_SIZE = 22
FONT_COLOR = "&H00FFFFFF"
BG_COLOR   = "&H99000000"
MARGIN_V   = 25
# ============================================================

LANGUAGES = {
    "Hindi"              : "hi",
    "Bengali"            : "bn",
    "Tamil"              : "ta",
    "Telugu"             : "te",
    "Kannada"            : "kn",
    "Malayalam"          : "ml",
    "Marathi"            : "mr",
    "Gujarati"           : "gu",
    "Punjabi"            : "pa",
    "Urdu"               : "ur",
    "Nepali"             : "ne",
    "English"            : "en",
    "Spanish"            : "es",
    "French"             : "fr",
    "German"             : "de",
    "Portuguese"         : "pt",
    "Italian"            : "it",
    "Russian"            : "ru",
    "Chinese (Mandarin)" : "zh-CN",
    "Japanese"           : "ja",
    "Korean"             : "ko",
    "Arabic"             : "ar",
    "Turkish"            : "tr",
    "Dutch"              : "nl",
    "Polish"             : "pl",
    "Thai"               : "th",
    "Vietnamese"         : "vi",
    "Indonesian"         : "id",
}

GTTS_SUPPORTED = {
    "en","hi","bn","ta","te","kn","ml","mr","gu","pa","ur","ne",
    "es","fr","de","pt","it","ru","zh-CN","ja","ko","ar","tr","nl",
    "pl","th","vi","id","ms","tl","sv","no","da","fi","cs","hu","ro",
    "bg","sr","hr","sk","sl","uk","el","iw","af","ca","lv","lt","fa",
}

# ── Folders: Force create with full path ──────────────────────
def create_folders():
    folders = {
        "srt"   : os.path.join(OUTPUT_FOLDER, "subtitles"),
        "audio" : os.path.join(OUTPUT_FOLDER, "audio"),
        "video" : os.path.join(OUTPUT_FOLDER, "videos"),
    }
    for name, path in folders.items():
        try:
            os.makedirs(path, exist_ok=True)
            print(f"  ✅ Folder ready : {path}")
        except Exception as e:
            print(f"  ❌ Folder ERROR : {path}")
            print(f"     Reason: {e}")
            raise
    return folders

# ── FFmpeg check ──────────────────────────────────────────────
def ffmpeg_ok():
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return True
    except:
        return False

# ── Final Video: Subtitle BURN + Audio REPLACE ───────────────
def make_final_video(video_path, srt_path, audio_path, output_path):
    srt_safe = srt_path.replace("\\", "/").replace(":", "\\:")

    style = (
        f"FontSize={FONT_SIZE},"
        f"PrimaryColour={FONT_COLOR},"
        f"BackColour={BG_COLOR},"
        f"Bold=1,Outline=1,Shadow=0,"
        f"Alignment=2,MarginV={MARGIN_V}"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-i", audio_path,
        "-vf", f"subtitles='{srt_safe}':force_style='{style}'",
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-c:a", "aac",
        "-shortest",
        "-loglevel", "error",
        output_path
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr)

# ─────────────────────────────────────────────────────────────
print("\n" + "="*60)
print("  🎬  VIDEO TRANSLATOR — SUBTITLE + AUDIO EMBEDDED  🎬")
print("="*60)
print(f"  Video  : {VIDEO_PATH}")
print(f"  Output : {OUTPUT_FOLDER}")
print()

# ── Video file check ──────────────────────────────────────────
if not os.path.exists(VIDEO_PATH):
    print(f"  ❌ Video file nahi mila: {VIDEO_PATH}")
    print("     VIDEO_PATH sahi karo!")
    exit(1)
else:
    print(f"  ✅ Video file mili!")

print()
print("  📁 Output folders bana raha hoon...")
try:
    FOLDERS = create_folders()
except Exception:
    print("\n  ❌ Folders nahi ban sake. OUTPUT_FOLDER path check karo.")
    exit(1)

print()
if not ffmpeg_ok():
    print("  ❌ FFmpeg nahi mila! Install karo: https://ffmpeg.org/download.html")
    exit(1)
else:
    print("  ✅ FFmpeg Ready")

print("="*60)

# ── STEP 1: Whisper ───────────────────────────────────────────
print(f"\n📝 STEP 1: Whisper '{WHISPER_MODEL}' se speech → text...")
model    = whisper.load_model(WHISPER_MODEL)
result   = model.transcribe(VIDEO_PATH)
segments = result["segments"]
print(f"  ✅ {len(segments)} segments mile!")
print(f"  Preview: \"{result['text'][:100].strip()}...\"\n")

# ── STEP 2: Har language ──────────────────────────────────────
total = len(LANGUAGES)
done  = 0
fail  = 0

print("="*60)
print("  🌍 STEP 2: Translate → SRT → MP3 → Final Video...")
print("="*60 + "\n")

for idx, (lang_name, lang_code) in enumerate(LANGUAGES.items(), 1):
    print(f"[{idx:>2}/{total}] ▶  {lang_name} ({lang_code})")

    # ── A: Translate + SRT ────────────────────────────────────
    srt_entries = []
    for i, seg in enumerate(segments):
        try:
            text = GoogleTranslator(
                source=SOURCE_LANG, target=lang_code
            ).translate(seg["text"].strip()) or seg["text"].strip()
        except:
            text = seg["text"].strip()

        srt_entries.append(srt.Subtitle(
            index   = i + 1,
            start   = timedelta(seconds=seg["start"]),
            end     = timedelta(seconds=seg["end"]),
            content = text
        ))
     
    # SRT save — safe write
    srt_path = os.path.join(FOLDERS["srt"], f"{lang_name}.srt")
    try:
        os.makedirs(os.path.dirname(srt_path), exist_ok=True)
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(srt.compose(srt_entries))
        print(f"         ✅ Subtitle  → subtitles/{lang_name}.srt")
    except Exception as e:
        print(f"         ❌ SRT save fail: {e}\n")
        fail += 1
        continue

    # ── B: Audio (gTTS) ───────────────────────────────────────
    if lang_code not in GTTS_SUPPORTED:
        print(f"         ⚠️  Audio skip  → '{lang_code}' gTTS mein nahi\n")
        fail += 1
        continue

    audio_path = os.path.join(FOLDERS["audio"], f"{lang_name}.mp3")
    try:
        os.makedirs(os.path.dirname(audio_path), exist_ok=True)
        full_text = " ".join(s.content for s in srt_entries)
        gTTS(text=full_text, lang=lang_code, slow=False).save(audio_path)
        print(f"         ✅ Audio     → audio/{lang_name}.mp3")
    except Exception as e:
        print(f"         ❌ Audio fail: {e}\n")
        fail += 1
        continue

    # ── C: Final Video ────────────────────────────────────────
    out_path = os.path.join(FOLDERS["video"], f"{lang_name}.mp4")
    try:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        make_final_video(VIDEO_PATH, srt_path, audio_path, out_path)
        print(f"         ✅ VIDEO     → videos/{lang_name}.mp4")
        print(f"            📌 Subtitle: Frame ke andar BURN ✔")
        print(f"            🔊 Audio  : {lang_name} dubbed EMBEDDED ✔")
        done += 1
    except Exception as e:
        print(f"         ❌ Video fail: {e}")
        fail += 1

    print()

# ── Summary ───────────────────────────────────────────────────
print("="*60)
print("  🎉  COMPLETE!")
print("="*60)
print(f"  ✅ Videos ready : {done}")
print(f"  ❌ Failed       : {fail}")
print(f"  📁 Output       : {OUTPUT_FOLDER}")
print()
print("  Har .mp4 mein:")
print("  ✔ Subtitle — video frame ke andar PRINT")
print("  ✔ Audio    — us language mein DUBBED")
print("="*60 + "\n")



