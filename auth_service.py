import os
from datetime import datetime, timedelta
from functools import wraps
import jwt
from flask import request, jsonify, g
from dotenv import load_dotenv
from database import db_session, User

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "antigravity_video_transcoder_secret_jwt_key_2026")

def generate_token(user_id, email, username, expires_in_days=7):
    payload = {
        "user_id": user_id,
        "email": email,
        "username": username,
        "exp": datetime.utcnow() + timedelta(days=expires_in_days),
        "iat": datetime.utcnow()
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")

def decode_token(token):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.method == "OPTIONS":
            return "", 200

        token = None
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1].strip()
        elif "token" in request.args:
            token = request.args.get("token")
        
        if not token:
            return jsonify({"error": "Authentication token is missing. Please log in."}), 401
            
        payload = decode_token(token)
        if not payload:
            return jsonify({"error": "Authentication token is invalid or expired. Please log in again."}), 401
            
        user = db_session.get(User, payload["user_id"])
        if not user:
            return jsonify({"error": "User account no longer exists."}), 401
            
        g.current_user = user
        return f(*args, **kwargs)
    return decorated
