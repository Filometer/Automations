-- Run once in the Supabase SQL Editor.

create table expected_orders (
    id              bigint generated always as identity primary key,
    vendor_name     text not null,
    expected_amount numeric(14, 2) not null check (expected_amount > 0),
    order_date      date not null,
    status          text not null default 'unpaid'
                    check (status in ('unpaid', 'partial', 'paid'))
);

create table reconciled_receipts (
    id               bigint generated always as identity primary key,
    order_id         bigint references expected_orders (id),  -- null = no match
    extracted_vendor text not null,
    extracted_amount numeric(14, 2) not null,
    currency         text not null default 'NGN',
    transaction_date date,
    transaction_ref  text unique,  -- blocks the same alert being counted twice
    confidence_score smallint not null check (confidence_score between 1 and 10),
    needs_review     boolean not null default true,
    raw_image_url    text,
    created_at       timestamptz not null default now()
);

-- Closes Supabase's public REST API to these tables (no policies = no access).
-- The Python backend connects directly with DATABASE_URL.
alter table expected_orders enable row level security;
alter table reconciled_receipts enable row level security;
