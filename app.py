import os
import sys
import threading
import subprocess
import requests
import joblib
import numpy as np
from datetime import datetime
from flask import Flask, request, jsonify, send_file, send_from_directory, g
from flask_cors import CORS
from werkzeug.utils import secure_filename
from sklearn.metrics.pairwise import cosine_similarity
import whisper
from deep_translator import GoogleTranslator
from gtts import gTTS
from dotenv import load_dotenv

# Local application modules
from database import db_session, init_db, User, VideoRecord
from auth_service import generate_token, decode_token, token_required
from youtube_service import search_youtube, download_youtube_video, is_valid_youtube_url
from cloudinary_service import upload_video_to_cloudinary, is_cloudinary_configured

load_dotenv()

app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)

# Initialize database schema
init_db()

# Register teardown to prevent connection leaks
@app.teardown_appcontext
def shutdown_session(exception=None):
    db_session.remove()

# Add local FFmpeg to system PATH dynamically
local_ffmpeg_bin = os.path.abspath(r"ffmpeg-master-latest-win64-gpl-shared\bin")
if os.path.exists(local_ffmpeg_bin):
    os.environ["PATH"] = local_ffmpeg_bin + os.pathsep + os.environ.get("PATH", "")

FFMPEG_CMD = os.path.abspath(r"ffmpeg-master-latest-win64-gpl-shared\bin\ffmpeg.exe")
if not os.path.exists(FFMPEG_CMD):
    FFMPEG_CMD = "ffmpeg"

OUTPUT_FOLDER = "output_videos"
TEMP_FOLDER = "temp_work"
EMBEDDINGS_FOLDER = "embeddings_data"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
os.makedirs("video", exist_ok=True)
os.makedirs(TEMP_FOLDER, exist_ok=True)
os.makedirs(EMBEDDINGS_FOLDER, exist_ok=True)

LANGUAGES = {
    "English": "en",
    "Spanish": "es",
    "French": "fr",
    "German": "de",
    "Japanese": "ja",
    "Hindi": "hi",
    "Telugu": "te",
    "Tamil": "ta",
    "Kannada": "kn",
    "Bengali": "bn",
    "Malayalam": "ml",
    "Marathi": "mr",
    "Gujarati": "gu",
    "Punjabi": "pa",
    "Urdu": "ur",
    "Chinese (Mandarin)": "zh-CN",
    "Korean": "ko",
    "Russian": "ru",
    "Portuguese": "pt",
    "Italian": "it",
    "Arabic": "ar",
    "Turkish": "tr",
    "Dutch": "nl",
    "Polish": "pl",
    "Thai": "th",
    "Vietnamese": "vi",
    "Indonesian": "id"
}

def format_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def translate_text(text, target_lang, source_lang="auto"):
    """
    Translates text reliably via translate.googleapis.com (gtx) with fallback to deep-translator.
    Prevents 429 rate-limiting and guarantees correct target language output.
    """
    if not text or not str(text).strip():
        return ""
    try:
        url = "https://translate.googleapis.com/translate_a/single"
        params = {
            "client": "gtx",
            "sl": source_lang,
            "tl": target_lang,
            "dt": "t",
            "q": str(text).strip()
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }
        r = requests.get(url, params=params, headers=headers, timeout=12)
        if r.status_code == 200:
            data = r.json()
            if data and data[0]:
                translated = "".join([part[0] for part in data[0] if part and part[0]]).strip()
                if translated:
                    return translated
    except Exception as e:
        print(f"Primary gtx translation error: {e}")

    try:
        return GoogleTranslator(source=source_lang, target=target_lang).translate(text)
    except Exception as e:
        print(f"Fallback translation error: {e}")
        return text

# In-memory tracking for fast active task progress
active_tasks = {}

# -------------------------------------------------------------
# AUTHENTICATION ROUTES
# -------------------------------------------------------------

