-- Enable UUID generation
create extension if not exists "pgcrypto";

-- Profiles (mirrors auth.users)
create table if not exists public.profiles (
  id uuid references auth.users on delete cascade primary key,
  email text,
  created_at timestamptz default now()
);

alter table public.profiles enable row level security;

create policy "Users can read own profile"
  on public.profiles for select
  using (auth.uid() = id);

create policy "Users can update own profile"
  on public.profiles for update
  using (auth.uid() = id);

-- Auto-create profile on signup
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, email)
  values (new.id, new.email);
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();

-- Jobs table
create table if not exists public.jobs (
  id uuid default gen_random_uuid() primary key,
  user_id uuid references auth.users on delete cascade not null,
  filename text not null,
  file_type text not null,                        -- pdf | docx | doc
  file_size bigint default 0,
  status text default 'pending' not null,         -- pending | processing | done | error
  original_path text,                             -- supabase storage path
  processed_path text,                            -- supabase storage path
  error_message text,
  pii_count integer default 0,                    -- number of PII entities found
  created_at timestamptz default now(),
  processed_at timestamptz
);

alter table public.jobs enable row level security;

create policy "Users can see own jobs"
  on public.jobs for select
  using (auth.uid() = user_id);

create policy "Users can insert own jobs"
  on public.jobs for insert
  with check (auth.uid() = user_id);

create policy "Users can delete own jobs"
  on public.jobs for delete
  using (auth.uid() = user_id);

-- Index for listing jobs by user
create index if not exists jobs_user_id_created_at_idx
  on public.jobs (user_id, created_at desc);

-- Storage buckets (run in Supabase dashboard or via CLI)
-- insert into storage.buckets (id, name, public) values ('uploads', 'uploads', false);
-- insert into storage.buckets (id, name, public) values ('processed', 'processed', false);

-- Storage RLS policies (add via Supabase dashboard under Storage > Policies)
-- uploads bucket: allow authenticated users to upload to their own folder (user_id/*)
-- processed bucket: allow authenticated users to read from their own folder (user_id/*)
