create table if not exists job (
    id uuid primary key,
    owner_id uuid not null,
    request_key uuid not null,
    signature text not null,
    correlation text not null,
    created_at timestamptz not null,
    body jsonb not null,
    state text not null default 'QUEUED',
    lease_id uuid,
    lease_until timestamptz,
    next_dispatch timestamptz not null default now(),
    next_attempt timestamptz not null default now(),
    attempts integer not null default 0,
    unique(owner_id, request_key)
);
create index if not exists job_history on job(owner_id, created_at desc, id desc);
create index if not exists job_dispatch on job(next_dispatch) where state in ('QUEUED','RUNNING');