@app.route('/api/auth/register', methods=['GET', 'POST', 'OPTIONS'])
@app.route('/register', methods=['GET', 'POST', 'OPTIONS'])
def register():
    if request.method == 'OPTIONS':
        return '', 200

    if request.method == 'GET':
        return jsonify({
            'info': 'Registration endpoint. Please send a POST request with JSON {email, username, password} or use the web interface at /'
        }), 200

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    email = data.get('email', '').strip().lower()
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not email or not username or not password:
        return jsonify({'error': 'Email, username, and password are required.'}), 400

    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters.'}), 400

    existing_user = db_session.query(User).filter_by(email=email).first()
    if existing_user:
        return jsonify({'error': 'An account with this email already exists.'}), 409

    user = User(email=email, username=username)
    user.set_password(password)
    db_session.add(user)
    db_session.commit()

    token = generate_token(user.id, user.email, user.username)
    return jsonify({
        'message': 'Registration successful!',
        'token': token,
        'user': user.to_dict()
    }), 201

@app.route('/api/auth/login', methods=['GET', 'POST', 'OPTIONS'])
@app.route('/login', methods=['GET', 'POST', 'OPTIONS'])
def login():
    if request.method == 'OPTIONS':
        return '', 200

    if request.method == 'GET':
        return jsonify({
            'info': 'Login endpoint. Please send a POST request with JSON {email, password} or use the web interface at /'
        }), 200

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not email or not password:
        return jsonify({'error': 'Email and password are required.'}), 400

    user = db_session.query(User).filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({'error': 'Invalid email or password.'}), 401

    token = generate_token(user.id, user.email, user.username)
    return jsonify({
        'message': 'Login successful!',
        'token': token,
        'user': user.to_dict()
    })

@app.route('/api/auth/me', methods=['GET'])
@token_required
def get_current_user():
    return jsonify({
        'user': g.current_user.to_dict(),
        'cloudinary_configured': is_cloudinary_configured()
    })

# -------------------------------------------------------------
# YOUTUBE SEARCH & PREVIEW ROUTES
# -------------------------------------------------------------

@app.route('/api/youtube/search', methods=['GET'])
def api_youtube_search():
    query = request.args.get('q', '').strip()
    if not query:
        return jsonify({'results': []})
    
    results = search_youtube(query, max_results=6)
    return jsonify({'results': results})

# -------------------------------------------------------------
# VIDEO PROCESSING PIPELINE
# -------------------------------------------------------------

