from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import func, update
from typing import Optional, List
from datetime import datetime, timezone
from contextlib import asynccontextmanager
import uuid

from app.database import get_db
from app.models import (
    Poll, Option, VoteRecord, VoteSession, 
    User, VoteType, ResultVisibility
)
from app.schemas import VoteRequest, VoteResult
from app.auth import get_current_user
from app.redis_client import redis_client
from app.config import settings

router = APIRouter(prefix="/api/vote", tags=["投票参与"])


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    return request.client.host if request.client else "127.0.0.1"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@asynccontextmanager
async def distributed_lock(lock_key: str, timeout: int = 10):
    lock_value = str(uuid.uuid4())
    acquired = False
    
    try:
        acquired = await redis_client.redis.set(
            f"lock:{lock_key}",
            lock_value,
            nx=True,
            ex=timeout
        )
        
        if not acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="请求处理中，请稍后重试"
            )
        
        yield
    finally:
        if acquired:
            current_value = await redis_client.redis.get(f"lock:{lock_key}")
            if current_value == lock_value:
                await redis_client.redis.delete(f"lock:{lock_key}")


async def has_already_voted(
    poll_id: int,
    user_id: Optional[int],
    ip_address: str,
    db: Session
) -> bool:
    if user_id:
        if await redis_client.has_user_voted(poll_id, user_id):
            return True
        
        db_session = db.query(VoteSession).filter(
            VoteSession.poll_id == poll_id,
            VoteSession.user_id == user_id
        ).first()
        
        if db_session:
            await redis_client.set_user_voted(poll_id, user_id)
            return True
    else:
        if await redis_client.has_ip_voted(poll_id, ip_address):
            return True
        
        recent_sessions = db.query(VoteSession).filter(
            VoteSession.poll_id == poll_id,
            VoteSession.ip_address == ip_address,
            VoteSession.is_guest == True
        ).order_by(VoteSession.voted_at.desc()).first()
        
        if recent_sessions:
            time_diff = utc_now() - recent_sessions.voted_at
            if time_diff.total_seconds() < 86400:
                await redis_client.set_ip_voted(poll_id, ip_address)
                return True
    
    return False


async def update_vote_counts_atomic(
    db: Session,
    poll_id: int,
    option_ids: List[int]
):
    from sqlalchemy import and_
    
    stmt = (
        update(Option)
        .where(and_(
            Option.poll_id == poll_id,
            Option.id.in_(option_ids)
        ))
        .values(vote_count=Option.vote_count + 1)
        .execution_options(synchronize_session="fetch")
    )
    result = db.execute(stmt)
    
    for opt_id in option_ids:
        await redis_client.increment_vote_count(poll_id, opt_id)
    
    await redis_client.increment_total_votes(poll_id)
    
    return result.rowcount


@router.post("/{poll_id}", response_model=VoteResult)
async def submit_vote(
    poll_id: int,
    vote_data: VoteRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    poll = db.query(Poll).filter(Poll.id == poll_id).first()
    if not poll:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投票不存在"
        )
    
    if not poll.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="投票已关闭"
        )
    
    now = utc_now()
    if poll.start_time and now < poll.start_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="投票尚未开始"
        )
    if poll.end_time and now > poll.end_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="投票已结束"
        )
    
    if not poll.allow_guest and not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="此投票需要登录才能参与"
        )
    
    client_ip = get_client_ip(request)
    user_agent = request.headers.get("User-Agent", "")
    user_id = current_user.id if current_user else None
    
    lock_key = f"vote:{poll_id}:{user_id if user_id else client_ip}"
    async with distributed_lock(lock_key, timeout=5):
        if await has_already_voted(poll_id, user_id, client_ip, db):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="您已经投过票了"
            )
        
        option_ids = vote_data.option_ids
        valid_option_ids = {opt.id for opt in poll.options}
        
        for opt_id in option_ids:
            if opt_id not in valid_option_ids:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"选项 {opt_id} 不存在"
                )
        
        if poll.vote_type == VoteType.SINGLE and len(option_ids) != 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="单选投票只能选择一个选项"
            )
        
        if poll.vote_type == VoteType.MULTIPLE:
            if len(option_ids) > poll.max_choices:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"最多只能选择 {poll.max_choices} 个选项"
                )
            if len(option_ids) < 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="至少选择一个选项"
                )
        
        unique_options = list(set(option_ids))
        if len(unique_options) != len(option_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="不能重复选择同一选项"
            )
        
        is_guest = current_user is None
        
        try:
            vote_session = VoteSession(
                poll_id=poll_id,
                user_id=user_id,
                ip_address=client_ip,
                user_agent=user_agent,
                is_guest=is_guest,
                voted_at=now
            )
            db.add(vote_session)
            db.flush()
            
            for opt_id in option_ids:
                vote_record = VoteRecord(
                    vote_session_id=vote_session.id,
                    poll_id=poll_id,
                    option_id=opt_id
                )
                db.add(vote_record)
            
            await update_vote_counts_atomic(db, poll_id, option_ids)
            
            if current_user:
                await redis_client.set_user_voted(poll_id, current_user.id)
            else:
                await redis_client.set_ip_voted(poll_id, client_ip)
            
            db.commit()
            
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="投票失败，请稍后重试"
            )
    
    return VoteResult(
        poll_id=poll_id,
        message="投票成功",
        success=True
    )


