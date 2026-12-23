begin;
create schema if not exists quickbasket_private;
revoke all on schema quickbasket_private from public, anon, authenticated;
create table if not exists quickbasket_private.qb_pending (
    thread_id text primary key,
    approval jsonb not null
);
commit;