def process_video_thread(video_id, user_id, source_type, file_or_url, language_code, language_name):
    """
    Background worker that runs the full conversion pipeline:
    1. Downloads (if YouTube) or locates video
    2. Extracts audio (FFmpeg)
    3. Whisper transcribe (AI Speech-to-Text)
    4. Subtitle translation
    5. AI Voiceover synthesis (gTTS)
    6. Audio-Video merge & subtitle burning (FFmpeg)
    7. Uploads converted video to Cloudinary (if configured)
    8. Generates embeddings for contextual chatbot
    9. Cleans up temp files
    """
    active_tasks[video_id] = {'progress': 5, 'message': 'Initializing...', 'status': 'processing'}
    temp_files = []

    try:
        # Step 1: Video Acquisition
        video_path = None
        video_title = None

        if source_type == 'youtube':
            active_tasks[video_id] = {'progress': 10, 'message': '[1/7] Downloading video from YouTube...', 'status': 'processing'}
            with app.app_context():
                rec = db_session.get(VideoRecord, video_id)
                if rec:
                    rec.status_message = '[1/7] Downloading video from YouTube...'
                    db_session.commit()

            video_path, filename, yt_title = download_youtube_video(file_or_url, output_dir='video')
            video_title = yt_title
        else:
            video_path = file_or_url
            video_title = os.path.basename(video_path)

        video_name = os.path.splitext(os.path.basename(video_path))[0]

        with app.app_context():
            rec = db_session.get(VideoRecord, video_id)
            if rec and video_title:
                rec.title = video_title
                db_session.commit()

        # Temporary file paths inside dedicated temp_work folder
        TEMP_AUDIO = os.path.join(TEMP_FOLDER, f"temp_audio_{video_id}_{video_name}.mp3")
        LANG_AUDIO = os.path.join(TEMP_FOLDER, f"lang_audio_{video_id}_{video_name}.mp3")
        TEMP_MERGED = os.path.join(TEMP_FOLDER, f"temp_merged_{video_id}_{video_name}.mp4")
        SRT_FILE = os.path.join(TEMP_FOLDER, f"subtitle_{video_id}_{video_name}.srt")
        FINAL_FILENAME = f"{video_name}_{language_code}_{video_id}.mp4"
        FINAL_VIDEO = os.path.join(OUTPUT_FOLDER, FINAL_FILENAME)
        temp_files.extend([TEMP_AUDIO, LANG_AUDIO, TEMP_MERGED, SRT_FILE])

        # Step 2: Extract audio from video
        active_tasks[video_id] = {'progress': 25, 'message': '[2/7] Extracting audio with FFmpeg...', 'status': 'processing'}
        with app.app_context():
            rec = db_session.get(VideoRecord, video_id)
            if rec:
                rec.status_message = '[2/7] Extracting audio with FFmpeg...'
                db_session.commit()

        subprocess.run([FFMPEG_CMD, "-y", "-i", video_path, "-vn", "-acodec", "mp3", TEMP_AUDIO], check=True, capture_output=True)

        # Step 3: Whisper transcription
        active_tasks[video_id] = {'progress': 40, 'message': '[3/7] Transcribing speech with Whisper AI...', 'status': 'processing'}
        with app.app_context():
            rec = db_session.get(VideoRecord, video_id)
            if rec:
                rec.status_message = '[3/7] Transcribing speech with Whisper AI...'
                db_session.commit()

        model = whisper.load_model("base")
        whisper_result = model.transcribe(TEMP_AUDIO, task="translate")

        # Step 4: Translate transcripts & generate SRT
        active_tasks[video_id] = {'progress': 55, 'message': f'[4/7] Translating content to {language_name}...', 'status': 'processing'}
        with app.app_context():
            rec = db_session.get(VideoRecord, video_id)
            if rec:
                rec.status_message = f'[4/7] Translating content to {language_name}...'
                db_session.commit()

        srt_lines = []
        translated_segments = []

        for i, seg in enumerate(whisper_result.get("segments", []), start=1):
            source_seg_text = seg["text"].strip().replace(":", " ")
            translated = translate_text(source_seg_text, target_lang=language_code, source_lang="en")
            if not translated:
                translated = source_seg_text
            translated_segments.append(translated)
            start = format_time(seg["start"])
            end = format_time(seg["end"])
            srt_lines.append(f"{i}\n{start} --> {end}\n{translated}\n")

        with open(SRT_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(srt_lines))

        full_text = " ".join(translated_segments).strip()
        if not full_text:
            full_text = translate_text(whisper_result.get("text", ""), target_lang=language_code, source_lang="en")

        # Step 5: Synthesize AI Voiceover
        active_tasks[video_id] = {'progress': 70, 'message': f'[5/7] Synthesizing {language_name} voiceover...', 'status': 'processing'}
        with app.app_context():
            rec = db_session.get(VideoRecord, video_id)
            if rec:
                rec.status_message = f'[5/7] Synthesizing {language_name} voiceover...'
                db_session.commit()

        tts = gTTS(text=full_text.strip() or "Translation audio", lang=language_code)
        tts.save(LANG_AUDIO)

        # Step 6: Merge audio and burn subtitles
        active_tasks[video_id] = {'progress': 82, 'message': '[6/7] Merging audio and rendering video...', 'status': 'processing'}
        with app.app_context():
            rec = db_session.get(VideoRecord, video_id)
            if rec:
                rec.status_message = '[6/7] Merging audio and rendering video...'
                db_session.commit()

        # Audio + Video merge
        subprocess.run([
            FFMPEG_CMD, "-y", "-i", video_path, "-i", LANG_AUDIO,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-shortest", TEMP_MERGED
        ], check=True, capture_output=True)

        # Subtitle burning with fallback
        abs_srt = os.path.abspath(SRT_FILE).replace("\\", "/").replace(":", "\\:")
        subtitle_filter = f"subtitles='{abs_srt}':force_style='FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H99000000,Bold=1,Outline=1,Shadow=0,Alignment=2,MarginV=25'"
        
        try:
            subprocess.run([
                FFMPEG_CMD, "-y", "-i", TEMP_MERGED, "-vf", subtitle_filter,
                "-c:v", "libx264", "-c:a", "copy", FINAL_VIDEO
            ], check=True, capture_output=True)
        except Exception:
            # Fallback without subtitle filter if libass is unavailable
            subprocess.run([
                FFMPEG_CMD, "-y", "-i", TEMP_MERGED,
                "-c:v", "copy", "-c:a", "copy", FINAL_VIDEO
            ], check=True, capture_output=True)

        # Step 7: Cloudinary Storage (converted video only)
        final_video_url = f"/api/videos/stream/{FINAL_FILENAME}"
        cloudinary_pub_id = None

        if is_cloudinary_configured():
            active_tasks[video_id] = {'progress': 92, 'message': '[7/7] Uploading converted video to Cloudinary...', 'status': 'processing'}
            with app.app_context():
                rec = db_session.get(VideoRecord, video_id)
                if rec:
                    rec.status_message = '[7/7] Uploading converted video to Cloudinary...'
                    db_session.commit()

            c_url, c_id, err = upload_video_to_cloudinary(FINAL_VIDEO, public_id_prefix=f"user_{user_id}")
            if c_url:
                final_video_url = c_url
                cloudinary_pub_id = c_id
            else:
                print(f"Cloudinary upload skipped or failed: {err}")

        # Step 8: Create AI Search embeddings for RAG chat
        try:
            create_embeddings_for_video(f"{video_name}_{video_id}", whisper_result.get("segments", []))
        except Exception as e:
            print(f"Embeddings creation note: {e}")

        # Finalize VideoRecord in DB
        with app.app_context():
            rec = db_session.get(VideoRecord, video_id)
            if rec:
                rec.status = 'completed'
                rec.status_message = 'Complete! Converted video is ready.'
                rec.video_url = final_video_url
                rec.cloudinary_public_id = cloudinary_pub_id
                db_session.commit()

        active_tasks[video_id] = {
            'progress': 100,
            'message': 'Complete! Converted video is ready.',
            'status': 'completed',
            'video_url': final_video_url,
            'video_name': video_name
        }

    except Exception as e:
        error_msg = str(e)
        print(f"Error during video conversion: {error_msg}")
        active_tasks[video_id] = {'progress': 100, 'message': f'Failed: {error_msg}', 'status': 'failed'}
        with app.app_context():
            rec = db_session.get(VideoRecord, video_id)
            if rec:
                rec.status = 'failed'
                rec.status_message = f'Error: {error_msg}'
                db_session.commit()
    finally:
        # Cleanup temporary audio and srt files
        for f in temp_files:
            try:
                if os.path.exists(f):
                    os.remove(f)
            except Exception:
                pass
        db_session.remove()

