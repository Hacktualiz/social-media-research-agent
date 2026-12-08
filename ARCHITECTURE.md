# Architecture — Social Media Research Agent

## Vue d'ensemble

```
        Portail demandeur (web/portal)          Console opérateur (web/admin)
                 │  POST /api/missions                   │  X-Operator-Key
                 ▼                                        ▼
        ┌───────────────────────── FastAPI (smra/api.py) ─────────────────────────┐
        │  POST /api/missions   GET /api/missions   GET /api/missions/{id}        │
        │  GET  …/report        GET …/dataset.csv   GET /api/audit   WS …/events  │
        └───────────────┬─────────────────────────────────────────────────────────┘
                        ▼
        ┌────────────── ResearchOrchestrator (10 étapes) ───────────────┐
        │ frame → preflight → plan → explore → collect → process        │
        │        → verify → analyze → report → store & deliver          │
        └───────┬──────────────────────────────┬───────────────────────┘
                ▼                              ▼
        Collector (mock | live)         Repository (SQLite | mémoire)
                │                              │
        fixtures / API plateformes      research_missions/<id>/  (livrables)
```

## Doctrine de conception

1. **Cœur déterministe, modèle aux bords.** Pertinence, déduplication, sentiment,
   vérification, scores créateurs et formules d'engagement sont **règlent-à-base** et
   reproductibles. Un LLM ne calcule jamais un chiffre présenté comme un fait ; il ne peut au
   plus que reformuler un texte déjà calculé. C'est ce qui rend le rapport auditable et testable
   sans clé d'API.

2. **Provider abstrait avec un défaut offline.** `RESEARCH_PROVIDER=mock` exécute tout le
   pipeline sans aucun identifiant, sur un corpus de fixtures déterministe. `live` documente les
   méthodes d'accès autorisées et rend `WAITING_FOR_HUMAN` en l'absence d'identifiants —
   il ne fabrique jamais de résultat.

3. **Un Repository, deux backends.** `SQLiteRepository` (dev/test) et le schéma Supabase
   (production) exposent le même contrat ; toutes les écritures passent par lui, donc l'audit
   vit à un seul endroit.

4. **Le contenu externe est une donnée.** `guardrails.sanitize_external_text` neutralise et
   signale toute instruction glissée dans un contenu collecté (défense prompt-injection).

5. **Le statut reflète le réel.** `ResearchOrchestrator._evaluate` dérive `SUCCESS` / `PARTIAL` /
   `WAITING_FOR_HUMAN` / `BLOCKED` / `FAILED` de ce qui a effectivement été obtenu.

## Schéma canonique (`smra/models.py`)

Une ligne principale = un contenu unique. Champs non disponibles = `None` (jamais zéro par
défaut). Les analyses (pertinence, sentiment, tags) sont **séparées** des faits bruts.
Voir `docs/SPEC_COVERAGE.md` pour la correspondance avec SKILL.md §5.

## Étapes (`smra/stages/`)

| Étape | Fichier | Rôle |
|---|---|---|
| Understand | `frame.py` | Brief, hypothèses explicites, limites |
| Plan | `preflight.py` + `plan.py` | Matrice de couverture + matrice de requêtes |
| Explore | `explore.py` | Exécution bornée des requêtes |
| Collect | `collect.py` | Normalisation + sanitisation |
| Process | `process.py` | Déduplication, pertinence, sentiment |
| Verify | `verify.py` | Preuves documentaires, affirmations, confiance |
| Analyze | `analyze.py` → `analysis.py` | Thèmes, VOC, créateurs, engagement |
| Report | `report.py` | Rapport + dataset + manifeste + statut |

## Modèle de permissions (moindre privilège)

`READ`, `WRITE` (espace de travail), `NAVIGATE`, `SCREENSHOT`, `ANALYZE`, `REPORT`, `NOTIFY`,
`SCHEDULE`. Retenus et refusés en code : `DELETE`, `DEPLOY`, `SEND_EXTERNAL`.

## Sécurité

- Clé opérateur comparée en temps constant (`hmac.compare_digest`).
- Jeton d'accès demandeur opaque (`secrets.token_urlsafe`).
- RLS Supabase : `anon` refusé, opérateurs via prédicat `is_operator()`.
- CSV : cellules texte dangereuses préfixées (anti-injection de formules).
