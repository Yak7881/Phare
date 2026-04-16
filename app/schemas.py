from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


# ── CLIENTS ── 
class ClientCreate(BaseModel):
    nom:     str
    secteur: str
    email:   Optional[str] = None
    offre:   Optional[str] = "starter"

class ClientOut(BaseModel):
    id:         int
    nom:        str
    secteur:    str
    email:      Optional[str]
    offre:      str
    actif:      int
    created_at: datetime
    class Config:
        from_attributes = True


# ── RAPPORTS ──
class RapportCreate(BaseModel):
    client_id:    int
    periode:      str       # YYYY-MM
    ca:           float
    achats:       float
    chg_ext:      float
    personnel:    float
    impots:       float
    dotations:    float
    tresorerie:   float
    creances:     float
    dettes_fourn: float
    dettes_soc:   float
    api_key:      Optional[str] = None  # clé Anthropic passée depuis le front

class KPIs(BaseModel):
    ca:        float
    mb:        float
    mb_pct:    float
    ebe:       float
    ebe_pct:   float
    re:        float
    re_pct:    float
    tresorerie:float
    bfr:       float

class RapportOut(BaseModel):
    id:           int
    client_id:    int
    periode:      str
    ca:           float
    mb:           Optional[float]
    mb_pct:       Optional[float]
    ebe:          Optional[float]
    ebe_pct:      Optional[float]
    re:           Optional[float]
    re_pct:       Optional[float]
    bfr:          Optional[float]
    tresorerie:   Optional[float]
    analyse_json: Optional[str]
    ia_used:      int
    created_at:   datetime
    class Config:
        from_attributes = True

class RapportFull(RapportOut):
    client: ClientOut
