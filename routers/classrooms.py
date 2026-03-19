import json
from datetime import datetime
from typing import Dict, List
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status, Query
from sqlalchemy.orm import Session
from database import get_db
import models
import schemas
import auth as auth_utils

router = APIRouter(prefix="/classrooms", tags=["Live Classrooms"])

# ─── In-process WebSocket connection manager ──────────────────────────────────
class ConnectionManager:
    def __init__(self):
        # classroom_id -> list of (websocket, user_id)
        self.active: Dict[str, List[tuple]] = {}

    def get_room(self, classroom_id: str) -> List[tuple]:
        return self.active.get(classroom_id, [])

    async def connect(self, classroom_id: str, websocket: WebSocket, user_id: str):
        await websocket.accept()
        if classroom_id not in self.active:
            self.active[classroom_id] = []
        self.active[classroom_id].append((websocket, user_id))

    def disconnect(self, classroom_id: str, websocket: WebSocket):
        if classroom_id in self.active:
            self.active[classroom_id] = [
                (ws, uid) for ws, uid in self.active[classroom_id] if ws != websocket
            ]

    async def broadcast(self, classroom_id: str, message: dict):
        dead = []
        for ws, uid in self.get_room(classroom_id):
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(classroom_id, ws)


manager = ConnectionManager()


# ─── Classroom CRUD ────────────────────────────────────────────────────────────

@router.post("", response_model=schemas.ClassroomResponse, status_code=201)
def create_classroom(
    payload: schemas.ClassroomCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_utils.require_role(
        models.UserRole.instructor, models.UserRole.admin
    )),
):
    """Create a new live classroom (instructor/admin only, tenant-scoped)."""
    classroom = models.Classroom(
        tenant_id=current_user.tenant_id,
        instructor_id=current_user.id,
        title=payload.title,
        description=payload.description or "",
        scheduled_at=payload.scheduled_at,
        max_participants=payload.max_participants or 100,
    )
    db.add(classroom)
    db.commit()
    db.refresh(classroom)
    return classroom


@router.get("", response_model=list[schemas.ClassroomResponse])
def list_classrooms(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_utils.get_current_user),
):
    """List all classrooms for the current user's tenant."""
    return (
        db.query(models.Classroom)
        .filter(models.Classroom.tenant_id == current_user.tenant_id)
        .order_by(models.Classroom.created_at.desc())
        .all()
    )


@router.get("/{classroom_id}", response_model=schemas.ClassroomResponse)
def get_classroom(
    classroom_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_utils.get_current_user),
):
    """Get classroom detail (tenant-scoped)."""
    classroom = _get_tenant_classroom(db, classroom_id, current_user.tenant_id)
    return classroom


@router.post("/{classroom_id}/start", response_model=schemas.ClassroomResponse)
async def start_classroom(
    classroom_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_utils.require_role(
        models.UserRole.instructor, models.UserRole.admin
    )),
):
    """Start a scheduled classroom session."""
    classroom = _get_tenant_classroom(db, classroom_id, current_user.tenant_id)
    if classroom.status == models.ClassroomStatus.ended:
        raise HTTPException(status_code=400, detail="Classroom has already ended")
    if classroom.status == models.ClassroomStatus.live:
        raise HTTPException(status_code=400, detail="Classroom is already live")
    if classroom.instructor_id != current_user.id and current_user.role != models.UserRole.admin:
        raise HTTPException(status_code=403, detail="Only the instructor can start the classroom")

    classroom.status = models.ClassroomStatus.live
    classroom.started_at = datetime.utcnow()
    db.commit()
    db.refresh(classroom)

    # Notify connected WebSocket clients
    await manager.broadcast(classroom_id, {
        "event": "classroom_started",
        "classroom_id": classroom_id,
        "started_at": classroom.started_at.isoformat(),
        "started_by": current_user.full_name,
    })
    return classroom


@router.post("/{classroom_id}/end", response_model=schemas.ClassroomResponse)
async def end_classroom(
    classroom_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_utils.require_role(
        models.UserRole.instructor, models.UserRole.admin
    )),
):
    """End an active live classroom session."""
    classroom = _get_tenant_classroom(db, classroom_id, current_user.tenant_id)
    if classroom.status != models.ClassroomStatus.live:
        raise HTTPException(status_code=400, detail="Classroom is not currently live")
    if classroom.instructor_id != current_user.id and current_user.role != models.UserRole.admin:
        raise HTTPException(status_code=403, detail="Only the instructor can end the classroom")

    classroom.status = models.ClassroomStatus.ended
    classroom.ended_at = datetime.utcnow()
    db.commit()
    db.refresh(classroom)

    await manager.broadcast(classroom_id, {
        "event": "classroom_ended",
        "classroom_id": classroom_id,
        "ended_at": classroom.ended_at.isoformat(),
        "ended_by": current_user.full_name,
    })
    return classroom