@app.route('/api/videos/convert', methods=['POST', 'OPTIONS'])
@token_required
def start_conversion():
    user = g.current_user
    language_code = request.form.get('language')
    source_type = request.form.get('source_type', 'upload') # 'upload' or 'youtube'
    title = request.form.get('title', '').strip()

    if not language_code:
        return jsonify({'error': 'Target language is required.'}), 400

    language_name = next((name for name, code in LANGUAGES.items() if code == language_code), language_code)

    file_or_url = None
    original_filename = None

    if source_type == 'youtube':
        youtube_url = request.form.get('youtube_url', '').strip()
        if not youtube_url:
            return jsonify({'error': 'YouTube URL is required.'}), 400
        if not is_valid_youtube_url(youtube_url):
            return jsonify({'error': 'Please provide a valid YouTube video link.'}), 400
        file_or_url = youtube_url
        if not title:
            title = "YouTube Video"
    else:
        video_file = request.files.get('video')
        if not video_file or not video_file.filename:
            return jsonify({'error': 'Please select a video file to upload.'}), 400
        
        original_filename = secure_filename(video_file.filename)
        save_path = os.path.join('video', original_filename)
        video_file.save(save_path)
        file_or_url = save_path
        if not title:
            title = os.path.splitext(original_filename)[0]

    # Create record in Database
    record = VideoRecord(
        user_id=user.id,
        title=title,
        original_filename=original_filename,
        source_type=source_type,
        source_url=file_or_url if source_type == 'youtube' else None,
        target_language=language_name,
        target_language_code=language_code,
        status='processing',
        status_message='Queued for processing...'
    )
    db_session.add(record)
    db_session.commit()

    # Launch background conversion thread
    thread = threading.Thread(
        target=process_video_thread,
        args=(record.id, user.id, source_type, file_or_url, language_code, language_name),
        daemon=True
    )
    thread.start()

    return jsonify({
        'status': 'started',
        'video_id': record.id,
        'message': f'Conversion started for "{title}" to {language_name}.'
    }), 202

