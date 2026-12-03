# LinguaVideo AI - Multi-Language Video Dubbing Studio

A professional AI video dubbing studio that allows users to upload videos, paste YouTube links, or search YouTube directly. It translates audio and subtitles into 25+ languages using Whisper AI, Google Translate, and gTTS AI voiceovers, plays converted videos directly inside the website, saves user videos into PostgreSQL, and uploads only converted videos to Cloudinary.

---

## 🌟 Key Features

1. **User Onboarding & Authentication**:
   - Secure account registration and login (email + password with hashed storage).
   - JWT-based authentication tokens.
   - User-isolated video dashboard ("My Converted Videos").

2. **3 Flexible Video Input Methods**:
   - **File Upload**: Drag and drop or upload local video files (`.mp4`, `.mkv`, `.mov`).
   - **YouTube Link**: Paste any YouTube video URL for automatic extraction.
   - **YouTube Direct Search**: Search YouTube directly within the website, browse thumbnails/titles/channels, and select videos with one click.

3. **Full AI Dubbing Pipeline**:
   - Audio extraction with FFmpeg.
   - Speech-to-text with OpenAI Whisper AI (auto-detects spoken language).
   - Multi-language translation into 25+ languages with subtitle generation (`.srt`).
   - Natural AI voiceover synthesis using gTTS.
   - Audio-video remuxing and synchronized subtitle burning.

4. **In-Website Video Player & Dashboard**:
   - Immediate in-browser HTML5 video player upon conversion completion.
   - Personal video library ("My Converted Videos") showing all your dubbed videos.
   - Direct download buttons and quick play in studio.

5. **Cloudinary & Database Storage**:
   - **PostgreSQL Database**: Stores user accounts and video metadata (with automatic local SQLite fallback for testing).
   - **Cloudinary Storage**: Converts videos locally and uploads **only the final converted videos** to Cloudinary for fast CDN delivery.

6. **Interactive AI Video Assistant (RAG Chatbot)**:
   - Floating contextual chatbot powered by Ollama (`bge-m3` embeddings + `llama3` generation).
   - Answers questions about video content based on transcript segments.

---

## ⚙️ Configuration (.env)

Create or edit your `.env` file in the project root:

```env
# Database Configuration (PostgreSQL)
# Paste your online PostgreSQL connection string (Neon, Supabase, Render, ElephantSQL, etc.)
# If left empty, it will automatically fall back to local SQLite (sqlite:///app.db)
DATABASE_URL=postgresql://user:password@host:port/dbname

# Cloudinary Configuration (Video Storage)
# From your Cloudinary Dashboard: https://cloudinary.com/console
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret

# Flask Secret Key for JWT auth tokens
SECRET_KEY=antigravity_video_transcoder_secret_jwt_key_2026
```

---

## 🚀 Running the Project

1. **Activate your Python environment**:
   ```powershell
   .venv\Scripts\activate
   ```

2. **Install dependencies** (already configured):
   ```powershell
   pip install -r requirements.txt
   ```

3. **Start the application**:
   ```powershell
   python app.py
   ```

4. **Open in your browser**:
   Navigate to [http://127.0.0.1:5000](http://127.0.0.1:5000).

---

## 🤖 Optional: Ollama Setup (For Video AI Chatbot)

To chat with your videos via the built-in AI assistant:
1. Install [Ollama](https://ollama.com/)
2. Pull required models:
   ```bash
   ollama pull bge-m3
   ollama pull llama3
   ```
3. Keep Ollama running on `http://localhost:11434`.
