import os
import re
import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv

load_dotenv()

def is_cloudinary_configured():
    # Supports both full CLOUDINARY_URL and individual credentials
    c_url = os.getenv("CLOUDINARY_URL", "").strip()
    if c_url and c_url.startswith("cloudinary://"):
        return True

    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip().lstrip("@")
    api_key = os.getenv("CLOUDINARY_API_KEY", "").strip()
    api_secret = os.getenv("CLOUDINARY_API_SECRET", "").strip()
    return bool(cloud_name and api_key and api_secret)

def configure_cloudinary():
    if not is_cloudinary_configured():
        return False

    c_url = os.getenv("CLOUDINARY_URL", "").strip()
    if c_url and c_url.startswith("cloudinary://"):
        # Cloudinary SDK can configure directly from CLOUDINARY_URL
        cloudinary.config(cloudinary_url=c_url, secure=True)
        return True

    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME", "").strip().lstrip("@"),
        api_key=os.getenv("CLOUDINARY_API_KEY", "").strip(),
        api_secret=os.getenv("CLOUDINARY_API_SECRET", "").strip(),
        secure=True
    )
    return True

def upload_video_to_cloudinary(filepath, public_id_prefix="translated_video"):
    """
    Uploads a video to Cloudinary.
    Returns (secure_url, public_id, error_message).
    """
    if not is_cloudinary_configured():
        return None, None, "Cloudinary credentials not configured in .env"

    try:
        configure_cloudinary()
        filename = os.path.splitext(os.path.basename(filepath))[0]
        result = cloudinary.uploader.upload_large(
            filepath,
            resource_type="video",
            folder="ai_translated_videos",
            public_id=f"{public_id_prefix}_{filename}",
            chunk_size=6000000 # 6MB chunks for reliable video upload
        )
        secure_url = result.get("secure_url")
        public_id = result.get("public_id")
        return secure_url, public_id, None
    except Exception as e:
        print(f"Cloudinary upload error: {e}")
        return None, None, str(e)
