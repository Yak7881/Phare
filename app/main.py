from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
import json, csv, io, os

from .database import init_db, get_db, Client, Rapport
from .schemas  import ClientCreate, ClientOut, RapportCreate, RapportOut, RapportFull
from .services import calculate_kpis, generate_analyse, generate_analyse_local, BENCHMARKS

app = FastAPI(title="PHARE API", version="1.0.0", description="Reporting financier automatisé TPE")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    init_db()


# ─────────────────────────────────────────
# FRONTEND
# ─────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
def root():
    path = os.path.join(os.path.dirname(__file__), "..", "static", "index.html")
    with open(path) as f:
        return f.read()


# ─────────────────────────────────────────
# CLIENTS
# ─────────────────────────────────────────
@app.get("/api/clients", response_model=List[ClientOut])
def list_clients(db: Session = Depends(get_db)):
    return db.query(Client).filter(Client.actif == 1).order_by(Client.nom).all()


@app.post("/api/clients", response_model=ClientOut, status_code=201)
def create_client(data: ClientCreate, db: Session = Depends(get_db)):
    client = Client(**data.model_dump())
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


@app.get("/api/clients/{client_id}", response_model=ClientOut)
def get_client(client_id: int, db: Session = Depends(get_db)):
    c = db.query(Client).filter(Client.id == client_id).first()
    if not c:
        raise HTTPException(404, "Client introuvable")
    return c


@app.delete("/api/clients/{client_id}", status_code=204)
def delete_client(client_id: int, db: Session = Depends(get_db)):
    c = db.query(Client).filter(Client.id == client_id).first()
    if not c:
        raise HTTPException(404, "Client introuvable")
    c.actif = 0
    db.commit()


# ─────────────────────────────────────────
# RAPPORTS
# ─────────────────────────────────────────
@app.get("/api/rapports", response_model=List[RapportFull])
def list_rapports(client_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Rapport)
    if client_id:
        q = q.filter(Rapport.client_id == client_id)
    return q.order_by(Rapport.created_at.desc()).limit(100).all()


@app.get("/api/rapports/{rapport_id}", response_model=RapportFull)
def get_rapport(rapport_id: int, db: Session = Depends(get_db)):
    r = db.query(Rapport).filter(Rapport.id == rapport_id).first()
    if not r:
        raise HTTPException(404, "Rapport introuvable")
    return r


@app.post("/api/rapports", response_model=RapportOut, status_code=201)
async def create_rapport(data: RapportCreate, db: Session = Depends(get_db)):
    # Vérifier le client
    client = db.query(Client).filter(Client.id == data.client_id).first()
    if not client:
        raise HTTPException(404, "Client introuvable")

    # Calculer les KPIs
    kpis = calculate_kpis(data)

    # Générer l'analyse
    ia_used = 0
    analyse = None
    if data.api_key and data.api_key.startswith("sk-ant"):
        try:
            analyse = await generate_analyse(
                kpis, client.secteur, client.nom,
                data.periode, data.api_key
            )
            ia_used = 1
        except Exception as e:
            # Fallback local si l'API échoue
            analyse = generate_analyse_local(kpis, client.secteur, client.nom)
    else:
        analyse = generate_analyse_local(kpis, client.secteur, client.nom)

    # Supprimer l'éventuel rapport existant pour la même période
    existing = db.query(Rapport).filter(
        Rapport.client_id == data.client_id,
        Rapport.periode   == data.periode
    ).first()
    if existing:
        db.delete(existing)
        db.commit()

    # Sauvegarder en base
    rapport = Rapport(
        client_id   = data.client_id,
        periode     = data.periode,
        ca          = data.ca,
        achats      = data.achats,
        chg_ext     = data.chg_ext,
        personnel   = data.personnel,
        impots      = data.impots,
        dotations   = data.dotations,
        tresorerie  = data.tresorerie,
        creances    = data.creances,
        dettes_fourn= data.dettes_fourn,
        dettes_soc  = data.dettes_soc,
        mb          = kpis.mb,
        mb_pct      = kpis.mb_pct,
        ebe         = kpis.ebe,
        ebe_pct     = kpis.ebe_pct,
        re          = kpis.re,
        re_pct      = kpis.re_pct,
        bfr         = kpis.bfr,
        analyse_json= json.dumps(analyse, ensure_ascii=False),
        ia_used     = ia_used,
    )
    db.add(rapport)
    db.commit()
    db.refresh(rapport)
    return rapport


@app.delete("/api/rapports/{rapport_id}", status_code=204)
def delete_rapport(rapport_id: int, db: Session = Depends(get_db)):
    r = db.query(Rapport).filter(Rapport.id == rapport_id).first()
    if not r:
        raise HTTPException(404, "Rapport introuvable")
    db.delete(r)
    db.commit()


# ─────────────────────────────────────────
# IMPORT CSV
# ─────────────────────────────────────────
@app.post("/api/parse-csv")
async def parse_csv(file: UploadFile = File(...)):
    """Parse un fichier CSV/TXT de balance et retourne les totaux PCG."""
    content = await file.read()
    try:
        text = content.decode("windows-1252")
    except Exception:
        text = content.decode("utf-8", errors="replace")

    sums = dict(ca=0, achats=0, chg_ext=0, personnel=0, impots=0,
                dotations=0, tresorerie=0, creances=0, dettes_fourn=0, dettes_soc=0)
    rows_parsed = 0
    preview = []

    lines = text.splitlines()
    for line in lines:
        cols = [c.strip().strip('"') for c in line.replace(";", ",").split(",")]
        if len(cols) < 3:
            continue
        compte = cols[0].replace(" ", "").replace(".", "")
        if not compte[:2].isdigit():
            continue

        def to_float(s):
            try:
                return abs(float(s.replace(" ", "").replace(",", ".").replace("\xa0", "")))
            except Exception:
                return 0.0

        debit  = to_float(cols[2]) if len(cols) > 2 else 0
        credit = to_float(cols[3]) if len(cols) > 3 else 0
        solde  = credit - debit
        c2 = compte[:2]
        c3 = compte[:3]

        if c2 == "70":   sums["ca"]          += credit or abs(solde)
        elif c2 == "60": sums["achats"]       += debit  or abs(solde)
        elif c2 in ("61","62"): sums["chg_ext"]    += debit or abs(solde)
        elif c2 == "64": sums["personnel"]    += debit  or abs(solde)
        elif c2 == "63": sums["impots"]       += debit  or abs(solde)
        elif c2 == "68": sums["dotations"]    += debit  or abs(solde)
        elif c3 == "512" or c2 == "53": sums["tresorerie"] += solde
        elif c2 == "41": sums["creances"]     += debit  or abs(solde)
        elif c2 == "40": sums["dettes_fourn"] += credit or abs(solde)
        elif c2 in ("43","44"): sums["dettes_soc"] += credit or abs(solde)

        rows_parsed += 1
        if len(preview) < 30:
            preview.append({"compte": compte, "libelle": cols[1] if len(cols) > 1 else "",
                             "debit": round(debit, 2), "credit": round(credit, 2)})

    if rows_parsed == 0:
        raise HTTPException(400, "Aucun poste PCG détecté. Vérifiez le format du fichier.")

    return {
        "rows_parsed": rows_parsed,
        "sums": {k: round(v, 2) for k, v in sums.items()},
        "preview": preview,
    }


# ─────────────────────────────────────────
# BENCHMARKS
# ─────────────────────────────────────────
@app.get("/api/benchmarks")
def get_benchmarks():
    return BENCHMARKS
