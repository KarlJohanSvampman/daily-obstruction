import re
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models import PublicationEditionProfile

router = APIRouter(prefix="/publication-editions", tags=["national editions"])

class Institution(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    url: str = Field(min_length=8, max_length=2048)
    category: str = Field(default="government", max_length=60)
    notes: str | None = Field(default=None, max_length=1000)
    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Institution URL must be an absolute HTTP(S) URL")
        return value

class Profile(BaseModel):
    country_code: str = Field(min_length=2, max_length=2)
    country_name: str = Field(min_length=2, max_length=120)
    language_code: str = Field(min_length=2, max_length=20)
    title: str = Field(min_length=2, max_length=200)
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    timezone: str = Field(default="Europe/Stockholm", min_length=3, max_length=80)
    institution_sources: list[Institution] = Field(default_factory=list, max_length=100)
    enabled: bool = True
    is_default: bool = False
    @field_validator("country_code")
    @classmethod
    def validate_country(cls, value):
        value = value.upper()
        if not re.fullmatch(r"[A-Z]{2}", value): raise ValueError("Use a two-letter country code")
        return value

def output(x):
    return {k:getattr(x,k) for k in ("id","country_code","country_name","language_code","title","slug","timezone","institution_sources","enabled","is_default","created_at","updated_at")}

def data(p):
    d=p.model_dump()
    d["institution_sources"]=[x.model_dump() for x in p.institution_sources]
    return d

def set_default(db, selected):
    for x in db.scalars(select(PublicationEditionProfile)).all(): x.is_default=(x.id==selected)

@router.get("")
def list_profiles(db:Session=Depends(get_db)):
    rows=db.scalars(select(PublicationEditionProfile).order_by(PublicationEditionProfile.is_default.desc(),PublicationEditionProfile.country_name)).all()
    return [output(x) for x in rows]

@router.get("/default")
def default_profile(db:Session=Depends(get_db)):
    x=db.scalar(select(PublicationEditionProfile).where(PublicationEditionProfile.is_default.is_(True)))
    if x is None: raise HTTPException(404,"No default national edition configured")
    return output(x)

@router.post("",status_code=status.HTTP_201_CREATED)
def create_profile(p:Profile,db:Session=Depends(get_db)):
    if db.scalar(select(PublicationEditionProfile).where(PublicationEditionProfile.slug==p.slug)): raise HTTPException(409,"URL slug already exists")
    x=PublicationEditionProfile(**data(p));db.add(x);db.flush()
    count=len(db.scalars(select(PublicationEditionProfile)).all())
    if p.is_default or count==1: set_default(db,x.id)
    db.commit();db.refresh(x);return output(x)

@router.patch("/{profile_id}")
def update_profile(profile_id:int,p:Profile,db:Session=Depends(get_db)):
    x=db.get(PublicationEditionProfile,profile_id)
    if x is None: raise HTTPException(404,"National edition not found")
    duplicate=db.scalar(select(PublicationEditionProfile).where(PublicationEditionProfile.slug==p.slug,PublicationEditionProfile.id!=profile_id))
    if duplicate: raise HTTPException(409,"URL slug already exists")
    for k,v in data(p).items(): setattr(x,k,v)
    if p.is_default: set_default(db,x.id)
    elif not x.enabled and x.is_default: set_default(db,None)
    db.commit();db.refresh(x);return output(x)

@router.delete("/{profile_id}",status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(profile_id:int,db:Session=Depends(get_db)):
    x=db.get(PublicationEditionProfile,profile_id)
    if x is None: raise HTTPException(404,"National edition not found")
    was_default=x.is_default;db.delete(x);db.flush()
    remaining=db.scalars(select(PublicationEditionProfile).order_by(PublicationEditionProfile.id)).all()
    if was_default and remaining: remaining[0].is_default=True
    db.commit()
