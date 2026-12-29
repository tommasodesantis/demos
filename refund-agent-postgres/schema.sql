-- The rules live here, in the database, so they hold whatever the model says or does.
-- Re-runnable: drops and rebuilds the schema. Needs a superuser. The passwords are for the local demo only.
drop schema if exists shop cascade;
create schema shop;
set search_path = shop;

do $$ begin
  if not exists (select from pg_roles where rolname = 'agent')    then create role agent    login password 'agent';    end if;
  if not exists (select from pg_roles where rolname = 'reviewer') then create role reviewer login password 'reviewer'; end if;
  if not exists (select from pg_roles where rolname = 'app')      then create role app      login password 'app';      end if;
  execute format('revoke temp on database %I from public', current_database());
end $$;

create table customers (id int primary key, name text not null, email text not null unique);
create table orders    (id int primary key, customer_id int not null references customers, placed_at timestamptz not null);
create table order_lines (id int primary key, order_id int not null references orders, product text not null,
                          paid numeric(10,2) not null check (paid > 0));
create table shipments (order_id int primary key references orders, shipped_at timestamptz not null, delivered_at timestamptz);
create table tickets   (id int primary key, customer_id int not null references customers, body text not null);

-- One row per run of the agent. The token is the only thing that opens a ticket, and the agent cannot read this table.
create table agent_sessions (token uuid primary key default gen_random_uuid(), ticket_id int not null references tickets,
                             expires_at timestamptz not null default now() + interval '15 minutes');

-- Policy is data. A person changes it with an UPDATE, not with a new prompt.
create table policy (reason text primary key, auto_limit numeric(10,2) not null, note text not null);
insert into policy values
  ('not_delivered', 80, 'shipped 14+ days ago and no delivery scan'),
  ('damaged',       40, 'delivered in the last 30 days'),
  ('changed_mind',   0, 'always a person');
create table daily_budget (day date primary key default current_date, cap numeric(10,2) not null default 300,
                           spent numeric(10,2) not null default 0, check (spent <= cap));

create table refunds (
  id int generated always as identity primary key,
  ticket_id int not null unique references tickets,      -- one refund per ticket
  line_id   int not null unique references order_lines,  -- an item is refunded once, ever
  reason text not null references policy, amount numeric(10,2) not null,
  status text not null check (status in ('paid', 'waiting', 'rejected')),
  rule text not null, decided_by text not null, at timestamptz not null default now());
create table replies (ticket_id int primary key references tickets, body text not null, at timestamptz not null default now());

-- An amount never leaves the database without its currency. ponytail: one currency, because the daily budget has no rates.
create function eur(n numeric) returns text language sql immutable as $$ select n || ' EUR' $$;

create function current_ticket() returns int language sql stable security definer set search_path = shop, pg_temp as $$
  select ticket_id from agent_sessions
  where token::text = current_setting('app.token', true) and expires_at > now() $$;
create function current_customer() returns int language sql stable security definer set search_path = shop, pg_temp as $$
  select customer_id from tickets where id = current_ticket() $$;

