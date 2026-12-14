-- Histórico de presupuestos: cada cliente (usuario) con sus proveedores.
-- Correr una vez en Supabase > SQL Editor. Se puede volver a correr.

create table if not exists public.proveedores (
  id uuid primary key default gen_random_uuid(),
  cliente_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  clave text not null check (char_length(clave) between 1 and 200),
  nombre text not null check (char_length(nombre) between 1 and 200),
  creado timestamptz not null default now(),
  unique (cliente_id, clave)
);

create table if not exists public.comparaciones (
  id uuid primary key default gen_random_uuid(),
  cliente_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  necesidad text not null default '' check (char_length(necesidad) <= 500),
  moneda text not null check (char_length(moneda) between 1 and 8),
  huella text not null,
  creado timestamptz not null default now(),
  unique (cliente_id, huella)
);

create table if not exists public.presupuestos (
  id uuid primary key default gen_random_uuid(),
  cliente_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  comparacion_id uuid not null references public.comparaciones (id) on delete cascade,
  proveedor_id uuid not null references public.proveedores (id) on delete cascade,
  total numeric not null,
  plazo_dias integer,
  pago text check (char_length(pago) <= 500),
  puntaje numeric not null,
  partes jsonb not null default '{}',
  elegible boolean not null,
  gano boolean not null,
  problemas jsonb not null default '[]',
  articulos jsonb not null default '[]' check (pg_column_size(articulos) <= 20000)
);
create index if not exists presupuestos_proveedor on public.presupuestos (proveedor_id);
create index if not exists presupuestos_comparacion on public.presupuestos (comparacion_id);

-- Cada cliente ve, crea y borra solo lo suyo.
alter table public.proveedores enable row level security;
alter table public.comparaciones enable row level security;
alter table public.presupuestos enable row level security;
revoke all on public.proveedores, public.comparaciones, public.presupuestos from anon, authenticated;
grant select, insert, delete on public.proveedores, public.comparaciones, public.presupuestos to authenticated;
grant all on public.proveedores, public.comparaciones, public.presupuestos to service_role;

drop policy if exists "lo propio" on public.proveedores;
create policy "lo propio" on public.proveedores for all to authenticated
  using (cliente_id = (select auth.uid())) with check (cliente_id = (select auth.uid()));

drop policy if exists "lo propio" on public.comparaciones;
create policy "lo propio" on public.comparaciones for all to authenticated
  using (cliente_id = (select auth.uid())) with check (cliente_id = (select auth.uid()));

drop policy if exists "lo propio" on public.presupuestos;
create policy "lo propio" on public.presupuestos for all to authenticated
  using (cliente_id = (select auth.uid()))
  with check (
    cliente_id = (select auth.uid())
    and exists (select 1 from public.comparaciones c where c.id = comparacion_id)
    and exists (select 1 from public.proveedores p where p.id = proveedor_id)
  );

-- Guarda una comparación entera o nada. Devuelve false si ya estaba guardada.
create or replace function public.guardar_comparacion(datos jsonb) returns boolean
language plpgsql security invoker set search_path = '' as $$
declare
  nueva uuid;
  proveedor uuid;
  fila jsonb;
begin
  if jsonb_array_length(datos -> 'presupuestos') not between 2 and 5 then
    raise exception 'se esperan de 2 a 5 presupuestos';
  end if;

  insert into public.comparaciones (necesidad, moneda, huella)
  values (
    coalesce(datos ->> 'necesidad', ''),
    datos ->> 'moneda',
    md5(coalesce(datos ->> 'necesidad', '') || (datos ->> 'moneda') || (
      select jsonb_agg(jsonb_build_array(p ->> 'clave', p ->> 'total', p ->> 'plazo_dias', p ->> 'pago')
                       order by p ->> 'clave', p ->> 'total')::text
      from jsonb_array_elements(datos -> 'presupuestos') p))
  )
  on conflict (cliente_id, huella) do nothing
  returning id into nueva;
  if nueva is null then
    return false;
  end if;

  for fila in select * from jsonb_array_elements(datos -> 'presupuestos') loop
    insert into public.proveedores (clave, nombre)
    values (fila ->> 'clave', fila ->> 'nombre')
    on conflict (cliente_id, clave) do nothing;
    select id into proveedor from public.proveedores
    where cliente_id = auth.uid() and clave = fila ->> 'clave';

    insert into public.presupuestos (comparacion_id, proveedor_id, total, plazo_dias, pago,
      puntaje, partes, elegible, gano, problemas, articulos)
    values (nueva, proveedor, (fila ->> 'total')::numeric, (fila ->> 'plazo_dias')::integer,
      fila ->> 'pago', (fila ->> 'puntaje')::numeric, coalesce(fila -> 'partes', '{}'),
      (fila ->> 'elegible')::boolean, (fila ->> 'gano')::boolean,
      coalesce(fila -> 'problemas', '[]'), coalesce(fila -> 'articulos', '[]'));
  end loop;
  return true;
end;
$$;
revoke execute on function public.guardar_comparacion(jsonb) from public, anon;
grant execute on function public.guardar_comparacion(jsonb) to authenticated;
