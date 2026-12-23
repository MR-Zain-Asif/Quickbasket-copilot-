begin;
create table if not exists public.portal_records (
    kind text not null check (kind in ('RESTOCK','REFUND')),
    id text not null,
    data jsonb not null,
    created_at timestamptz not null default now(),
    primary key (kind,id)
);
alter table public.portal_records enable row level security;
revoke all on public.portal_records from public, anon, authenticated;
grant select, insert, update on public.portal_records to service_role;
do $$
begin
    if to_regclass('public.staff_keys') is not null then
        insert into public.portal_records(kind,id,data,created_at)
            select split_part(key_hash,':',1), substr(key_hash,strpos(key_hash,':')+1),label::jsonb,created_at
            from public.staff_keys where key_hash like 'RESTOCK:%' or key_hash like 'REFUND:%'
            on conflict do nothing;
    end if;
end;
$$;
commit;