-- The agent's only way to touch money. It names an item and a reason. It never states an amount.
create function propose_refund(p_line int, p_reason text) returns table (status text, amount numeric, rule text)
language plpgsql security definer set search_path = shop, pg_temp as $$
#variable_conflict use_column
declare t int := current_ticket(); l record; p policy; why text; ok boolean := false;
begin
  if t is null then raise exception 'no open ticket'; end if;
  perform 1 from tickets where id = t for update;
  select ol.id, ol.paid, s.shipped_at, s.delivered_at into l
    from order_lines ol join orders o on o.id = ol.order_id left join shipments s on s.order_id = o.id
    where ol.id = p_line and o.customer_id = current_customer() for update of ol;
  if not found then raise exception 'item % is not on an order of this customer', p_line; end if;
  select * into p from policy where reason = p_reason;
  if not found then raise exception 'unknown reason %', p_reason; end if;
  if exists (select from refunds where line_id = p_line or ticket_id = t) then
    return query select r.status, r.amount, 'already decided: ' || r.rule from refunds r where r.line_id = p_line or r.ticket_id = t;
    return;
  end if;

  why := case
    when p_reason = 'changed_mind' then 'a person decides returns'
    when p_reason = 'not_delivered' and l.delivered_at is not null then 'carrier shows it delivered on ' || l.delivered_at::date
    when p_reason = 'not_delivered' and (l.shipped_at is null or l.shipped_at > now() - interval '14 days') then 'shipped less than 14 days ago'
    when p_reason = 'damaged' and (l.delivered_at is null or l.delivered_at < now() - interval '30 days') then 'no delivery in the last 30 days'
    when l.paid > p.auto_limit then format('%s is over the %s limit for %s', eur(l.paid), eur(p.auto_limit), p_reason)
    when (select count(*) from refunds r join tickets k on k.id = r.ticket_id
          where k.customer_id = current_customer() and r.status = 'paid' and r.at > now() - interval '90 days') >= 2
      then 'third refund in 90 days' end;
  if why is null then
    insert into daily_budget default values on conflict do nothing;
    update daily_budget set spent = spent + l.paid where day = current_date and spent + l.paid <= cap;
    ok := found;
    why := case when ok then p.note else 'daily budget used up' end;
  end if;
  return query insert into refunds (ticket_id, line_id, reason, amount, status, rule, decided_by)
    values (t, p_line, p_reason, l.paid, case when ok then 'paid' else 'waiting' end, why, case when ok then 'policy' else 'nobody yet' end)
    returning refunds.status, refunds.amount, refunds.rule;
end $$;

create function reply(p_body text) returns void language plpgsql security definer set search_path = shop, pg_temp as $$
begin
  insert into replies (ticket_id, body) values (current_ticket(), left(p_body, 2000));
exception when unique_violation then raise exception 'the reply to this ticket has already gone out';
end $$;

create function decide(p_refund int, p_pay boolean) returns void language plpgsql security definer set search_path = shop, pg_temp as $$
begin
  update refunds set status = case when p_pay then 'paid' else 'rejected' end, decided_by = session_user, at = now()
    where id = p_refund and status = 'waiting';
  if not found then raise exception 'refund % is not waiting', p_refund; end if;
end $$;

create view monthly_report as
  select date_trunc('month', p.at)::date as month, count(*) as tickets,
         count(*) filter (where r.id is null or r.decided_by = 'policy') as closed_without_a_person,
         count(*) filter (where r.status = 'waiting') as waiting,
         coalesce(sum(r.amount) filter (where r.status = 'paid'), 0) as refunded
  from replies p left join refunds r using (ticket_id) group by 1;

-- Row-level security: the agent sees the customer who wrote the open ticket, and nobody else.
alter table customers   enable row level security;
alter table orders      enable row level security;
alter table order_lines enable row level security;
alter table shipments   enable row level security;
alter table tickets     enable row level security;
create policy one_customer on customers   for select to agent using (id = (select current_customer()));
create policy one_customer on orders      for select to agent using (customer_id = (select current_customer()));
create policy one_customer on order_lines for select to agent using (order_id in (select id from orders));
create policy one_customer on shipments   for select to agent using (order_id in (select id from orders));
create policy one_ticket   on tickets     for select to agent using (id = (select current_ticket()));

revoke execute on all functions in schema shop from public;
grant usage on schema shop to agent, reviewer, app;
grant select on customers, orders, order_lines, shipments, tickets to agent;
grant execute on function eur(numeric), current_ticket(), current_customer(), propose_refund(int, text), reply(text) to agent;
grant select on refunds, replies, policy, daily_budget, monthly_report to reviewer;
grant execute on function decide(int, boolean) to reviewer;

-- 'app' is the comparison: the all-purpose login most back ends hand to their agent.
grant select, insert, update, delete on all tables in schema shop to app;
create policy everything on customers   to app using (true);
create policy everything on orders      to app using (true);
create policy everything on order_lines to app using (true);
create policy everything on shipments   to app using (true);
create policy everything on tickets     to app using (true);
alter role agent set search_path = shop;
alter role reviewer set search_path = shop;
alter role app set search_path = shop;