@router.post("/{classroom_id}/join", response_model=schemas.ClassroomResponse)
async def join_classroom(
    classroom_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_utils.get_current_user),
):
    """Learner joins a live classroom."""
    classroom = _get_tenant_classroom(db, classroom_id, current_user.tenant_id)
    if classroom.status == models.ClassroomStatus.ended:
        raise HTTPException(status_code=400, detail="Classroom has already ended")

    # Check participant cap
    participant_count = (
        db.query(models.Participant)
        .filter(models.Participant.classroom_id == classroom_id)
        .count()
    )
    if participant_count >= classroom.max_participants:
        raise HTTPException(status_code=400, detail="Classroom is full")

    # Idempotent — don't double-join
    existing = db.query(models.Participant).filter(
        models.Participant.classroom_id == classroom_id,
        models.Participant.user_id == current_user.id,
    ).first()
    if not existing:
        participant = models.Participant(
            classroom_id=classroom_id,
            user_id=current_user.id,
        )
        db.add(participant)
        db.commit()

        await manager.broadcast(classroom_id, {
            "event": "user_joined",
            "classroom_id": classroom_id,
            "user_id": current_user.id,
            "user_name": current_user.full_name,
        })

    return classroom


@router.get("/{classroom_id}/participants", response_model=list[schemas.ParticipantResponse])
def list_participants(
    classroom_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_utils.require_role(
        models.UserRole.instructor, models.UserRole.admin, models.UserRole.learner
    )),
):
    """List all participants in a classroom (instructor/admin only)."""
    classroom = _get_tenant_classroom(db, classroom_id, current_user.tenant_id)
    return (
        db.query(models.Participant)
        .filter(models.Participant.classroom_id == classroom_id)
        .all()
    )


# ─── WebSocket — real-time classroom events + chat ────────────────────────────

@router.websocket("/{classroom_id}/ws")
async def classroom_websocket(
    classroom_id: str,
    websocket: WebSocket,
    token: str = Query(..., description="JWT token for auth"),
    db: Session = Depends(get_db),
):
    """
    Real-time WebSocket for a classroom room.
    Connect: ws://localhost:8000/classrooms/{id}/ws?token=<JWT>
    Send JSON: {"message": "Hello class!"}
    """
    # Authenticate via token query param
    try:
        payload = auth_utils.decode_token(token)
        user_id = payload.get("sub")
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user:
            await websocket.close(code=4001)
            return
    except Exception:
        await websocket.close(code=4001)
        return

    # Validate classroom + tenant isolation
    classroom = db.query(models.Classroom).filter(
        models.Classroom.id == classroom_id,
        models.Classroom.tenant_id == user.tenant_id,
    ).first()
    if not classroom:
        await websocket.close(code=4004)
        return

    await manager.connect(classroom_id, websocket, user.id)
    await manager.broadcast(classroom_id, {
        "event": "user_connected",
        "classroom_id": classroom_id,
        "user_id": user.id,
        "user_name": user.full_name,
        "participants_online": len(manager.get_room(classroom_id)),
    })

    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
            except Exception:
                msg = {"message": data}

            await manager.broadcast(classroom_id, {
                "event": "chat_message",
                "classroom_id": classroom_id,
                "from_user_id": user.id,
                "from_user_name": user.full_name,
                "message": msg.get("message", ""),
                "timestamp": datetime.utcnow().isoformat(),
            })
    except WebSocketDisconnect:
        manager.disconnect(classroom_id, websocket)
        await manager.broadcast(classroom_id, {
            "event": "user_disconnected",
            "classroom_id": classroom_id,
            "user_id": user.id,
            "user_name": user.full_name,
            "participants_online": len(manager.get_room(classroom_id)),
        })


# ─── Helper ───────────────────────────────────────────────────────────────────

def _get_tenant_classroom(
    db: Session, classroom_id: str, tenant_id: str
) -> models.Classroom:
    classroom = db.query(models.Classroom).filter(
        models.Classroom.id == classroom_id,
        models.Classroom.tenant_id == tenant_id,
    ).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return classroom
