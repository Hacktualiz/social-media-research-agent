-- Social Media Research Agent (SMRA): PostgreSQL schema & RLS policies
-- Version 1.0 — HACKTUALIZ "Agent Z — Saison 5"
-- Least privilege: the API server uses service_role (bypasses RLS); anon is denied.

-- 0. Operators (email allow-list — authorisation is data, not an auth user)
CREATE TABLE IF NOT EXISTS public.operators (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL UNIQUE,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 1. Missions
CREATE TYPE public.mission_state AS ENUM (
    'draft','queued','framing','preflight','planning','exploring','collecting',
    'processing','verifying','analyzing','reporting','success','partial',
    'waiting_for_human','blocked','failed','cancelled'
);

CREATE TABLE IF NOT EXISTS public.missions (
    id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    objective TEXT NOT NULL,
    period_days INT NOT NULL DEFAULT 30 CHECK (period_days > 0),
    language TEXT NOT NULL DEFAULT 'fr',
    geography TEXT,
    audience TEXT,
    sample_target INT NOT NULL DEFAULT 30,
    state public.mission_state NOT NULL DEFAULT 'draft',
    final_status public.mission_state,
    status_summary TEXT,
    access_token TEXT NOT NULL UNIQUE,
    assumptions JSONB NOT NULL DEFAULT '[]'::jsonb,
    limits JSONB NOT NULL DEFAULT '[]'::jsonb,
    human_gates JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

-- 2. Platform coverage (preflight matrix)
CREATE TYPE public.coverage_status AS ENUM ('AVAILABLE','LIMITED','UNAVAILABLE','WAITING_FOR_HUMAN');

CREATE TABLE IF NOT EXISTS public.platform_coverage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    mission_id TEXT NOT NULL REFERENCES public.missions(id) ON DELETE CASCADE,
    platform TEXT NOT NULL,
    access_method TEXT NOT NULL,
    status public.coverage_status NOT NULL,
    data_types JSONB NOT NULL DEFAULT '[]'::jsonb,
    limits JSONB NOT NULL DEFAULT '[]'::jsonb,
    note TEXT DEFAULT '',
    UNIQUE(mission_id, platform)
);

-- 3. Search queries actually executed
CREATE TABLE IF NOT EXISTS public.search_queries (
    id TEXT NOT NULL,
    mission_id TEXT NOT NULL REFERENCES public.missions(id) ON DELETE CASCADE,
    platform TEXT NOT NULL,
    query TEXT NOT NULL,
    angle TEXT,
    language TEXT,
    executed BOOLEAN NOT NULL DEFAULT FALSE,
    result_count INT,
    PRIMARY KEY (mission_id, id)
);

-- 4. Canonical records (one row = one unique content)
CREATE TABLE IF NOT EXISTS public.records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    mission_id TEXT NOT NULL REFERENCES public.missions(id) ON DELETE CASCADE,
    record_id TEXT NOT NULL,
    platform TEXT NOT NULL,
    content_type TEXT NOT NULL DEFAULT 'post',
    platform_content_id TEXT,
    source_url TEXT NOT NULL,
    canonical_url TEXT,
    author_public_name TEXT,
    author_public_url TEXT,
    published_at TIMESTAMPTZ,
    published_at_raw TEXT,
    collected_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    language TEXT,
    geography_if_explicit TEXT,
    title TEXT,
    excerpt TEXT,
    hashtags JSONB NOT NULL DEFAULT '[]'::jsonb,
    query_id TEXT,
    access_method TEXT,
    verification_status TEXT NOT NULL DEFAULT 'discovery_only',
    views BIGINT, likes BIGINT, reactions BIGINT, comments BIGINT, shares BIGINT,
    metrics_at_utc TIMESTAMPTZ,
    metrics_scope TEXT,
    sponsored_status TEXT,
    original_or_repost TEXT DEFAULT 'unknown',
    relevance_score NUMERIC(5,2),
    topic_tags JSONB NOT NULL DEFAULT '[]'::jsonb,
    sentiment TEXT,
    confidence TEXT,
    evidence_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    limitation_notes JSONB NOT NULL DEFAULT '[]'::jsonb,
    UNIQUE(mission_id, record_id)
);

-- 5. Evidence artefacts (no fabricated images)
CREATE TABLE IF NOT EXISTS public.evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    mission_id TEXT NOT NULL REFERENCES public.missions(id) ON DELETE CASCADE,
    evidence_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    record_id TEXT,
    claim_id TEXT,
    platform TEXT,
    source_url TEXT,
    captured_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    method TEXT,
    storage_path TEXT,
    sha256 TEXT,
    description TEXT,
    redaction_status TEXT NOT NULL DEFAULT 'clean',
    verified_readable BOOLEAN NOT NULL DEFAULT FALSE,
    fabrication BOOLEAN NOT NULL DEFAULT FALSE CHECK (fabrication = FALSE),
    UNIQUE(mission_id, evidence_id)
);

-- 6. Claims with confidence
CREATE TABLE IF NOT EXISTS public.claims (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    mission_id TEXT NOT NULL REFERENCES public.missions(id) ON DELETE CASCADE,
    claim_id TEXT NOT NULL,
    text TEXT NOT NULL,
    source_record_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    independent_origin_count INT NOT NULL DEFAULT 0,
    confidence TEXT NOT NULL DEFAULT 'indéterminé',
    confidence_reason TEXT DEFAULT '',
    contradictions JSONB NOT NULL DEFAULT '[]'::jsonb,
    UNIQUE(mission_id, claim_id)
);

-- 7. Mission events (realtime progress)
CREATE TABLE IF NOT EXISTS public.mission_events (
    id BIGSERIAL PRIMARY KEY,
    mission_id TEXT NOT NULL REFERENCES public.missions(id) ON DELETE CASCADE,
    stage TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. Audit log (append-only)
CREATE TABLE IF NOT EXISTS public.audit_log (
    id BIGSERIAL PRIMARY KEY,
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ==========================================================
-- ROW LEVEL SECURITY — deny anon entirely, operators read via JWT email.
-- ==========================================================
ALTER TABLE public.operators ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.missions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.platform_coverage ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.search_queries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.claims ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mission_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_log ENABLE ROW LEVEL SECURITY;

CREATE OR REPLACE FUNCTION public.is_operator() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.operators o
    WHERE lower(o.email) = lower(coalesce(auth.jwt() ->> 'email','')) AND o.active
  );
$$;

CREATE POLICY "Operators read missions" ON public.missions FOR SELECT USING (public.is_operator());
CREATE POLICY "Operators read coverage" ON public.platform_coverage FOR SELECT USING (public.is_operator());
CREATE POLICY "Operators read queries" ON public.search_queries FOR SELECT USING (public.is_operator());
CREATE POLICY "Operators read records" ON public.records FOR SELECT USING (public.is_operator());
CREATE POLICY "Operators read evidence" ON public.evidence FOR SELECT USING (public.is_operator());
CREATE POLICY "Operators read claims" ON public.claims FOR SELECT USING (public.is_operator());
CREATE POLICY "Operators read events" ON public.mission_events FOR SELECT USING (public.is_operator());
CREATE POLICY "Operators read audit" ON public.audit_log FOR SELECT USING (public.is_operator());

-- Erasure: delete a mission and everything attached (revoked from anon/authenticated).
CREATE OR REPLACE FUNCTION public.anonymise_mission(p_mission_id TEXT)
RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
  DELETE FROM public.missions WHERE id = p_mission_id;
$$;
REVOKE ALL ON FUNCTION public.anonymise_mission(TEXT) FROM anon, authenticated;
