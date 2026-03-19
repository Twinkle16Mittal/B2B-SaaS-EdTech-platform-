import uuid
import enum
from datetime import datetime
from sqlalchemy import (
    Column, String, Boolean, DateTime, ForeignKey, Enum as SAEnum, Integer, Text
)
from sqlalchemy.orm import relationship
from database import Base


def generate_uuid():
    return str(uuid.uuid4())


# ─────────────────────────────────────────
# Tenant
# ─────────────────────────────────────────
class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, unique=True, nullable=False)
    subdomain = Column(String, unique=True, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    users = relationship("User", back_populates="tenant", cascade="all, delete")
    classrooms = relationship("Classroom", back_populates="tenant", cascade="all, delete")


# ─────────────────────────────────────────
# User roles
# ─────────────────────────────────────────
class UserRole(str, enum.Enum):
    admin = "admin"
    instructor = "instructor"
    learner = "learner"


# ─────────────────────────────────────────
# User
# ─────────────────────────────────────────
class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=generate_uuid)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    email = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(SAEnum(UserRole), default=UserRole.learner)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    tenant = relationship("Tenant", back_populates="users")
    classrooms_created = relationship("Classroom", back_populates="instructor")
    participations = relationship("Participant", back_populates="user")


# ─────────────────────────────────────────
# Classroom status
# ─────────────────────────────────────────
class ClassroomStatus(str, enum.Enum):
    scheduled = "scheduled"
    live = "live"
    ended = "ended"


# ─────────────────────────────────────────
# Classroom
# ─────────────────────────────────────────
class Classroom(Base):
    __tablename__ = "classrooms"

    id = Column(String, primary_key=True, default=generate_uuid)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    instructor_id = Column(String, ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, default="")
    scheduled_at = Column(DateTime, nullable=True)
    status = Column(SAEnum(ClassroomStatus), default=ClassroomStatus.scheduled)
    max_participants = Column(Integer, default=100)
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    tenant = relationship("Tenant", back_populates="classrooms")
    instructor = relationship("User", back_populates="classrooms_created")
    participants = relationship("Participant", back_populates="classroom", cascade="all, delete")


# ─────────────────────────────────────────
# Participant (join table)
# ─────────────────────────────────────────
class Participant(Base):
    __tablename__ = "participants"

    id = Column(String, primary_key=True, default=generate_uuid)
    classroom_id = Column(String, ForeignKey("classrooms.id"), nullable=False)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    joined_at = Column(DateTime, default=datetime.utcnow)

    classroom = relationship("Classroom", back_populates="participants")
    user = relationship("User", back_populates="participations")
