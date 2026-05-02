from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from datetime import datetime, timezone
from app.database import get_db
from app.models import Poll, Option, VoteSession, User, VoteType, ResultVisibility
from app.schemas import (
    PollCreate, PollUpdate, PollResponse, PollListResponse,
    VoteType as SchemaVoteType, ResultVisibility as SchemaResultVisibility
)
from app.auth import get_current_active_user, get_current_admin_user
from app.redis_client import redis_client

router = APIRouter(prefix="/api/polls", tags=["投票管理"])


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def get_poll_with_stats(db: Session, poll: Poll) -> PollResponse:
    total_votes = await redis_client.get_total_votes(poll.id)
    
    if total_votes == 0:
        session_count = db.query(func.count(VoteSession.id)).filter(
            VoteSession.poll_id == poll.id
        ).scalar() or 0
        total_votes = session_count
    
    options = []
    for opt in poll.options:
        vote_count = await redis_client.get_vote_count(poll.id, opt.id)
        if vote_count == 0 and opt.vote_count > 0:
            vote_count = opt.vote_count
            await redis_client.set_vote_count(poll.id, opt.id, vote_count)
        
        options.append({
            "id": opt.id,
            "poll_id": opt.poll_id,
            "text": opt.text,
            "image_url": opt.image_url,
            "sort_order": opt.sort_order,
            "vote_count": vote_count
        })
    
    creator_username = None
    if poll.creator:
        creator_username = poll.creator.username
    
    return PollResponse(
        id=poll.id,
        title=poll.title,
        description=poll.description,
        vote_type=SchemaVoteType(poll.vote_type.value),
        max_choices=poll.max_choices,
        is_anonymous=poll.is_anonymous,
        allow_guest=poll.allow_guest,
        result_visibility=SchemaResultVisibility(poll.result_visibility.value),
        start_time=poll.start_time,
        end_time=poll.end_time,
        created_by=poll.created_by,
        creator_username=creator_username,
        is_active=poll.is_active,
        created_at=poll.created_at,
        options=options,
        total_votes=total_votes
    )


def can_modify_poll(poll: Poll, current_user: User) -> bool:
    if current_user.role.value == "admin":
        return True
    if poll.created_by is None:
        return False
    return poll.created_by == current_user.id


@router.post("", response_model=PollResponse)
async def create_poll(
    poll_data: PollCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if poll_data.end_time:
        if poll_data.end_time < utc_now():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="结束时间不能早于当前时间"
            )
    
    if poll_data.vote_type.value == "multiple" and poll_data.max_choices < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="多选投票的最大选择数必须大于0"
        )
    
    if len(poll_data.options) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="至少需要2个选项"
        )
    
    unique_options = {opt.text.strip() for opt in poll_data.options if opt.text.strip()}
    if len(unique_options) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="选项内容不能重复或为空"
        )
    
    new_poll = Poll(
        title=poll_data.title.strip(),
        description=poll_data.description.strip() if poll_data.description else None,
        vote_type=VoteType(poll_data.vote_type.value),
        max_choices=poll_data.max_choices,
        is_anonymous=poll_data.is_anonymous,
        allow_guest=poll_data.allow_guest,
        result_visibility=ResultVisibility(poll_data.result_visibility.value),
        end_time=poll_data.end_time,
        created_by=current_user.id
    )
    
    db.add(new_poll)
    db.flush()
    
    for idx, opt_data in enumerate(poll_data.options):
        option = Option(
            poll_id=new_poll.id,
            text=opt_data.text.strip(),
            image_url=opt_data.image_url.strip() if opt_data.image_url else None,
            sort_order=idx
        )
        db.add(option)
    
    db.commit()
    db.refresh(new_poll)
    
    return await get_poll_with_stats(db, new_poll)


@router.get("", response_model=List[PollListResponse])
def list_polls(
    skip: int = 0,
    limit: int = 20,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Poll)
    
    now = utc_now()
    
    if is_active is not None:
        if is_active:
            query = query.filter(
                Poll.is_active == True,
                (Poll.end_time == None) | (Poll.end_time > now)
            )
        else:
            query = query.filter(
                (Poll.is_active == False) | 
                ((Poll.end_time != None) & (Poll.end_time <= now))
            )
    
    if skip < 0:
        skip = 0
    if limit < 1 or limit > 100:
        limit = 20
    
    polls = query.order_by(Poll.created_at.desc()).offset(skip).limit(limit).all()
    
    result = []
    for poll in polls:
        session_count = db.query(func.count(VoteSession.id)).filter(
            VoteSession.poll_id == poll.id
        ).scalar() or 0
        
        actually_active = poll.is_active and (poll.end_time is None or poll.end_time > now)
        
        result.append(PollListResponse(
            id=poll.id,
            title=poll.title,
            description=poll.description,
            vote_type=SchemaVoteType(poll.vote_type.value),
            is_active=actually_active,
            start_time=poll.start_time,
            end_time=poll.end_time,
            total_votes=session_count,
            created_at=poll.created_at
        ))
    
    return result


@router.get("/{poll_id}", response_model=PollResponse)
async def get_poll(
    poll_id: int,
    db: Session = Depends(get_db)
):
    poll = db.query(Poll).filter(Poll.id == poll_id).first()
    if not poll:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投票不存在"
        )
    
    return await get_poll_with_stats(db, poll)


@router.put("/{poll_id}", response_model=PollResponse)
async def update_poll(
    poll_id: int,
    poll_data: PollUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    poll = db.query(Poll).filter(Poll.id == poll_id).first()
    if not poll:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投票不存在"
        )
    
    if not can_modify_poll(poll, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权编辑此投票"
        )
    
    update_data = poll_data.model_dump(exclude_unset=True)
    
    if "end_time" in update_data and update_data["end_time"]:
        if update_data["end_time"] < utc_now():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="结束时间不能早于当前时间"
            )
    
    for key, value in update_data.items():
        if key == "result_visibility" and value:
            setattr(poll, key, ResultVisibility(value))
        elif key == "title" and value:
            setattr(poll, key, value.strip())
        elif key == "description" and value:
            setattr(poll, key, value.strip())
        else:
            setattr(poll, key, value)
    
    db.commit()
    db.refresh(poll)
    
    return await get_poll_with_stats(db, poll)


@router.delete("/{poll_id}")
async def delete_poll(
    poll_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    poll = db.query(Poll).filter(Poll.id == poll_id).first()
    if not poll:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投票不存在"
        )
    
    if not can_modify_poll(poll, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权删除此投票"
        )
    
    await redis_client.delete_poll_cache(poll_id)
    
    db.delete(poll)
    db.commit()
    
    return {"message": "投票已删除", "poll_id": poll_id}


@router.get("/my/list", response_model=List[PollListResponse])
def my_polls(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    polls = db.query(Poll).filter(
        Poll.created_by == current_user.id
    ).order_by(Poll.created_at.desc()).all()
    
    now = utc_now()
    result = []
    
    for poll in polls:
        session_count = db.query(func.count(VoteSession.id)).filter(
            VoteSession.poll_id == poll.id
        ).scalar() or 0
        
        actually_active = poll.is_active and (poll.end_time is None or poll.end_time > now)
        
        result.append(PollListResponse(
            id=poll.id,
            title=poll.title,
            description=poll.description,
            vote_type=SchemaVoteType(poll.vote_type.value),
            is_active=actually_active,
            start_time=poll.start_time,
            end_time=poll.end_time,
            total_votes=session_count,
            created_at=poll.created_at
        ))
    
    return result
