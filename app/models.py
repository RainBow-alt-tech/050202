from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime, 
    ForeignKey, Enum, Index, UniqueConstraint, CheckConstraint
)
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.database import Base
import enum


def utc_now():
    return datetime.now(timezone.utc)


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
    role = Column(Enum(UserRole), default=UserRole.USER, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), 
        default=utc_now, 
        onupdate=utc_now, 
        nullable=False
    )

    polls = relationship(
        "Poll", 
        back_populates="creator",
        cascade="save-update, merge",
        passive_deletes=True
    )
    vote_sessions = relationship(
        "VoteSession", 
        back_populates="user",
        cascade="save-update, merge",
        passive_deletes=True
    )

    __table_args__ = (
        Index('idx_users_role', 'role'),
        Index('idx_users_active', 'is_active'),
    )


class Poll(Base):
    __tablename__ = "polls"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    vote_type = Column(Enum(VoteType), default=VoteType.SINGLE, nullable=False)
    max_choices = Column(Integer, default=1, nullable=False)
    is_anonymous = Column(Boolean, default=False, nullable=False)
    allow_guest = Column(Boolean, default=True, nullable=False)
    result_visibility = Column(
        Enum(ResultVisibility), 
        default=ResultVisibility.PUBLIC, 
        nullable=False
    )
    start_time = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by = Column(
        Integer, 
        ForeignKey("users.id", ondelete="SET NULL", name="fk_polls_creator"),
        nullable=True
    )
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), 
        default=utc_now, 
        onupdate=utc_now, 
        nullable=False
    )

    creator = relationship("User", back_populates="polls")
    options = relationship(
        "Option", 
        back_populates="poll",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Option.sort_order"
    )
    vote_sessions = relationship(
        "VoteSession", 
        back_populates="poll",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    __table_args__ = (
        Index('idx_polls_active_time', 'is_active', 'start_time', 'end_time'),
        Index('idx_polls_creator', 'created_by'),
        Index('idx_polls_created_at', 'created_at'),
        CheckConstraint('max_choices >= 1', name='ck_polls_max_choices'),
    )


class Option(Base):
    __tablename__ = "options"

    id = Column(Integer, primary_key=True, index=True)
    poll_id = Column(
        Integer, 
        ForeignKey("polls.id", ondelete="CASCADE", name="fk_options_poll"),
        nullable=False,
        index=True
    )
    text = Column(String(500), nullable=False)
    image_url = Column(String(500), nullable=True)
    sort_order = Column(Integer, default=0, nullable=False)
    vote_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), 
        default=utc_now, 
        onupdate=utc_now, 
        nullable=False
    )

    poll = relationship("Poll", back_populates="options")

    __table_args__ = (
        Index('idx_options_poll_sort', 'poll_id', 'sort_order'),
        CheckConstraint('vote_count >= 0', name='ck_options_vote_count'),
        CheckConstraint('sort_order >= 0', name='ck_options_sort_order'),
    )


class VoteSession(Base):
    __tablename__ = "vote_sessions"

    id = Column(Integer, primary_key=True, index=True)
    poll_id = Column(
        Integer, 
        ForeignKey("polls.id", ondelete="CASCADE", name="fk_vote_sessions_poll"),
        nullable=False,
        index=True
    )
    user_id = Column(
        Integer, 
        ForeignKey("users.id", ondelete="SET NULL", name="fk_vote_sessions_user"),
        nullable=True,
        index=True
    )
    ip_address = Column(String(45), nullable=True, index=True)
    user_agent = Column(String(500), nullable=True)
    is_guest = Column(Boolean, default=False, nullable=False)
    voted_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    poll = relationship("Poll", back_populates="vote_sessions")
    user = relationship("User", back_populates="vote_sessions")
    vote_records = relationship(
        "VoteRecord", 
        back_populates="vote_session",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint(
            'poll_id', 'user_id', 
            name='uq_vote_sessions_poll_user',
            postgresql_nulls_not_distinct=True
        ),
        Index('idx_vote_sessions_poll_ip', 'poll_id', 'ip_address'),
        Index('idx_vote_sessions_voted_at', 'voted_at'),
    )


class VoteRecord(Base):
    __tablename__ = "vote_records"

    id = Column(Integer, primary_key=True, index=True)
    vote_session_id = Column(
        Integer, 
        ForeignKey("vote_sessions.id", ondelete="CASCADE", name="fk_vote_records_session"),
        nullable=False,
        index=True
    )
    poll_id = Column(
        Integer, 
        ForeignKey("polls.id", ondelete="CASCADE", name="fk_vote_records_poll"),
        nullable=False,
        index=True
    )
    option_id = Column(
        Integer, 
        ForeignKey("options.id", ondelete="CASCADE", name="fk_vote_records_option"),
        nullable=False,
        index=True
    )
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    vote_session = relationship("VoteSession", back_populates="vote_records")

    __table_args__ = (
        UniqueConstraint(
            'vote_session_id', 'option_id', 
            name='uq_vote_records_session_option'
        ),
        Index('idx_vote_records_poll_option', 'poll_id', 'option_id'),
    )
