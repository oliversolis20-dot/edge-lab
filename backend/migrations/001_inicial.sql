-- PostgreSQL / Supabase
create table if not exists odds_snapshots (id bigserial primary key, event_key varchar(160) not null, sport varchar(12) not null, home varchar(80) not null, away varchar(80) not null, commence varchar(32) not null, book varchar(60) not null, market varchar(20) not null, selection varchar(8) not null, line double precision, price double precision not null check (price > 1), read_at timestamptz not null default now(), provider varchar(30) not null, unique (event_key, book, market, selection, line, price, read_at));
create index if not exists ix_odds_event on odds_snapshots (event_key); create index if not exists ix_odds_read on odds_snapshots (read_at desc);
create table if not exists predictions (id bigserial primary key, event_key varchar(160) not null unique, created_at timestamptz not null default now(), starts_at varchar(32) not null, model_version varchar(20) not null, payload jsonb not null);
create table if not exists api_keys (service varchar(30) primary key, secret varchar(600) not null, updated_at timestamptz not null default now());
create table if not exists source_status (source varchar(40) primary key, state varchar(20) not null, detail varchar(300) not null default '', updated_at timestamptz not null default now());
create table if not exists usage (day varchar(10) not null, service varchar(30) not null, n integer not null default 0, primary key (day, service));
-- Las predicciones y los momios históricos no se editan ni se borran.
create or replace function solo_insercion() returns trigger language plpgsql as $$ begin raise exception 'Registro inmutable'; end $$;
drop trigger if exists predictions_inmutable on predictions; create trigger predictions_inmutable before update or delete on predictions for each row execute function solo_insercion();
drop trigger if exists odds_inmutable on odds_snapshots; create trigger odds_inmutable before update or delete on odds_snapshots for each row execute function solo_insercion();
-- En Supabase: sin políticas, solo el servidor (service role) puede leer o escribir.
alter table odds_snapshots enable row level security; alter table predictions enable row level security; alter table api_keys enable row level security; alter table source_status enable row level security; alter table usage enable row level security;
