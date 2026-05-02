from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from app.database import get_db
from app.models import Poll, Option, VoteRecord, User, VoteType, ResultVisibility
from app.schemas import VoteRequest, VoteResult, PollResponse, OptionResponse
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


async def has_already_voted(
    poll_id: int,
    user_id: Optional[int],
    ip_address: str,
    db: Session
) -> bool:
    if user_id:
        if await redis_client.has_user_voted(poll_id, user_id):
            return True
        db_record = db.query(VoteRecord).filter(
            VoteRecord.poll_id == poll_id,
            VoteRecord.user_id == user_id
        ).first()
        if db_record:
            await redis_client.set_user_voted(poll_id, user_id)
            return True
    else:
        if await redis_client.has_ip_voted(poll_id, ip_address):
            return True
        db_record = db.query(VoteRecord).filter(
            VoteRecord.poll_id == poll_id,
            VoteRecord.ip_address == ip_address,
            VoteRecord.is_guest == True
        ).first()
        if db_record:
            await redis_client.set_ip_voted(poll_id, ip_address)
            return True
    
    return False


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
    
    now = datetime.utcnow()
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
    
    if await has_already_voted(poll_id, current_user.id if current_user else None, client_ip, db):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="您已经投过票了"
        )
    
    option_ids = vote_data.option_ids
    valid_option_ids = [opt.id for opt in poll.options]
    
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
    user_id = current_user.id if current_user else None
    
    for opt_id in option_ids:
        vote_record = VoteRecord(
            poll_id=poll_id,
            option_id=opt_id,
            user_id=user_id,
            ip_address=client_ip,
            user_agent=user_agent,
            is_guest=is_guest
        )
        db.add(vote_record)
        
        option = db.query(Option).filter(Option.id == opt_id).first()
        if option:
            option.vote_count += 1
        
        await redis_client.increment_vote_count(poll_id, opt_id)
    
    await redis_client.increment_total_votes(poll_id)
    
    if current_user:
        await redis_client.set_user_voted(poll_id, current_user.id)
    else:
        await redis_client.set_ip_voted(poll_id, client_ip)
    
    db.commit()
    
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
    
    if poll.result_visibility == ResultVisibility.PUBLIC:
        can_view = True
    elif poll.result_visibility == ResultVisibility.PRIVATE:
        if current_user and (current_user.id == poll.created_by or current_user.role.value == "admin"):
            can_view = True
    elif poll.result_visibility == ResultVisibility.AFTER_VOTE:
        has_voted = await has_already_voted(
            poll_id,
            current_user.id if current_user else None,
            client_ip,
            db
        )
        if has_voted:
            can_view = True
        elif current_user and (current_user.id == poll.created_by or current_user.role.value == "admin"):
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
        from sqlalchemy import func
        total_votes = db.query(func.count(VoteRecord.id)).filter(
            VoteRecord.poll_id == poll_id
        ).scalar() or 0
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
