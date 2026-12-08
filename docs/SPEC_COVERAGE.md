# SPEC_COVERAGE — Social Media Research Agent

Correspondance ligne à ligne entre l'**Agent Spec (v1.0)**, le **SOUL.md** et le **SKILL.md**
fournis, et le code livré. C'est ce document qui permet de vérifier le périmètre.

## Agent Spec

| Spec | Section | Implémentation |
|---|---|---|
| §1 Nom | SMRA | `smra/__init__.py`, `README.md` |
| §2 Rôle | Analyste de recherche numérique | `SOUL.md`, `smra/orchestrator.py` |
| §3 Mission | Recherche approfondie → rapport + sources + preuves | `ResearchOrchestrator.execute` |
| §4 Objectif | Tendances, opinions, besoins, créateurs, signaux | `smra/analysis.py` |
| §5 Trigger | Instruction / planifié / actualisation | `smra/api.py`, `smra/cli.py`, `SCHEDULE` (permission) |
| §6 Contexte | Sujet, objectif, plateformes, période… | `MissionBrief` (`smra/models.py`) |
| §7 Knowledge | Sources externes + internes | `collectors/`, `ResearchRecord` |
| §8 Tools | READ/WRITE, navigateur, capture, transcription… | `smra/collectors/`, `Permission` enum |
| §9 Workflow | 10 étapes Understand→Store&Deliver | `smra/stages/*`, `orchestrator.py` |
| §10 Constraints | Pas d'invention, ToS, confidentialité, pas de contournement | `smra/guardrails.py`, `collectors/live.py` |
| §11 Permissions | READ, WRITE workspace, capture, analyse, notification, planif. | `models.Permission`, `config.py` |
| §12 Human Gate | 12 déclencheurs | `HumanGateReason`, `stages/preflight.py` |
| §13 Success Criteria | Objectif, couverture, traçabilité, preuves… | `ResearchOrchestrator._evaluate`, `stages/report.py` |
| §14 Stop Conditions | Objectif atteint, budget, restrictions, tentatives | `config.max_*`, `_evaluate` |
| §15 Failure Behavior | 6 statuts, journal d'erreurs | `MissionState`, `store.audit` |
| §16 Evidence | Visuelle, documentaire, technique, analytique, livrables | `models.Evidence`, `stages/report.py` |

## SKILL.md (procédure)

| § | Sujet | Implémentation |
|---|---|---|
| §1 | Cadrer la mission (hypothèses explicites) | `stages/frame.py` |
| §2 | Preflight : moyens réels, matrice de couverture | `stages/preflight.py`, `collectors/*.preflight` |
| §3 | Stratégie de recherche (angles, requêtes) | `stages/plan.py` |
| §4 | Recherche par réseau | `collectors/mock.py`, `collectors/live.py` |
| §5 | Schéma canonique, valeurs nulles | `models.Record` |
| §6 | Contenus multimodaux (transcription, OCR) | adaptateurs documentés (live), limites déclarées |
| §7 | Dédup, pertinence 0–100, registre d'exclusions | `quality.py`, `stages/process.py` |
| §8 | Vérification des sources, confiance qualitative | `quality.qualify_confidence`, `stages/verify.py` |
| §9 | Preuves visuelles/techniques, SHA-256 | `stages/verify.py`, `models.Evidence` |
| §10 | Analyse sociale (thèmes, sentiment, VOC, créateurs, engagement) | `analysis.py` |
| §11 | Adapter et approfondir | `orchestrator` (relevance_threshold, max_queries) |
| §12 | Livrables (rapport, dataset, manifeste) | `stages/report.py` |
| §13 | Mémoire, veille, reprise | `store.py`, `Permission.SCHEDULE` |
| Pitfalls | Erreurs et interventions humaines | `guardrails.py`, `collectors/live.py` |
| Verification | Checklist finale | `stages/report.py` (`build_report_markdown`) |
| Statuts | SUCCESS…CANCELLED | `models.MissionState` |

## SOUL.md

`SOUL.md` est la source de vérité de l'identité, copiée dans le profil Hermes `smra`.
Il est chargé comme identité (slot #1 du prompt système). Les contraintes **dures** restent
dans le code (`guardrails.py`), pas dans le SOUL — le modèle peut changer de personnalité,
les gates non.

## Écarts assumés

- **Preuves visuelles (captures navigateur)** : le run offline ne produit pas de capture ; il
  fournit des **preuves documentaires** (URL + extrait + date + SHA-256) et **déclare** la
  limitation. Aucune image n'est fabriquée.
- **Collecteurs live** : les adaptateurs sont **fournis mais non exécutés** dans cet
  environnement (sans identifiants). Ils rendent `WAITING_FOR_HUMAN` — comportement conforme
  à la contrainte « ne jamais prétendre avoir consulté une plateforme ».
- **Transcription / OCR** : catégories fonctionnelles documentées ; non exécutées offline.
- **Scheduler** : la permission existe ; aucune tâche récurrente n'est créée sans autorisation
  explicite (SKILL.md §13).
