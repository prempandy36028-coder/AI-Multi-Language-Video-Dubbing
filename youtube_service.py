import os
import re
import yt_dlp

def is_valid_youtube_url(url):
    if not url or not isinstance(url, str):
        return False
    youtube_regex = (
        r'(https?://)?(www\.)?'
        r'(youtube|youtu|youtube-nocookie)\.(com|be)/'
        r'(watch\?v=|embed/|v/|.+\?v=)?([^&=%\?]{11})'
    )
    return bool(re.match(youtube_regex, url.strip()))

def search_youtube(query, max_results=6):
    """Searches YouTube for videos matching query."""
    if not query or not query.strip():
        return []

    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'skip_download': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            search_query = f"ytsearch{max_results}:{query.strip()}"
            info = ydl.extract_info(search_query, download=False)
            
            results = []
            for entry in info.get('entries', []):
                if not entry:
                    continue
                video_id = entry.get('id')
                # Determine best thumbnail
                thumbnails = entry.get('thumbnails', [])
                thumb_url = None
                if thumbnails:
                    thumb_url = thumbnails[-1].get('url') # Highest resolution usually at end
                if not thumb_url and video_id:
                    thumb_url = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"

                results.append({
                    'id': video_id,
                    'title': entry.get('title') or 'Untitled',
                    'url': entry.get('url') or f"https://www.youtube.com/watch?v={video_id}",
                    'duration': entry.get('duration'),
                    'duration_string': entry.get('duration_string') or (
                        f"{int(entry['duration']//60)}:{int(entry['duration']%60):02d}" if entry.get('duration') else "Unknown"
                    ),
                    'thumbnail': thumb_url,
                    'channel': entry.get('channel') or entry.get('uploader') or 'Unknown Channel'
                })
            return results
    except Exception as e:
        print(f"Error searching YouTube: {e}")
        return []

def download_youtube_video(url, output_dir="video"):
    """Downloads a YouTube video to the output directory and returns (filepath, filename, title)."""
    os.makedirs(output_dir, exist_ok=True)
    
    # We download video+audio in mp4 format
    ydl_opts = {
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'outtmpl': os.path.join(output_dir, '%(id)s.%(ext)s'),
        'merge_output_format': 'mp4',
        'quiet': True,
        'no_warnings': True,
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        video_id = info.get('id', 'video')
        title = info.get('title', video_id)
        
        # Check actual written filename
        filename = f"{video_id}.mp4"
        filepath = os.path.join(output_dir, filename)
        
        # In case yt-dlp named it slightly differently or with extension
        if not os.path.exists(filepath):
            for candidate in os.listdir(output_dir):
                if candidate.startswith(video_id):
                    filepath = os.path.join(output_dir, candidate)
                    filename = candidate
                    break

        return filepath, filename, title
