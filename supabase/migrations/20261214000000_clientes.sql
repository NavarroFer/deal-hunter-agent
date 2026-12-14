-- Clientes de la app: una fila por cada persona que entra con Google.
-- Correr una vez en Supabase > SQL Editor. Se puede volver a correr.

create table if not exists public.clientes (
  id uuid primary key references auth.users (id) on delete cascade,
  email text,
  nombre text,
  creado timestamptz not null default now()
);

-- Cada cliente lee solo su fila. Desde el navegador nadie escribe.
alter table public.clientes enable row level security;
revoke all on public.clientes from anon, authenticated;
grant select on public.clientes to authenticated;
grant all on public.clientes to service_role;

drop policy if exists "cada cliente ve su fila" on public.clientes;
create policy "cada cliente ve su fila" on public.clientes
  for select to authenticated using ((select auth.uid()) = id);

create or replace function public.crear_cliente() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.clientes (id, email, nombre)
  values (new.id, new.email, new.raw_user_meta_data ->> 'full_name')
  on conflict (id) do nothing;
  return new;
end;
$$;
revoke execute on function public.crear_cliente() from public, anon, authenticated;

drop trigger if exists crear_cliente on auth.users;
create trigger crear_cliente after insert on auth.users
  for each row execute function public.crear_cliente();

-- Quienes entraron antes de correr esto.
insert into public.clientes (id, email, nombre, creado)
select id, email, raw_user_meta_data ->> 'full_name', created_at from auth.users
on conflict (id) do nothing;
