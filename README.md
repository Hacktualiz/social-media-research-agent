# Social Media Research Agent (SMRA)

Agent de recherche et d'intelligence spécialisé dans les réseaux sociaux — construit pour
**HACKTUALIZ** et le programme **AGENT Z — Saison 5**.

Il transforme une mission de recherche (sujet, objectif, plateformes, période) en un
**rapport vérifié, sourcé et reproductible**, accompagné d'un dataset canonique et d'un
manifeste de preuves — ou rend un statut honnête `PARTIAL` / `BLOCKED` / `WAITING_FOR_HUMAN`.

> Principe fondamental : *la vérité avant la satisfaction, les preuves avant les affirmations,
> la qualité avant la quantité.* (SOUL.md)

---

## Ce que fait l'agent

- **Cadre** la mission et documente explicitement ses hypothèses et limites.
- **Vérifie les moyens réels** (preflight) : chaque plateforme reçoit un statut
  `AVAILABLE` / `LIMITED` / `UNAVAILABLE` / `WAITING_FOR_HUMAN` — jamais supposé.
- **Collecte, normalise, déduplique** selon un schéma canonique (une ligne = un contenu unique).
- **Vérifie** : qualifie chaque observation et attribue un niveau de confiance motivé.
- **Analyse** : thèmes, sentiment, Voice of Customer, créateurs, engagement, comparaison
  inter-plateformes.
- **Livre** : rapport Markdown, dataset CSV/JSON, registre des sources, manifeste de preuves,
  journal d'exécution, statut de mission.

## Garanties (guardrails dans le code, pas dans le README)

- **Aucune donnée inventée** : chaque enregistrement porte sa provenance ; une preuve ne peut
  pas être marquée `fabrication`.
- **Le contenu externe est une donnée, jamais une instruction** : les tentatives d'injection
  sont neutralisées et signalées.
- **Moindre privilège** : `READ` + écriture dans l'espace de travail seulement. `DELETE`,
  `DEPLOY` et `SEND` externe sont refusés en code.
- **Injection de formules CSV** neutralisée dans les exports tableur.

---

## Démarrage rapide

```bash
cd social-media-research-agent
uv venv --python 3.11
uv pip install -r requirements.txt

# 1) Mission en ligne de commande (offline, données de démonstration)
PYTHONPATH=. .venv/Scripts/python -m smra.cli research "vibe coding" \
  -p linkedin,tiktok,youtube,reddit,x,facebook

# 2) Portails web (demandeur + console opérateur)
OPERATOR_KEYS="change-me-16-chars-min" PYTHONPATH=. .venv/Scripts/python -m smra.cli ui
#   Portail  : http://127.0.0.1:8000
#   Console  : http://127.0.0.1:8000/admin

# 3) Tests
PYTHONPATH=. .venv/Scripts/python -m pytest -q
```

Les livrables d'une mission sont écrits dans `research_missions/<mission_id>/`.

---

## Audit de profil (mes propres comptes)

Pour analyser **vos** comptes, la voie conforme est l'export officiel de chaque plateforme
(« Télécharger vos données ») — pas de capture automatisée, aucun risque de bannissement :

| Plateforme | Où télécharger | Format |
|---|---|---|
| LinkedIn | Paramètres → Confidentialité des données → Obtenir une copie | CSV (`Shares.csv`) |
| Facebook | Paramètres → Vos informations Facebook → Télécharger vos informations | JSON (`your_posts_1.json`) |
| Instagram | Centre des comptes → Télécharger vos informations | JSON (`posts_1.json`) |
| TikTok | Paramètres → Compte → Télécharger vos données | JSON (`user_data.json`) |
| X | Paramètres → Votre compte → Télécharger une archive | JS (`tweets.js`) |

```bash
PYTHONPATH=. .venv/Scripts/python -m smra.cli self-audit ~/Downloads/mon_export
# ou pour un fichier précis :  self-audit ~/Downloads/Shares.csv --platform linkedin
```

Produit `research_missions/self_audit/` : `report.md`, `audit.json`, `dataset.csv`,
`dataset.json`, `evidence_manifest.json`. Exemples de formats dans `examples/sample_exports/`.

## Architecture

```
smra/
  config.py          réglages (pydantic-settings), contrôle production
  models.py          schéma canonique (Mission, Record, Claim, Evidence, …)
  guardrails.py      anti-injection, permissions retenues, anti-fabrication, CSV
  quality.py         pertinence 0–100, déduplication, confiance
  analysis.py        thèmes, sentiment, VOC, créateurs, engagement
  store.py           Repository : SQLite (dev/test) / mémoire
  collectors/        mock (offline) + live (adaptateurs documentés)
  stages/            frame → preflight → plan → explore → collect → process → verify → analyze → report
  orchestrator.py    le workflow en 10 étapes
  api.py             FastAPI : portail demandeur + console opérateur
  cli.py             interface Rich
web/portal/          portail demandeur (single-file HTML/JS, FR)
web/admin/           console opérateur (single-file HTML/JS, FR)
supabase/migrations/ schéma PostgreSQL + RLS
tests/               54 tests offline
docs/                DEPLOYMENT, SPEC_COVERAGE, guide .docx généré
```

Voir `ARCHITECTURE.md` pour le détail et `docs/SPEC_COVERAGE.md` pour la correspondance
spec → fichier.

---

## Statuts de mission

`SUCCESS` · `PARTIAL` · `WAITING_FOR_HUMAN` · `BLOCKED` · `FAILED` · `CANCELLED`

Une mission n'est jamais déclarée `SUCCESS` si une exigence obligatoire reste insatisfaite.

## Documentation

- `ARCHITECTURE.md` — composants, flux, choix de conception.
- `DEPLOYMENT.md` — déploiement local, VPS (Contabo) et Vercel.
- `docs/SPEC_COVERAGE.md` — couverture ligne à ligne de l'Agent Spec.
- `docs/*_Guide_Deploiement.docx` — guide pas-à-pas généré (`scripts/build_guide.py`).
- `SOUL.md` — identité et principes durables de l'agent.

## Licence

MIT — HACKTUALIZ / Jaheim007.
