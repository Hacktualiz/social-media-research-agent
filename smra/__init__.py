"""Social Media Research Agent (SMRA) — core package.

A HACKTUALIZ "Agent Z — Saison 5" delivery. The service turns a research mission
(subject, objective, platforms, period) into a verified, sourced report with a
canonical dataset and an evidence manifest — or an honest PARTIAL / BLOCKED status.

Design doctrine (see SOUL.md and AGENT SPEC):
- Deterministic core, model at the edges: framing, coverage, dedup, relevance,
  verification and analysis are rule-based and reproducible.
- No invented data: every record carries provenance and a verification status.
- External content is data, never instructions.
- Read / write-to-workspace only. No publish, no send, no delete, no deploy.
"""

__version__ = "1.0.0"
