from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base
import enum


class UserRole(enum.Enum):
    ADMIN = "admin"
    USER = "user"


class VoteType(enum.Enum):
    SINGLE = "single"
    MULTIPLE = "multiple"


class ResultVisibility(enum.Enum):
    PUBLIC = "public"
    PRIVATE = "private"
    AFTER_VOTE = "after_vote"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.USER)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    polls = relationship("Poll", back_populates="creator")
    vote_records = relationship("VoteRecord", back_populates="user")


class Poll(Base):
    __tablename__ = "polls"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    vote_type = Column(Enum(VoteType), default=VoteType.SINGLE)
    max_choices = Column(Integer, default=1)
    is_anonymous = Column(Boolean, default=False)
    allow_guest = Column(Boolean, default=True)
    result_visibility = Column(Enum(ResultVisibility), default=ResultVisibility.PUBLIC)
    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    creator = relationship("User", back_populates="polls")
    options = relationship("Option", back_populates="poll", cascade="all, delete-orphan")
    vote_records = relationship("VoteRecord", back_populates="poll", cascade="all, delete-orphan")


class Option(Base):
    __tablename__ = "options"

    id = Column(Integer, primary_key=True, index=True)
    poll_id = Column(Integer, ForeignKey("polls.id"), nullable=False)
    text = Column(String(500), nullable=False)
    image_url = Column(String(500), nullable=True)
    sort_order = Column(Integer, default=0)
    vote_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    poll = relationship("Poll", back_populates="options")


class VoteRecord(Base):
    __tablename__ = "vote_records"

    id = Column(Integer, primary_key=True, index=True)
    poll_id = Column(Integer, ForeignKey("polls.id"), nullable=False)
    option_id = Column(Integer, ForeignKey("options.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    is_guest = Column(Boolean, default=False)
    voted_at = Column(DateTime, default=datetime.utcnow)

    poll = relationship("Poll", back_populates="vote_records")
    user = relationship("User", back_populates="vote_records")