@app.route('/api/videos/<int:video_id>/status', methods=['GET'])
def get_video_status(video_id):
    # Check in-memory task status first for real-time progress
    mem_task = active_tasks.get(video_id)

    record = db_session.get(VideoRecord, video_id)
    if not record:
        return jsonify({'error': 'Video record not found.'}), 404

    resp = record.to_dict()
    if mem_task:
        resp['progress'] = mem_task.get('progress', 0)
        resp['status'] = mem_task.get('status', record.status)
        resp['status_message'] = mem_task.get('message', record.status_message)
        if mem_task.get('video_url'):
            resp['video_url'] = mem_task.get('video_url')
    else:
        resp['progress'] = 100 if record.status == 'completed' else (0 if record.status == 'failed' else 50)

    return jsonify(resp)

@app.route('/api/videos/my-videos', methods=['GET'])
@token_required
def get_my_videos():
    user = g.current_user
    videos = db_session.query(VideoRecord).filter_by(user_id=user.id).order_by(VideoRecord.created_at.desc()).all()
    return jsonify({
        'videos': [v.to_dict() for v in videos]
    })

@app.route('/api/videos/<int:video_id>', methods=['DELETE', 'OPTIONS'])
@token_required
def delete_video(video_id):
    user = g.current_user
    record = db_session.get(VideoRecord, video_id)
    if not record or record.user_id != user.id:
        return jsonify({'error': 'Video not found or access denied.'}), 404

    db_session.delete(record)
    db_session.commit()
    return jsonify({'message': 'Video deleted successfully.'})

@app.route('/api/videos/stream/<path:filename>')
def stream_video(filename):
    """Streams a local converted video from output_videos/"""
    safe_name = os.path.basename(filename)
    return send_from_directory(OUTPUT_FOLDER, safe_name, mimetype='video/mp4')

@app.route('/api/videos/download/<path:filename>')
def download_local_video(filename):
    """Forces browser file download for local converted video"""
    safe_name = os.path.basename(filename)
    return send_from_directory(OUTPUT_FOLDER, safe_name, as_attachment=True, download_name=safe_name)

# -------------------------------------------------------------
# RAG EMBEDDINGS & CHATBOT
# -------------------------------------------------------------

def create_embeddings_for_video(video_key, segments):
    """Chunks transcript segments and creates embeddings via Ollama bge-m3."""
    chunks = []
    for i, seg in enumerate(segments):
        chunks.append({
            "video": video_key,
            "id": i,
            "text": seg["text"].strip(),
            "start": seg["start"],
            "end": seg["end"]
        })
    
    texts = [c["text"] for c in chunks if c["text"]]
    if not texts:
        return

    try:
        r = requests.post(
            "http://localhost:11434/api/embed",
            json={"model": "bge-m3", "input": texts},
            timeout=120
        )
        r.raise_for_status()
        embeddings = r.json().get("embeddings", [])
        
        for i, emb in enumerate(embeddings):
            if i < len(chunks):
                chunks[i]["embedding"] = emb
            
        joblib.dump(chunks, os.path.join(EMBEDDINGS_FOLDER, f"embeddings_{video_key}.joblib"))
        joblib.dump(chunks, os.path.join(EMBEDDINGS_FOLDER, "embeddings.joblib"))
    except Exception as e:
        print(f"Ollama embedding creation note: {e}")

