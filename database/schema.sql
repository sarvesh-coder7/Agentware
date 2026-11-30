-- database/schema.sql
-- DEVFLOW Database Schema
-- Run this in your Supabase SQL editor

-- Enable UUID extension
create extension if not exists "uuid-ossp";

-- Profiles (extends auth.users)
create table if not exists public.profiles (
  id uuid references auth.users on delete cascade primary key,
  email text,
  full_name text,
  avatar_url text,
  created_at timestamptz default now()
);

-- Analyses
create table if not exists public.analyses (
  id uuid primary key default uuid_generate_v4(),
  user_id uuid references public.profiles(id) on delete cascade,
  project_name text not null,
  source_type text not null check (source_type in ('github', 'upload', 'paste')),
  repository_url text,
  branch text default 'main',
  commit_sha text,
  status text not null default 'pending' check (status in ('pending', 'analyzing', 'complete', 'failed')),
  report_content jsonb,
  error_message text,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

-- Analysis files
create table if not exists public.analysis_files (
  id uuid primary key default uuid_generate_v4(),
  analysis_id uuid references public.analyses(id) on delete cascade,
  file_path text not null,
  language text,
  file_size integer,
  analysis_summary text,
  created_at timestamptz default now()
);

-- Analysis findings
create table if not exists public.analysis_findings (
  id uuid primary key default uuid_generate_v4(),
  analysis_id uuid references public.analyses(id) on delete cascade,
  title text not null,
  severity text not null check (severity in ('Critical', 'High', 'Medium', 'Low')),
  file_path text,
  line_number integer,
  description text,
  impact text,
  recommendation text,
  created_at timestamptz default now()
);

-- Chat messages
create table if not exists public.chat_messages (
  id uuid primary key default uuid_generate_v4(),
  analysis_id uuid references public.analyses(id) on delete cascade,
  user_id uuid references public.profiles(id) on delete set null,
  role text not null check (role in ('user', 'assistant')),
  content text not null,
  created_at timestamptz default now()
);

-- Report exports
create table if not exists public.report_exports (
  id uuid primary key default uuid_generate_v4(),
  analysis_id uuid references public.analyses(id) on delete cascade,
  user_id uuid references public.profiles(id) on delete set null,
  file_name text not null,
  created_at timestamptz default now()
);

-- Indexes
create index if not exists analyses_user_id_idx on public.analyses(user_id);
create index if not exists analyses_created_at_idx on public.analyses(created_at desc);
create index if not exists findings_analysis_id_idx on public.analysis_findings(analysis_id);
create index if not exists messages_analysis_id_idx on public.chat_messages(analysis_id);
create index if not exists messages_created_at_idx on public.chat_messages(created_at);

-- Updated_at trigger
create or replace function update_updated_at()
returns trigger as $$
begin new.updated_at = now(); return new; end;
$$ language plpgsql;

create trigger analyses_updated_at before update on public.analyses
  for each row execute function update_updated_at();

-- Row Level Security
alter table public.profiles enable row level security;
alter table public.analyses enable row level security;
alter table public.analysis_files enable row level security;
alter table public.analysis_findings enable row level security;
alter table public.chat_messages enable row level security;
alter table public.report_exports enable row level security;

-- Profiles RLS
create policy "Users can view own profile" on public.profiles for select using (auth.uid() = id);
create policy "Users can update own profile" on public.profiles for update using (auth.uid() = id);
create policy "Users can insert own profile" on public.profiles for insert with check (auth.uid() = id);

-- Analyses RLS (also allow null user_id for local mode)
create policy "Users can view own analyses" on public.analyses for select using (user_id = auth.uid() or user_id is null);
create policy "Users can insert own analyses" on public.analyses for insert with check (user_id = auth.uid() or user_id is null);
create policy "Users can update own analyses" on public.analyses for update using (user_id = auth.uid() or user_id is null);
create policy "Users can delete own analyses" on public.analyses for delete using (user_id = auth.uid() or user_id is null);

-- Files RLS
create policy "Users can view files from own analyses" on public.analysis_files for select
  using (exists (select 1 from public.analyses a where a.id = analysis_id and (a.user_id = auth.uid() or a.user_id is null)));
create policy "Users can insert files for own analyses" on public.analysis_files for insert
  with check (exists (select 1 from public.analyses a where a.id = analysis_id and (a.user_id = auth.uid() or a.user_id is null)));

-- Findings RLS
create policy "Users can view findings from own analyses" on public.analysis_findings for select
  using (exists (select 1 from public.analyses a where a.id = analysis_id and (a.user_id = auth.uid() or a.user_id is null)));
create policy "Users can insert findings for own analyses" on public.analysis_findings for insert
  with check (exists (select 1 from public.analyses a where a.id = analysis_id and (a.user_id = auth.uid() or a.user_id is null)));

-- Chat RLS
create policy "Users can view messages from own analyses" on public.chat_messages for select
  using (exists (select 1 from public.analyses a where a.id = analysis_id and (a.user_id = auth.uid() or a.user_id is null)));
create policy "Users can insert messages for own analyses" on public.chat_messages for insert
  with check (exists (select 1 from public.analyses a where a.id = analysis_id and (a.user_id = auth.uid() or a.user_id is null)));

-- Auto-create profile on signup
create or replace function public.handle_new_user()
returns trigger as $$
begin
  insert into public.profiles (id, email)
  values (new.id, new.email)
  on conflict (id) do nothing;
  return new;
end;
$$ language plpgsql security definer;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();
