import os
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, ForeignKey, event
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session, relationship
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

# Handle common Postgres URL prefixes
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

if not DATABASE_URL:
    DATABASE_URL = "sqlite:///app.db"

# Engine setup
engine_args = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite"):
    engine_args["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_args)
db_session = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))

Base = declarative_base()
Base.query = db_session.query_property()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    videos = relationship("VideoRecord", back_populates="user", cascade="all, delete-orphan", order_by="desc(VideoRecord.created_at)")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class VideoRecord(Base):
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=True)
    source_type = Column(String(50), default="upload") # 'upload' or 'youtube'
    source_url = Column(String(500), nullable=True)
    target_language = Column(String(100), nullable=False)
    target_language_code = Column(String(20), nullable=False)
    video_url = Column(String(1000), nullable=True) # Cloudinary URL or local route
    cloudinary_public_id = Column(String(255), nullable=True)
    status = Column(String(50), default="pending") # 'pending', 'processing', 'completed', 'failed'
    status_message = Column(String(500), default="Queued")
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="videos")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "original_filename": self.original_filename,
            "source_type": self.source_type,
            "source_url": self.source_url,
            "target_language": self.target_language,
            "target_language_code": self.target_language_code,
            "video_url": self.video_url,
            "cloudinary_public_id": self.cloudinary_public_id,
            "status": self.status,
            "status_message": self.status_message,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


def init_db():
    Base.metadata.create_all(bind=engine)
