import os
import subprocess
import whisper
from deep_translator import GoogleTranslator
from gtts import gTTS
import srt
import datetime
import json
import tempfile
import time
import re

VIDEO_PATH = r"C:/Users/piyush ranjan/Desktop/youtube video download/video/day_1.mp4"
OUTPUT_FOLDER = r"C:/Users/piyush ranjan/Desktop/youtube video download/output_videos"
WHISPER_MODEL = "base"

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# ============================================================
# INDIAN LANGUAGES
# ============================================================

INDIAN_LANGUAGES = {
    "Hindi":"hi","Tamil":"ta","Telugu":"te","Bengali":"bn","Marathi":"mr",
    "Gujarati":"gu","Kannada":"kn","Malayalam":"ml","Punjabi":"pa","Urdu":"ur",
    "Odia":"or","Assamese":"as","Nepali":"ne","Sindhi":"sd","Sanskrit":"sa",
    "Kashmiri":"ks","Konkani":"gom","Dogri":"doi","Maithili":"mai",
    "Bodo":"brx","Santali":"sat","Manipuri":"mni"
}

GTTS_VOICE_MAP = {
    "as":"hi","bn":"bn","brx":"hi","doi":"hi","gu":"gu","hi":"hi","kn":"kn",
    "ks":"hi","gom":"hi","mai":"hi","ml":"ml","mni":"hi","mr":"mr","ne":"ne",
    "or":"or","pa":"pa","sa":"hi","sat":"hi","sd":"hi","ta":"ta","te":"te","ur":"ur"
}

TRANSLATE_FALLBACK = {"brx","doi","gom","mai","mni","sat","ks","sd"}

# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_video_duration(path):
    cmd=["ffprobe","-v","quiet","-print_format","json","-show_format",path]
    out=subprocess.check_output(cmd).decode()
    return float(json.loads(out)["format"]["duration"])


def force_translate(text,source_lang,target_code):

    actual_code="hi" if target_code in TRANSLATE_FALLBACK else target_code

    try:
        translated = GoogleTranslator(source=source_lang, target=actual_code).translate(text)
        return translated if translated else text
    except:
        return text


def tts_generate(text,lang_code,output_path):

    gtts_code=GTTS_VOICE_MAP.get(lang_code,"hi")

    text=re.sub(r'\s+',' ',text).strip()

    try:
        tts=gTTS(text=text,lang=gtts_code,slow=False)
        tts.save(output_path)
        return True
    except:
        return False


# ============================================================
# FIXED AUDIO BUILDER (TIMESTAMP SAFE)
# ============================================================

def build_audio_track(segments_audio, video_duration, output_path, tmp_dir):

    clips=[]
    prev_end=0

    for idx,(start_time,audio_file) in enumerate(segments_audio):

        probe=subprocess.run([
            "ffprobe","-v","quiet",
            "-print_format","json",
            "-show_format",
            audio_file
        ],capture_output=True,text=True)

        duration=float(json.loads(probe.stdout)["format"]["duration"])

        gap=max(0,start_time-prev_end)

        if gap>0.1:

            silence=os.path.join(tmp_dir,f"silence_{idx}.mp3")

            subprocess.run([
                "ffmpeg","-y",
                "-f","lavfi",
                "-i","anullsrc=r=24000:cl=mono",
                "-t",str(gap),
                "-c:a","libmp3lame",
                silence
            ])

            clips.append(silence)

        clips.append(audio_file)

        prev_end=start_time+duration

    concat_file=os.path.join(tmp_dir,"list.txt")

    with open(concat_file,"w") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    subprocess.run([
        "ffmpeg","-y",
        "-f","concat",
        "-safe","0",
        "-i",concat_file,
        "-c","copy",
        output_path
    ])


def merge_video_audio(video,audio,output):

    subprocess.run([
        "ffmpeg","-y",
        "-i",video,
        "-i",audio,
        "-map","0:v",
        "-map","1:a",
        "-c:v","copy",
        "-shortest",
        output
    ])


# ============================================================
# MAIN
# ============================================================

print("\n==============================")
print("INDIAN VIDEO TRANSLATOR")
print("==============================")

print("Loading Whisper model...")

model=whisper.load_model(WHISPER_MODEL)

print("Transcribing video...")

result=model.transcribe(VIDEO_PATH, fp16=False)

segments=result["segments"]

detected_language=result["language"]

print("Detected language:",detected_language)

video_duration=get_video_duration(VIDEO_PATH)

for idx,(lang,code) in enumerate(INDIAN_LANGUAGES.items(),1):

    print(f"\n[{idx}/{len(INDIAN_LANGUAGES)}] Translating → {lang}")

    tmp_dir=tempfile.mkdtemp()

    subtitles=[]
    segments_audio=[]

    for i,seg in enumerate(segments):

        text=seg["text"].strip()

        if not text:
            continue

        translated=force_translate(text,detected_language,code)

        subtitles.append(
            srt.Subtitle(
                index=i+1,
                start=datetime.timedelta(seconds=seg["start"]),
                end=datetime.timedelta(seconds=seg["end"]),
                content=translated
            )
        )

        audio_path=os.path.join(tmp_dir,f"{i}.mp3")

        ok=tts_generate(translated,code,audio_path)

        if ok:
            segments_audio.append((seg["start"],audio_path))

    final_audio=os.path.join(tmp_dir,"final_audio.mp3")

    build_audio_track(segments_audio,video_duration,final_audio,tmp_dir)

    srt_path=os.path.join(OUTPUT_FOLDER,f"{lang}.srt")

    with open(srt_path,"w",encoding="utf-8") as f:
        f.write(srt.compose(subtitles))

    output_video=os.path.join(OUTPUT_FOLDER,f"video_{lang}.mp4")

    merge_video_audio(VIDEO_PATH,final_audio,output_video)

    print("Finished:",lang)

print("\nAll translations finished.")
print("Output folder:",OUTPUT_FOLDER)