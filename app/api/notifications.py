"""Notifications API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Notification
from app.schemas.notification import NotificationResponse, NotificationListResponse
from app.services.notification import NotificationService

router = APIRouter()


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    unread_only: bool = False,
    category: str | None = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List notifications."""
    query = select(Notification)

    if unread_only:
        query = query.where(Notification.read == False)

    if category:
        query = query.where(Notification.category == category)

    # Get total count
    count_query = select(func.count(Notification.id))
    if unread_only:
        count_query = count_query.where(Notification.read == False)
    if category:
        count_query = count_query.where(Notification.category == category)

    count_result = await db.execute(count_query)
    total = count_result.scalar() or 0

    # Get unread count
    unread_result = await db.execute(
        select(func.count(Notification.id)).where(Notification.read == False)
    )
    unread_count = unread_result.scalar() or 0

    # Execute main query
    result = await db.execute(
        query.order_by(desc(Notification.created_at))
        .offset(skip)
        .limit(limit)
    )
    notifications = result.scalars().all()

    return NotificationListResponse(
        items=[
            NotificationResponse(
                id=n.id,
                level=n.level,
                category=n.category,
                title=n.title,
                message=n.message,
                entity_type=n.entity_type,
                entity_id=n.entity_id,
                read=n.read,
                read_at=n.read_at,
                created_at=n.created_at,
            )
            for n in notifications
        ],
        total=total,
        unread_count=unread_count,
    )


@router.get("/unread-count")
async def get_unread_count(
    db: AsyncSession = Depends(get_db),
):
    """Get count of unread notifications."""
    service = NotificationService(db)
    count = await service.get_unread_count()
    return {"unread_count": count}


@router.post("/{notification_id}/read")
async def mark_as_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Mark a notification as read."""
    service = NotificationService(db)
    success = await service.mark_as_read(notification_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    return {"message": "Notification marked as read"}


@router.post("/read-all")
async def mark_all_as_read(
    db: AsyncSession = Depends(get_db),
):
    """Mark all notifications as read."""
    service = NotificationService(db)
    count = await service.mark_all_as_read()
    return {"message": f"Marked {count} notifications as read"}


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notification(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Delete a notification."""
    result = await db.execute(
        select(Notification).where(Notification.id == notification_id)
    )
    notification = result.scalar_one_or_none()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    await db.delete(notification)
    await db.commit()
