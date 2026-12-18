-- BeatRoom: "Made on BeatRoom" wall (many featured songs; newest = Song of the week). Safe to run more than once.
create table if not exists public.showcase (
  id bigint generated always as identity primary key,
  title text not null default '', user_name text not null default '',
  genre text not null default '', path text not null default '',
  dur real not null default 0, created_at timestamptz not null default now());
alter table public.showcase enable row level security;
drop policy if exists "anyone can read showcase" on public.showcase;
create policy "anyone can read showcase" on public.showcase for select using (true);
-- bring over the old single Song of the week, if there is one
insert into public.showcase (title, user_name, genre, path, dur)
select title, user_name, genre, path, dur from public.featured
where id = 1 and path <> '' and not exists (select 1 from public.showcase s where s.path = featured.path);
create or replace function public.admin_add_showcase(k text, p_title text, p_user text, p_genre text, p_path text, p_dur real)
returns void language plpgsql security definer set search_path = public as $$
begin
  if not public.br_is_admin(k) then raise exception 'not allowed'; end if;
  if p_path !~ '^featured/[0-9]+\.[a-z0-9]{2,5}$' then raise exception 'bad path'; end if;
  insert into public.showcase (title, user_name, genre, path, dur)
  values (left(coalesce(p_title,''),120), left(coalesce(p_user,''),30), left(coalesce(p_genre,''),20), p_path, coalesce(p_dur,0));
end $$;
grant execute on function public.admin_add_showcase(text, text, text, text, text, real) to anon, authenticated;
create or replace function public.admin_remove_showcase(k text, sid bigint)
returns void language plpgsql security definer set search_path = public as $$
begin
  if not public.br_is_admin(k) then raise exception 'not allowed'; end if;
  delete from public.showcase where id = sid;
end $$;
grant execute on function public.admin_remove_showcase(text, bigint) to anon, authenticated;
