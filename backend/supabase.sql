-- Supabase/Postgres setup for PDF RAG

create extension if not exists vector;

create table if not exists documents (
  id uuid primary key,
  user_id text not null,
  file_name text not null,
  storage_path text not null,
  created_at timestamp with time zone default now()
);

create table if not exists document_chunks (
  id uuid primary key,
  document_id uuid references documents(id) on delete cascade,
  chunk_text text not null,
  chunk_index int not null default 0,
  embedding vector(384) not null,
  created_at timestamp with time zone default now()
);

create index if not exists document_chunks_embedding_idx
on document_chunks
using ivfflat (embedding vector_cosine_ops)
with (lists = 100);

create or replace function match_document_chunks(
  query_embedding vector(384),
  match_document_id uuid,
  match_user_id text,
  match_count int
)
returns table (
  id uuid,
  document_id uuid,
  chunk_text text,
  chunk_index int,
  similarity float
)
language sql stable
as $$
  select
    document_chunks.id,
    document_chunks.document_id,
    document_chunks.chunk_text,
    document_chunks.chunk_index,
    1 - (document_chunks.embedding <=> query_embedding) as similarity
  from document_chunks
  join documents on documents.id = document_chunks.document_id
  where document_chunks.document_id = match_document_id
    and documents.user_id = match_user_id
  order by document_chunks.embedding <=> query_embedding
  limit match_count;
$$;
