from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"


class VoteType(str, Enum):
    SINGLE = "single"
    MULTIPLE = "multiple"


class ResultVisibility(str, Enum):
    PUBLIC = "public"
    PRIVATE = "private"
    AFTER_VOTE = "after_vote"


class UserBase(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    email: Optional[str] = Field(None, max_length=100)


class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=100)


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(UserBase):
    id: int
    role: UserRole
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class OptionBase(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)
    image_url: Optional[str] = Field(None, max_length=500)


class OptionCreate(OptionBase):
    pass


class OptionResponse(OptionBase):
    id: int
    poll_id: int
    sort_order: int
    vote_count: int

    class Config:
        from_attributes = True


class PollBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    vote_type: VoteType = VoteType.SINGLE
    max_choices: int = Field(1, ge=1)
    is_anonymous: bool = False
    allow_guest: bool = True
    result_visibility: ResultVisibility = ResultVisibility.PUBLIC
    end_time: Optional[datetime] = None


class PollCreate(PollBase):
    options: List[OptionCreate] = Field(..., min_length=2)


class PollUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    is_anonymous: Optional[bool] = None
    allow_guest: Optional[bool] = None
    result_visibility: Optional[ResultVisibility] = None
    end_time: Optional[datetime] = None
    is_active: Optional[bool] = None


class PollResponse(PollBase):
    id: int
    created_by: int
    creator_username: Optional[str] = None
    is_active: bool
    start_time: datetime
    created_at: datetime
    options: List[OptionResponse] = []
    total_votes: int = 0

    class Config:
        from_attributes = True


class VoteRequest(BaseModel):
    option_ids: List[int] = Field(..., min_length=1)


class VoteResult(BaseModel):
    poll_id: int
    message: str
    success: bool


class PollListResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    vote_type: VoteType
    is_active: bool
    start_time: datetime
    end_time: Optional[datetime]
    total_votes: int
    created_at: datetime

    class Config:
        from_attributes = True