@router.get("/{poll_id}/check")
async def check_vote_status(
    poll_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    poll = db.query(Poll).filter(Poll.id == poll_id).first()
    if not poll:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投票不存在"
        )
    
    client_ip = get_client_ip(request)
    has_voted = await has_already_voted(
        poll_id,
        current_user.id if current_user else None,
        client_ip,
        db
    )
    
    return {
        "poll_id": poll_id,
        "has_voted": has_voted,
        "is_guest": current_user is None
    }


@router.get("/{poll_id}/results")
async def get_vote_results(
    poll_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    poll = db.query(Poll).filter(Poll.id == poll_id).first()
    if not poll:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投票不存在"
        )
    
    can_view = False
    client_ip = get_client_ip(request)
    
    is_creator = current_user and current_user.id == poll.created_by
    is_admin = current_user and current_user.role.value == "admin"
    
    if poll.result_visibility == ResultVisibility.PUBLIC:
        can_view = True
    elif poll.result_visibility == ResultVisibility.PRIVATE:
        if is_creator or is_admin:
            can_view = True
    elif poll.result_visibility == ResultVisibility.AFTER_VOTE:
        has_voted = await has_already_voted(
            poll_id,
            current_user.id if current_user else None,
            client_ip,
            db
        )
        if has_voted or is_creator or is_admin:
            can_view = True
    
    if not can_view:
        message = ""
        if poll.result_visibility == ResultVisibility.PRIVATE:
            message = "此投票结果为私有，仅创建者可见"
        elif poll.result_visibility == ResultVisibility.AFTER_VOTE:
            message = "请先投票后查看结果"
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=message
        )
    
    total_votes = await redis_client.get_total_votes(poll_id)
    if total_votes == 0:
        session_count = db.query(func.count(VoteSession.id)).filter(
            VoteSession.poll_id == poll_id
        ).scalar() or 0
        total_votes = session_count
        if total_votes > 0:
            await redis_client.set_total_votes(poll_id, total_votes)
    
    options = []
    for opt in poll.options:
        vote_count = await redis_client.get_vote_count(poll_id, opt.id)
        
        if vote_count == 0 and opt.vote_count > 0:
            vote_count = opt.vote_count
            await redis_client.set_vote_count(poll_id, opt.id, vote_count)
        
        percentage = (vote_count / total_votes * 100) if total_votes > 0 else 0
        
        options.append({
            "id": opt.id,
            "text": opt.text,
            "image_url": opt.image_url,
            "vote_count": vote_count,
            "percentage": round(percentage, 2)
        })
    
    options_sorted = sorted(options, key=lambda x: x["vote_count"], reverse=True)
    
    return {
        "poll_id": poll_id,
        "title": poll.title,
        "total_votes": total_votes,
        "options": options_sorted,
        "result_visibility": poll.result_visibility.value
    }
