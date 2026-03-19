from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from database import get_db
import models
import schemas

router = APIRouter(prefix="/tenants", tags=["Tenants"])


@router.post("", response_model=schemas.TenantResponse, status_code=201)
def create_tenant(payload: schemas.TenantCreate, db: Session = Depends(get_db)):
    """Create a new tenant (corporate account)."""
    existing = db.query(models.Tenant).filter(
        (models.Tenant.name == payload.name) | (models.Tenant.subdomain == payload.subdomain)
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tenant name or subdomain already exists",
        )
    tenant = models.Tenant(name=payload.name, subdomain=payload.subdomain)
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return tenant


@router.get("", response_model=list[schemas.TenantResponse])
def list_tenants(db: Session = Depends(get_db)):
    """List all active tenants."""
    return db.query(models.Tenant).filter(models.Tenant.is_active == True).all()


@router.get("/{tenant_id}", response_model=schemas.TenantResponse)
def get_tenant(tenant_id: str, db: Session = Depends(get_db)):
    tenant = db.query(models.Tenant).filter(models.Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenant
