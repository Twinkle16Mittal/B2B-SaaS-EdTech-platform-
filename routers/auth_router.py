from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from database import get_db
import models
import schemas
import auth as auth_utils

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=schemas.UserResponse, status_code=201)
def register(payload: schemas.UserRegister, db: Session = Depends(get_db)):
    """Register a new user under a specific tenant."""
    # Validate tenant
    tenant = db.query(models.Tenant).filter(
        models.Tenant.id == payload.tenant_id,
        models.Tenant.is_active == True,
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found or inactive")

    # Check duplicate email within tenant
    existing = db.query(models.User).filter(
        models.User.email == payload.email,
        models.User.tenant_id == payload.tenant_id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered in this tenant")

    user = models.User(
        tenant_id=payload.tenant_id,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=auth_utils.hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=schemas.TokenResponse)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    """Login with email + password + tenant_id. Returns JWT."""
    user = db.query(models.User).filter(
        models.User.email == payload.email,
        models.User.tenant_id == payload.tenant_id,
        models.User.is_active == True,
    ).first()

    if not user or not auth_utils.verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    token = auth_utils.create_access_token(data={
        "sub": user.id,
        "tenant_id": user.tenant_id,
        "role": user.role.value,
    })
    return schemas.TokenResponse(access_token=token, user=schemas.UserResponse.model_validate(user))


@router.get("/me", response_model=schemas.UserResponse)
def me(current_user: models.User = Depends(auth_utils.get_current_user)):
    """Get currently authenticated user info."""
    return current_user
