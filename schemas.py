from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr
from models import UserRole, ClassroomStatus


# ─────────────────────────────────────────
# Tenant schemas
# ─────────────────────────────────────────
class TenantCreate(BaseModel):
    name: str
    subdomain: str


class TenantResponse(BaseModel):
    id: str
    name: str
    subdomain: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────
# Auth / User schemas
# ─────────────────────────────────────────
class UserRegister(BaseModel):
    tenant_id: str
    email: EmailStr
    full_name: str
    password: str
    role: UserRole = UserRole.learner


class UserResponse(BaseModel):
    id: str
    tenant_id: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    tenant_id: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ─────────────────────────────────────────
# Classroom schemas
# ─────────────────────────────────────────
class ClassroomCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    scheduled_at: Optional[datetime] = None
    max_participants: Optional[int] = 100


class ClassroomResponse(BaseModel):
    id: str
    tenant_id: str
    instructor_id: str
    title: str
    description: str
    scheduled_at: Optional[datetime]
    status: ClassroomStatus
    max_participants: int
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────
# Participant schemas
# ─────────────────────────────────────────
class ParticipantResponse(BaseModel):
    id: str
    classroom_id: str
    user_id: str
    joined_at: datetime
    user: UserResponse

    model_config = {"from_attributes": True}
