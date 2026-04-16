# PHARE — Reporting Financier TPE

Application complète de reporting financier automatisé avec **backend Python/FastAPI** et **base de données SQLite**.

---

## Stack technique

| Couche      | Techno                        |
|-------------|-------------------------------|
| Backend     | Python 3.11 + FastAPI         |
| Base de données | SQLite (via SQLAlchemy)   |
| IA          | Claude API (Anthropic)        |
| Frontend    | HTML/CSS/JS vanilla           |
| Serveur     | Uvicorn (ASGI)                |

---

## Structure du projet

```
PHARE-Backend/
├── run.py                  # Point d'entrée — lance le serveur
├── requirements.txt        # Dépendances Python
├── phare.db                # Base SQLite (créée au 1er lancement)
├── app/
│   ├── __init__.py
│   ├── main.py             # Routes FastAPI (API REST)
│   ├── database.py         # Modèles SQLAlchemy (Client, Rapport)
│   ├── schemas.py          # Schémas Pydantic (validation)
│   └── services.py         # Calcul KPIs + appel Claude API
└── static/
    └── index.html          # Frontend servi par FastAPI
```

---

## Installation & lancement

```bash
# 1. Créer un environnement virtuel
python -m venv venv
source venv/bin/activate      # Linux/Mac
venv\Scripts\activate         # Windows

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Lancer le serveur
python run.py
```

Ouvrir le navigateur sur **http://localhost:8000**

---

## API REST

| Méthode | Route                    | Description                              |
|---------|--------------------------|------------------------------------------|
| GET     | /                        | Interface web                            |
| GET     | /api/clients             | Liste tous les clients actifs            |
| POST    | /api/clients             | Créer un client                          |
| GET     | /api/clients/{id}        | Récupérer un client                      |
| DELETE  | /api/clients/{id}        | Archiver un client                       |
| GET     | /api/rapports            | Liste des rapports (filtre ?client_id=X) |
| POST    | /api/rapports            | Créer un rapport (calcule KPIs + IA)     |
| GET     | /api/rapports/{id}       | Récupérer un rapport complet             |
| DELETE  | /api/rapports/{id}       | Supprimer un rapport                     |
| POST    | /api/parse-csv           | Parser un fichier CSV balance            |
| GET     | /api/benchmarks          | Benchmarks sectoriels INSEE/Banque de France |

Documentation interactive : **http://localhost:8000/docs**

---

## Base de données

Deux tables SQLite :

**clients**
- id, nom, secteur, email, offre (starter/business/premium), actif, created_at

**rapports**
- id, client_id (FK), periode (YYYY-MM)
- Données brutes PCG : ca, achats, chg_ext, personnel, impots, dotations, tresorerie, creances, dettes_fourn, dettes_soc
- KPIs calculés : mb, mb_pct, ebe, ebe_pct, re, re_pct, bfr
- Analyse IA : analyse_json (JSON complet), ia_used
- created_at

---

## Clé API Anthropic

Sans clé : analyse locale générée automatiquement (règles codées).
Avec clé : appel réel à Claude (claude-sonnet-4-6), analyse narrative personnalisée avec benchmarks sectoriels.

Entrez votre clé `sk-ant-...` dans la sidebar de l'interface.

---

## Fonctionnalités

- **Import CSV** — parsing automatique des colonnes PCG (Sage, EBP, Pennylane, QuickBooks)
- **Calcul des 5 KPIs** — marge brute, EBE, résultat d'exploitation, trésorerie nette, BFR
- **Benchmarks sectoriels** — sources INSEE ESANE & Banque de France FIBEN (5 secteurs)
- **Analyse narrative IA** — Claude API avec prompt structuré (résumé, points forts, vigilances, 3 recommandations)
- **Rapport PDF** — rapport complet imprimable, mention légale incluse
- **Gestion multi-clients** — chaque client a son historique complet en base
- **Historique** — tous les rapports stockés, consultables et supprimables

---

## Mention légale

Ces analyses constituent une aide à la décision de pilotage de gestion et ne se substituent en aucun cas aux missions légales de l'expert-comptable (Ordonnance du 19 septembre 1945).
