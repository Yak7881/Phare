from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime

DATABASE_URL = "sqlite:///./phare.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Client(Base):
    __tablename__ = "clients"

    id         = Column(Integer, primary_key=True, index=True)
    nom        = Column(String(100), nullable=False)
    secteur    = Column(String(50), nullable=False)
    email      = Column(String(100))
    offre      = Column(String(20), default="starter")   # starter / business / premium
    actif      = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)

    rapports   = relationship("Rapport", back_populates="client", cascade="all, delete")


class Rapport(Base):
    __tablename__ = "rapports"

    id          = Column(Integer, primary_key=True, index=True)
    client_id   = Column(Integer, ForeignKey("clients.id"), nullable=False)
    periode     = Column(String(7), nullable=False)   # YYYY-MM

    # Données brutes PCG
    ca          = Column(Float, default=0)
    achats      = Column(Float, default=0)
    chg_ext     = Column(Float, default=0)
    personnel   = Column(Float, default=0)
    impots      = Column(Float, default=0)
    dotations   = Column(Float, default=0)
    tresorerie  = Column(Float, default=0)
    creances    = Column(Float, default=0)
    dettes_fourn= Column(Float, default=0)
    dettes_soc  = Column(Float, default=0)

    # KPIs calculés
    mb          = Column(Float)
    mb_pct      = Column(Float)
    ebe         = Column(Float)
    ebe_pct     = Column(Float)
    re          = Column(Float)
    re_pct      = Column(Float)
    bfr         = Column(Float)

    # Analyse IA
    analyse_json = Column(Text)       # JSON complet retourné par Claude
    ia_used      = Column(Integer, default=0)

    created_at   = Column(DateTime, default=datetime.utcnow)

    client = relationship("Client", back_populates="rapports")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
