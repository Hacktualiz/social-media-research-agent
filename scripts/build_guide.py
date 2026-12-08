"""Generate the French Word deployment guide: docs/SMRA_Guide_Deploiement.docx.

Run:  PYTHONPATH=. .venv/Scripts/python scripts/build_guide.py
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "SMRA_Guide_Deploiement.docx"

ACCENT = RGBColor(0x3B, 0x5B, 0xDB)
MUTED = RGBColor(0x66, 0x6F, 0x88)


def h(doc: Document, text: str, level: int = 1) -> None:
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        run.font.color.rgb = ACCENT


def code(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(9.5)


def bullet(doc: Document, text: str) -> None:
    doc.add_paragraph(text, style="List Bullet")


def build() -> Path:
    doc = Document()

    title = doc.add_heading("Social Media Research Agent (SMRA)", level=0)
    for run in title.runs:
        run.font.color.rgb = ACCENT
    sub = doc.add_paragraph("Guide de déploiement — HACKTUALIZ · AGENT Z — Saison 5")
    sub.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for run in sub.runs:
        run.font.color.rgb = MUTED

    doc.add_paragraph(
        "Ce guide décrit l'installation, la configuration et la mise en production de l'agent "
        "de recherche sur les réseaux sociaux : portail demandeur, console opérateur, base de "
        "données et profil Hermes."
    )

    h(doc, "1. Prérequis", 1)
    for item in [
        "Python 3.11+ (uv recommandé pour l'environnement virtuel).",
        "Un accès au dépôt Git du projet.",
        "Optionnel : un projet Supabase (persistance production) et un VPS Contabo.",
    ]:
        bullet(doc, item)

    h(doc, "2. Installation locale", 1)
    code(doc, "cd social-media-research-agent")
    code(doc, "uv venv --python 3.11")
    code(doc, "uv pip install -r requirements.txt")
    code(doc, "cp .env.example .env")
    doc.add_paragraph(
        "Par défaut RESEARCH_PROVIDER=mock : tout le pipeline s'exécute hors-ligne sur un corpus "
        "de démonstration, sans aucun identifiant."
    )

    h(doc, "3. Lancer une mission (CLI)", 1)
    code(
        doc,
        'PYTHONPATH=. .venv/Scripts/python -m smra.cli research "vibe coding" \\\n'
        "  -p linkedin,tiktok,youtube,reddit,x,facebook",
    )
    doc.add_paragraph("Les livrables sont écrits dans research_missions/<mission_id>/.")

    h(doc, "4. Portails web", 1)
    code(
        doc,
        'OPERATOR_KEYS="un-secret-de-16-caracteres-min" PYTHONPATH=. \\\n'
        "  .venv/Scripts/python -m smra.cli ui --port 8000",
    )
    bullet(doc, "Portail demandeur : http://127.0.0.1:8000")
    bullet(doc, "Console opérateur : http://127.0.0.1:8000/admin (clé opérateur requise)")

    h(doc, "5. Tests", 1)
    code(doc, "PYTHONPATH=. .venv/Scripts/python -m pytest -q")
    doc.add_paragraph("54 tests offline couvrent guardrails, qualité, analyse, pipeline, API et persistance.")

    h(doc, "6. Configuration production (.env)", 1)
    code(doc, "APP_ENV=production")
    code(doc, "HOST=0.0.0.0")
    code(doc, "PORT=8000")
    code(doc, "RESEARCH_PROVIDER=live")
    code(doc, "OPERATOR_KEYS=<secret-fort-32-caracteres>")
    code(doc, "SUPABASE_URL=https://<projet>.supabase.co")
    code(doc, "SUPABASE_SERVICE_ROLE_KEY=<service-role>")
    code(doc, "WORKSPACE_DIR=/var/lib/smra/research_missions")
    doc.add_paragraph(
        "En production, le service refuse de démarrer si OPERATOR_KEYS est absent ou trop court, "
        "ou si RESEARCH_PROVIDER=live sans Supabase (échec au démarrage, pas à la première requête)."
    )

    h(doc, "7. Déploiement VPS Contabo (systemd)", 1)
    code(
        doc,
        "[Unit]\nDescription=Social Media Research Agent\nAfter=network.target\n\n"
        "[Service]\nWorkingDirectory=/opt/social-media-research-agent\n"
        "EnvironmentFile=/opt/social-media-research-agent/.env\n"
        "ExecStart=/opt/social-media-research-agent/.venv/bin/uvicorn smra.api:app "
        "--host 0.0.0.0 --port 8000\nRestart=always\n\n[Install]\nWantedBy=multi-user.target",
    )
    code(doc, "sudo systemctl daemon-reload && sudo systemctl enable --now smra")

    h(doc, "8. Base de données Supabase", 1)
    code(doc, "psql \"$DATABASE_URL\" -f supabase/migrations/20261208000001_init_schema.sql")
    code(doc, "INSERT INTO public.operators (email) VALUES ('votre-email@exemple.com');")

    h(doc, "9. Profil Hermes + SOUL", 1)
    code(doc, "hermes profile create smra --no-alias --description \"Social Media Research Agent\"")
    code(doc, 'cp SOUL.md "$LOCALAPPDATA/hermes/profiles/smra/SOUL.md"')
    code(doc, "hermes profile show smra   # doit afficher : SOUL.md: exists")

    h(doc, "10. Vérification", 1)
    code(doc, "curl -s http://<hote>:8000/api/config")
    code(
        doc,
        "curl -s -X POST http://<hote>:8000/api/missions -H 'Content-Type: application/json' \\\n"
        "  -d '{\"subject\":\"vibe coding\",\"platforms\":[\"linkedin\",\"reddit\"]}'",
    )

    h(doc, "Garanties de sécurité", 1)
    for item in [
        "Aucune donnée inventée : chaque enregistrement porte sa provenance.",
        "Contenu externe traité comme donnée : injections neutralisées et signalées.",
        "Moindre privilège : READ + écriture espace de travail ; DELETE/DEPLOY/SEND refusés en code.",
        "Clé opérateur comparée en temps constant ; jetons demandeur opaques.",
        "Exports CSV protégés contre l'injection de formules.",
    ]:
        bullet(doc, item)

    h(doc, "Statuts de mission", 1)
    doc.add_paragraph(
        "SUCCESS · PARTIAL · WAITING_FOR_HUMAN · BLOCKED · FAILED · CANCELLED — une mission n'est "
        "jamais déclarée SUCCESS si une exigence obligatoire reste insatisfaite."
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    return OUT


if __name__ == "__main__":
    path = build()
    print(f"Guide written: {path} ({path.stat().st_size} bytes)")
