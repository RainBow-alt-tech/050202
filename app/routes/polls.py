from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from datetime import datetime
from app.database import get_db
from app.models import Poll, Option, VoteRecord, User, VoteType, ResultVisibility
from app.schemas import (
    PollCreate, PollUpdate, PollResponse, PollListResponse,
    VoteType as SchemaVoteType, ResultVisibility as SchemaResultVisibility
)
from app.auth import get_current_active_user, get_current_admin_user
from app.redis_client import redis_client

router = APIRouter(prefix="/api/polls", tags=["投票管理"])


async def get_poll_with_stats(db: Session, poll: Poll) -> PollResponse:
    total_votes = await redis_client.get_total_votes(poll.id)
    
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


@router.post("", response_model=PollResponse)
async def create_poll(
    poll_data: PollCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    new_poll = Poll(
        title=poll_data.title,
        description=poll_data.description,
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
            text=opt_data.text,
            image_url=opt_data.image_url,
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
    
    if is_active is not None:
        query = query.filter(Poll.is_active == is_active)
    
    polls = query.order_by(Poll.created_at.desc()).offset(skip).limit(limit).all()
    
    result = []
    for poll in polls:
        total_votes = db.query(func.count(VoteRecord.id)).filter(
            VoteRecord.poll_id == poll.id
        ).scalar() or 0
        
        result.append(PollListResponse(
            id=poll.id,
            title=poll.title,
            description=poll.description,
            vote_type=SchemaVoteType(poll.vote_type.value),
            is_active=poll.is_active,
            start_time=poll.start_time,
            end_time=poll.end_time,
            total_votes=total_votes,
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
    
    if poll.created_by != current_user.id and current_user.role.value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权编辑此投票"
        )
    
    update_data = poll_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if key == "result_visibility" and value:
            setattr(poll, key, ResultVisibility(value))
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
    
    if poll.created_by != current_user.id and current_user.role.value != "admin":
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
    
    result = []
    for poll in polls:
        total_votes = db.query(func.count(VoteRecord.id)).filter(
            VoteRecord.poll_id == poll.id
        ).scalar() or 0
        
        result.append(PollListResponse(
            id=poll.id,
            title=poll.title,
            description=poll.description,
            vote_type=SchemaVoteType(poll.vote_type.value),
            is_active=poll.is_active,
            start_time=poll.start_time,
            end_time=poll.end_time,
            total_votes=total_votes,
            created_at=poll.created_at
        ))
    
    return result
