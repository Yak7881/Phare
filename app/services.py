import json, httpx
from .schemas import RapportCreate, KPIs

BENCHMARKS = {
    "commerce":     {"label": "Commerce de détail",       "mb": 0.32, "ebe": 0.04, "bfr": 22000, "treso_min": 5000},
    "services":     {"label": "Services aux entreprises", "mb": 0.58, "ebe": 0.12, "bfr": 8000,  "treso_min": 8000},
    "artisanat":    {"label": "Artisanat / BTP",          "mb": 0.42, "ebe": 0.08, "bfr": 12000, "treso_min": 6000},
    "restauration": {"label": "Restauration / HCR",       "mb": 0.68, "ebe": 0.09, "bfr": 5000,  "treso_min": 4000},
    "industrie":    {"label": "Industrie / Production",   "mb": 0.38, "ebe": 0.07, "bfr": 35000, "treso_min": 10000},
}


def calculate_kpis(data: RapportCreate) -> KPIs:
    ca   = data.ca
    mb   = ca - data.achats
    mb_pct = mb / ca if ca else 0
    ebe  = mb - data.chg_ext - data.personnel - data.impots
    ebe_pct = ebe / ca if ca else 0
    re   = ebe - data.dotations
    re_pct  = re / ca if ca else 0
    bfr  = data.creances - (data.dettes_fourn + data.dettes_soc)
    return KPIs(
        ca=ca, mb=mb, mb_pct=mb_pct,
        ebe=ebe, ebe_pct=ebe_pct,
        re=re,  re_pct=re_pct,
        tresorerie=data.tresorerie, bfr=bfr
    )


async def generate_analyse(kpis: KPIs, secteur: str, client_nom: str,
                           periode: str, api_key: str) -> dict:
    bench = BENCHMARKS.get(secteur, BENCHMARKS["services"])

    def fp(n, d=1): return f"{n*100:.{d}f}%"
    def fe(n):      return f"{n:,.0f} €".replace(",", " ")

    prompt = f"""Tu es un contrôleur de gestion senior spécialisé dans les TPE françaises (service PHARE).
Tu rédiges des analyses financières claires, concises et actionnables pour des dirigeants non-financiers.

DONNÉES CLIENT :
- Client : {client_nom}
- Période : {periode}
- Secteur : {bench['label']}
- CA : {fe(kpis.ca)}
- Marge brute : {fe(kpis.mb)} ({fp(kpis.mb_pct)}) — médiane sectorielle : {fp(bench['mb'])}
- EBE : {fe(kpis.ebe)} ({fp(kpis.ebe_pct)}) — médiane sectorielle : {fp(bench['ebe'])}
- Résultat exploitation : {fe(kpis.re)} ({fp(kpis.re_pct)})
- Trésorerie nette : {fe(kpis.tresorerie)}
- BFR : {fe(kpis.bfr)} — médiane sectorielle : {fe(bench['bfr'])}

RÈGLES ABSOLUES :
- Chiffre précis dans CHAQUE point fort et vigilance
- Comparer SYSTÉMATIQUEMENT aux benchmarks quand disponibles
- Recommandations à l'impératif, liées à un chiffre
- Maximum 800 mots
- Ne jamais inventer de données absentes

RÉPONDS UNIQUEMENT EN JSON valide (pas de markdown) :
{{
  "resume": "3 phrases exactes",
  "points_forts": [{{"titre":"...","texte":"..."}},{{"titre":"...","texte":"..."}},{{"titre":"...","texte":"..."}}],
  "vigilances": [{{"titre":"...","texte":"..."}},{{"titre":"...","texte":"..."}}],
  "recommandations": [{{"texte":"..."}},{{"texte":"..."}},{{"texte":"..."}}],
  "conclusion": "1 phrase motivante"
}}"""

    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-6",
                "max_tokens": 1800,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
    resp.raise_for_status()
    raw = resp.json()["content"][0]["text"]
    raw = raw.replace("```json", "").replace("```", "").strip()
    return json.loads(raw)


def generate_analyse_local(kpis: KPIs, secteur: str, client_nom: str) -> dict:
    """Fallback sans clé API."""
    bench = BENCHMARKS.get(secteur, BENCHMARKS["services"])
    def fp(n): return f"{n*100:.1f}%"
    def fe(n): return f"{n:,.0f} €".replace(",", " ")

    mb_ok   = kpis.mb_pct  >= bench["mb"]
    ebe_ok  = kpis.ebe_pct >= bench["ebe"]
    bfr_ok  = kpis.bfr     <= bench["bfr"]
    treso_ok= kpis.tresorerie >= 0

    return {
        "resume": (
            f"Ce mois, {client_nom} réalise un CA de {fe(kpis.ca)} avec une marge brute "
            f"de {fp(kpis.mb_pct)} ({'au-dessus' if mb_ok else 'en dessous'} de la "
            f"médiane sectorielle {fp(bench['mb'])}). "
            f"L'EBE ressort à {fe(kpis.ebe)} ({fp(kpis.ebe_pct)} du CA). "
            f"La trésorerie nette est {'positive' if treso_ok else 'négative'} à {fe(kpis.tresorerie)}."
        ),
        "points_forts": [
            {"titre": f"Marge brute : {fp(kpis.mb_pct)}",
             "texte": f"La marge brute de {fe(kpis.mb)} est {'supérieure' if mb_ok else 'inférieure'} "
                      f"à la médiane sectorielle de {fp(bench['mb'])}."},
            {"titre": f"EBE : {fe(kpis.ebe)}",
             "texte": f"L'EBE ({fp(kpis.ebe_pct)} du CA) est {'au-dessus' if ebe_ok else 'en dessous'} "
                      f"de la médiane de {fp(bench['ebe'])}."},
            {"titre": f"Résultat exploitation : {fe(kpis.re)}",
             "texte": f"Le résultat est {'positif' if kpis.re >= 0 else 'négatif'} "
                      f"à {fp(kpis.re_pct)} du CA."},
        ],
        "vigilances": [
            {"titre": f"BFR : {fe(kpis.bfr)}",
             "texte": f"Le BFR est {'dans la norme' if bfr_ok else 'supérieur à la médiane'} "
                      f"sectorielle de {fe(bench['bfr'])}. "
                      + ("" if bfr_ok else "Relancez les créances clients sous 7 jours.")},
            {"titre": f"Trésorerie : {fe(kpis.tresorerie)}",
             "texte": f"La trésorerie {'sécurise' if treso_ok else 'fragilise'} "
                      f"les opérations courantes. Minimum sain recommandé : {fe(bench['treso_min'])}."},
        ],
        "recommandations": [
            {"texte": f"Relancez les clients dont les créances dépassent 30 jours pour réduire le BFR de {fe(kpis.bfr)}."},
            {"texte": f"Auditez les charges externes ce mois — identifiez les postes non essentiels à renégocier."},
            {"texte": f"Établissez un suivi hebdomadaire trésorerie/encaissements pour anticiper les tensions à 30 jours."},
        ],
        "conclusion": (
            f"Votre activité présente des bases {'solides' if kpis.re >= 0 and treso_ok else 'à consolider'} — "
            f"continuez à piloter vos indicateurs chaque mois pour ancrer vos décisions dans les chiffres."
        ),
    }
