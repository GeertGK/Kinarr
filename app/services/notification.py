"""Notification service for alerts and webhooks."""

import asyncio
import json
import logging
from datetime import datetime
from typing import Literal

import httpx
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Notification

logger = logging.getLogger(__name__)
settings = get_settings()


class NotificationService:
    """Handles creating and sending notifications."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        title: str,
        message: str,
        level: Literal["info", "success", "warning", "error"] = "info",
        category: str = "system",
        entity_type: str | None = None,
        entity_id: int | None = None,
        send_external: bool = True,
    ) -> Notification:
        """Create a new notification and optionally send external alerts."""
        notification = Notification(
            level=level,
            category=category,
            title=title,
            message=message,
            entity_type=entity_type,
            entity_id=entity_id,
        )
        self.db.add(notification)
        await self.db.commit()
        await self.db.refresh(notification)

        if send_external:
            # Send external notifications asynchronously
            asyncio.create_task(self._send_external(notification))

        return notification

    async def _send_external(self, notification: Notification) -> None:
        """Send notification to external services (email, webhooks)."""
        tasks = []

        # Send email if configured
        if settings.smtp_host and settings.smtp_to:
            tasks.append(self._send_email(notification))

        # Send Discord webhook if configured
        if settings.webhook_discord:
            tasks.append(self._send_discord(notification))

        # Send Slack webhook if configured
        if settings.webhook_slack:
            tasks.append(self._send_slack(notification))

        # Send generic webhook if configured
        if settings.webhook_generic:
            tasks.append(self._send_generic_webhook(notification))

        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Update notification with send status
            notification.email_sent = any(
                r is True for r in results[:1] if settings.smtp_host
            )
            notification.webhook_sent = any(
                r is True for r in results[1:] if r is True
            )
            await self.db.commit()

    async def _send_email(self, notification: Notification) -> bool:
        """Send notification via email."""
        try:
            import aiosmtplib
            from email.mime.text import MIMEText

            msg = MIMEText(f"{notification.message}\n\nLevel: {notification.level}")
            msg["Subject"] = f"[Sortarr] {notification.title}"
            msg["From"] = settings.smtp_from
            msg["To"] = settings.smtp_to

            await aiosmtplib.send(
                msg,
                hostname=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_user or None,
                password=settings.smtp_password or None,
                start_tls=True,
            )
            logger.info(f"Email notification sent: {notification.title}")
            return True

        except Exception as e:
            logger.error(f"Failed to send email notification: {e}")
            return False

    async def _send_discord(self, notification: Notification) -> bool:
        """Send notification to Discord webhook."""
        try:
            # Discord color codes
            colors = {
                "info": 3447003,     # Blue
                "success": 3066993,  # Green
                "warning": 15105570, # Orange
                "error": 15158332,   # Red
            }

            payload = {
                "embeds": [{
                    "title": notification.title,
                    "description": notification.message,
                    "color": colors.get(notification.level, 3447003),
                    "timestamp": notification.created_at.isoformat(),
                    "footer": {"text": "Sortarr"},
                }]
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    settings.webhook_discord,
                    json=payload,
                    timeout=10,
                )
                response.raise_for_status()

            logger.info(f"Discord notification sent: {notification.title}")
            return True

        except Exception as e:
            logger.error(f"Failed to send Discord notification: {e}")
            return False

    async def _send_slack(self, notification: Notification) -> bool:
        """Send notification to Slack webhook."""
        try:
            # Slack emoji for levels
            emojis = {
                "info": ":information_source:",
                "success": ":white_check_mark:",
                "warning": ":warning:",
                "error": ":x:",
            }

            payload = {
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": f"{emojis.get(notification.level, '')} {notification.title}",
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": notification.message,
                        }
                    },
                    {
                        "type": "context",
                        "elements": [{
                            "type": "mrkdwn",
                            "text": f"Sortarr | {notification.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
                        }]
                    }
                ]
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    settings.webhook_slack,
                    json=payload,
                    timeout=10,
                )
                response.raise_for_status()

            logger.info(f"Slack notification sent: {notification.title}")
            return True

        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")
            return False

    async def _send_generic_webhook(self, notification: Notification) -> bool:
        """Send notification to a generic webhook endpoint."""
        try:
            payload = {
                "event": "notification",
                "data": {
                    "id": notification.id,
                    "level": notification.level,
                    "category": notification.category,
                    "title": notification.title,
                    "message": notification.message,
                    "entity_type": notification.entity_type,
                    "entity_id": notification.entity_id,
                    "created_at": notification.created_at.isoformat(),
                }
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    settings.webhook_generic,
                    json=payload,
                    timeout=10,
                )
                response.raise_for_status()

            logger.info(f"Generic webhook sent: {notification.title}")
            return True

        except Exception as e:
            logger.error(f"Failed to send generic webhook: {e}")
            return False

    async def mark_as_read(self, notification_id: int) -> bool:
        """Mark a notification as read."""
        result = await self.db.execute(
            select(Notification).where(Notification.id == notification_id)
        )
        notification = result.scalar_one_or_none()

        if notification:
            notification.read = True
            notification.read_at = datetime.utcnow()
            await self.db.commit()
            return True

        return False

    async def mark_all_as_read(self) -> int:
        """Mark all notifications as read. Returns count of updated notifications."""
        result = await self.db.execute(
            select(Notification).where(Notification.read == False)
        )
        notifications = result.scalars().all()

        now = datetime.utcnow()
        for notification in notifications:
            notification.read = True
            notification.read_at = now

        await self.db.commit()
        return len(notifications)

    async def get_unread_count(self) -> int:
        """Get count of unread notifications."""
        result = await self.db.execute(
            select(func.count(Notification.id)).where(Notification.read == False)
        )
        return result.scalar() or 0
