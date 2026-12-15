-- BeatRoom new features: play counter, moods, NEW badges (uses created_at), Song of the week.
-- Paste all of this into Supabase → SQL Editor → Run. Safe to run more than once.

-- 1) Play counter + mood on each beat
alter table public.beats add column if not exists plays integer not null default 0;
alter table public.beats add column if not exists mood text not null default '';

create or replace function public.br_play(beat_id bigint)
returns void language sql security definer set search_path = public as $$
  update public.beats set plays = plays + 1 where id = beat_id;
$$;
grant execute on function public.br_play(bigint) to anon, authenticated;

create or replace function public.admin_set_mood(k text, beat_id bigint, p_mood text)
returns void language plpgsql security definer set search_path = public as $$
begin
  if not public.br_is_admin(k) then raise exception 'not allowed'; end if;
  if coalesce(p_mood,'') not in ('', 'Dark', 'Bouncy', 'Sad', 'Chill', 'Hype') then raise exception 'bad mood'; end if;
  update public.beats set mood = coalesce(p_mood,'') where id = beat_id;
end $$;
grant execute on function public.admin_set_mood(text, bigint, text) to anon, authenticated;

-- 2) Saved songs remember whether the singer said yes to Song of the week
alter table public.songs add column if not exists feature_ok boolean not null default false;

-- 3) Song of the week (one row; everyone can read it)
create table if not exists public.featured (
  id int primary key default 1 check (id = 1),
  title text not null default '',
  user_name text not null default '',
  genre text not null default '',
  path text not null default '',
  dur real not null default 0,
  updated_at timestamptz not null default now()
);
alter table public.featured enable row level security;
drop policy if exists "anyone can read featured" on public.featured;
create policy "anyone can read featured" on public.featured for select using (true);

create or replace function public.admin_set_featured(k text, p_title text, p_user text, p_genre text, p_path text, p_dur real)
returns void language plpgsql security definer set search_path = public as $$
begin
  if not public.br_is_admin(k) then raise exception 'not allowed'; end if;
  if coalesce(p_path,'') <> '' and p_path !~ '^featured/[0-9]+\.[a-z0-9]{2,5}$' then raise exception 'bad path'; end if;
  insert into public.featured (id, title, user_name, genre, path, dur, updated_at)
  values (1, left(coalesce(p_title,''),120), left(coalesce(p_user,''),30), left(coalesce(p_genre,''),20), coalesce(p_path,''), coalesce(p_dur,0), now())
  on conflict (id) do update set title = excluded.title, user_name = excluded.user_name, genre = excluded.genre,
    path = excluded.path, dur = excluded.dur, updated_at = now();
end $$;
grant execute on function public.admin_set_featured(text, text, text, text, text, real) to anon, authenticated;
