from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional, Dict, Any
from enum import Enum
import uuid
from datetime import datetime, timezone


class NotificationType(str, Enum):
    EMAIL = "email"
    SMS = "sms"
    TELEGRAM = "telegram"


class NotificationPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class NotificationStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DELIVERED = "delivered"
    FAILED = "failed"
    RETRY = "retry"


class UserContact(BaseModel):
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    telegram_chat_id: Optional[str] = None

    @classmethod
    @field_validator('phone')
    def validate_phone(cls, v):
        if v and not v.startswith('+'):
            raise ValueError('Phone number must start with +')
        return v


class NotificationMessage(BaseModel):
    id: str = None
    user_id: str
    contacts: UserContact
    title: str
    content: str
    notification_type: Optional[NotificationType] = None  # Auto-selected if None
    priority: NotificationPriority = NotificationPriority.MEDIUM
    status: NotificationStatus = NotificationStatus.PENDING
    retry_count: int = 0
    max_retries: int = 3
    created_at: datetime = None
    updated_at: datetime = None
    metadata: Optional[Dict[str, Any]] = None

    def __init__(self, **data):
        if 'id' not in data:
            data['id'] = str(uuid.uuid4())
        if 'created_at' not in data:
            data['created_at'] = datetime.now(timezone.utc)
        if 'updated_at' not in data:
            data['updated_at'] = datetime.now(timezone.utc)
        super().__init__(**data)

    class Config:
        use_enum_values = True


class NotificationRequest(BaseModel):
    user_id: str
    contacts: UserContact
    title: str
    content: str
    notification_type: Optional[NotificationType] = None
    priority: NotificationPriority = NotificationPriority.MEDIUM
    metadata: Optional[Dict[str, Any]] = None


class NotificationResponse(BaseModel):
    id: str
    status: NotificationStatus
    message: str