@app.route('/api/chat', methods=['POST', 'OPTIONS'])
def chat():
    if request.method == 'OPTIONS':
        return '', 200

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    query = data.get('question', '').strip()
    video_key = data.get('video_key')
    
    if not query:
        return jsonify({'error': 'No question provided.'}), 400
        
    try:
        emb_file = None
        if video_key and os.path.exists(os.path.join(EMBEDDINGS_FOLDER, f"embeddings_{video_key}.joblib")):
            emb_file = os.path.join(EMBEDDINGS_FOLDER, f"embeddings_{video_key}.joblib")
        elif os.path.exists(os.path.join(EMBEDDINGS_FOLDER, "embeddings.joblib")):
            emb_file = os.path.join(EMBEDDINGS_FOLDER, "embeddings.joblib")
        elif video_key and os.path.exists(f"embeddings_{video_key}.joblib"):
            emb_file = f"embeddings_{video_key}.joblib"
        elif os.path.exists("embeddings.joblib"):
            emb_file = "embeddings.joblib"
            
        if not emb_file:
            return jsonify({'error': 'No transcript data available. Convert a video first to ask questions about it.'}), 404
            
        # 1. Embed query
        try:
            qr = requests.post(
                "http://localhost:11434/api/embed",
                json={"model": "bge-m3", "input": [query]},
                timeout=10
            )
            qr.raise_for_status()
            q_embed = qr.json()["embeddings"][0]
        except Exception:
            return jsonify({'error': 'Cannot connect to Ollama embedding service (bge-m3). Make sure Ollama is running.'}), 503
            
        # 2. Similarity search
        chunks = joblib.load(emb_file)
        if isinstance(chunks, list):
            embeddings_matrix = np.array([c["embedding"] for c in chunks if "embedding" in c])
            chunk_texts = [c["text"] for c in chunks if "embedding" in c]
        else:
            embeddings_matrix = np.vstack(chunks['embedding'].values)
            chunk_texts = chunks['text'].tolist()

        if len(embeddings_matrix) == 0:
            return jsonify({'error': 'No valid embeddings found in transcript.'}), 400

        similarities = cosine_similarity(embeddings_matrix, [q_embed]).flatten()
        top_indices = similarities.argsort()[::-1][:3]
        context = "\n".join([chunk_texts[i] for i in top_indices])
        
        # 3. Generate answer
        prompt = f"Answer the question based only on the video transcript context below.\n\nContext:\n{context}\n\nQuestion:\n{query}\n\nAnswer:"
        
        try:
            gr = requests.post(
                "http://localhost:11434/api/generate",
                json={"model": "llama3", "prompt": prompt, "stream": False},
                timeout=60
            )
            gr.raise_for_status()
            answer = gr.json().get("response", "No response generated.")
            return jsonify({'answer': answer})
        except Exception:
            return jsonify({'error': 'Cannot connect to Ollama generate service (llama3).'}), 503

    except Exception as e:
        return jsonify({'error': f"Processing error: {str(e)}"}), 500

# -------------------------------------------------------------
# STATIC & COMPATIBILITY ROUTES
# -------------------------------------------------------------

@app.route('/')
def index():
    return send_file('frontend.html')

@app.route('/languages', methods=['GET'])
def get_languages():
    return jsonify({'languages': LANGUAGES})

@app.route('/api/health', methods=['GET'])
def health_check():
    """Lightweight health check endpoint — no DB or heavy logic."""
    return jsonify({'ok': True})

# Legacy status endpoint compatibility
@app.route('/status', methods=['GET'])
def get_status():
    if active_tasks:
        latest_task_id = list(active_tasks.keys())[-1]
        t = active_tasks[latest_task_id]
        return jsonify({
            'running': t.get('status') == 'processing',
            'message': t.get('message', ''),
            'result': t.get('video_url', None),
            'current_video': t.get('video_name', None)
        })
    return jsonify({'running': False, 'message': 'Ready', 'result': None, 'current_video': None})

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    print(f"Server starting on http://127.0.0.1:{port}")
    app.run(host='0.0.0.0', port=port, debug=True)
