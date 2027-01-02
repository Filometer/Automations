-- Run once in the Supabase SQL Editor, after schema.sql.
alter table reconciled_receipts add column if not exists telegram_chat_id bigint;
