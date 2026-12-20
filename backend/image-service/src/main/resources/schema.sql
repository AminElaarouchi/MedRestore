create table if not exists image (
    id uuid primary key,
    owner_id uuid not null,
    request_key text not null,
    signature text not null,
    source_id uuid references image(id),
    expires_at timestamptz not null,
    metadata jsonb not null,
    png bytea,
    unique(owner_id, request_key)
);
create index if not exists image_expiry on image(expires_at) where png is not null;
create index if not exists image_source on image(source_id);
