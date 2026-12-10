-- 출근왕 v1.2.0 공용 DB 스키마 (Supabase · Free Plan · ap-northeast-2)
-- 프론트엔드(anon publishable key)에서 REST 로 바로 읽기/쓰기 하도록 RLS 정책을 연다.
-- 개인정보 원칙: 주민등록번호 원본은 저장하지 않는다. (SHA-256 해시 + 마스킹 값만)

-- ─────────────────────────────────────────────────────────────
-- 1. king_users : 근무자 / 사업자 계정
-- ─────────────────────────────────────────────────────────────
create table if not exists public.king_users (
  user_key        text primary key,                 -- '01067001331' (휴대폰 숫자) 또는 'kakao:1234567890'
  kakao_id        text,
  name            text,
  phone           text,
  role            text not null default 'worker' check (role in ('worker', 'admin')),
  biz_no          text,
  biz_name        text,
  biz_start_date  text,
  is_master       boolean not null default false,
  job_type        text,                             -- 일반직 / 특수보직1 / 특수보직2
  rrn_hash        text,                             -- 주민번호 원본 대신 SHA-256 해시
  visa            text,
  profile         jsonb not null default '{}'::jsonb, -- 앱이 쓰는 사용자 객체 전체(화면 호환용)
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index if not exists king_users_phone_idx  on public.king_users (phone);
create index if not exists king_users_kakao_idx  on public.king_users (kakao_id);

-- ─────────────────────────────────────────────────────────────
-- 2. king_workspaces : 베이스캠프(일자별 사업장)
-- ─────────────────────────────────────────────────────────────
create table if not exists public.king_workspaces (
  id          text primary key,                     -- WS-YYYYMMDD-XXXX
  owner_key   text,                                 -- 만든 사업자 user_key
  name        text not null,
  work_date   date,
  lat         double precision,
  lng         double precision,
  gps_radius  integer default 150 check (gps_radius between 50 and 300),
  pay_rates   jsonb not null default '{}'::jsonb,   -- {"일반직":150000,"특수보직1":180000,"특수보직2":220000}
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index if not exists king_workspaces_owner_idx on public.king_workspaces (owner_key);
create index if not exists king_workspaces_date_idx  on public.king_workspaces (work_date);

-- ─────────────────────────────────────────────────────────────
-- 3. king_attendance : 출근대기 · 출근 · 퇴근 (사람·현장 1건 = 1행)
-- ─────────────────────────────────────────────────────────────
create table if not exists public.king_attendance (
  id              text primary key,                 -- <ws_id>_<worker_key>
  ws_id           text not null,
  ws_name         text,
  worker_key      text not null,
  worker_name     text,
  worker_phone     text,
  job_type        text,
  work_date       date,
  status          text not null default 'waiting' check (status in ('waiting', 'checked_in', 'checked_out')),
  daily_pay       integer default 0,
  checked_in_at   timestamptz,
  checked_out_at  timestamptz,
  check_in_time   text,                             -- 화면 표시용 'HH:MM:SS'
  check_out_time  text,
  dist_text       text,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index if not exists king_attendance_ws_idx     on public.king_attendance (ws_id);
create index if not exists king_attendance_worker_idx on public.king_attendance (worker_key);
create index if not exists king_attendance_date_idx   on public.king_attendance (work_date);

-- ─────────────────────────────────────────────────────────────
-- 4. 권한 · RLS (anon key 로 프론트에서 직접 접근)
-- ─────────────────────────────────────────────────────────────
alter table public.king_users      enable row level security;
alter table public.king_workspaces enable row level security;
alter table public.king_attendance enable row level security;

grant select, insert, update, delete on public.king_users      to anon, authenticated;
grant select, insert, update, delete on public.king_workspaces to anon, authenticated;
grant select, insert, update, delete on public.king_attendance to anon, authenticated;

drop policy if exists king_users_all on public.king_users;
create policy king_users_all on public.king_users
  for all to anon, authenticated using (true) with check (true);

drop policy if exists king_workspaces_all on public.king_workspaces;
create policy king_workspaces_all on public.king_workspaces
  for all to anon, authenticated using (true) with check (true);

drop policy if exists king_attendance_all on public.king_attendance;
create policy king_attendance_all on public.king_attendance
  for all to anon, authenticated using (true) with check (true);

-- ─────────────────────────────────────────────────────────────
-- 5. updated_at 자동 갱신
-- ─────────────────────────────────────────────────────────────
create or replace function public.king_touch_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at := now();
  return new;
end $$;

drop trigger if exists trg_king_users_touch on public.king_users;
create trigger trg_king_users_touch before update on public.king_users
  for each row execute function public.king_touch_updated_at();

drop trigger if exists trg_king_workspaces_touch on public.king_workspaces;
create trigger trg_king_workspaces_touch before update on public.king_workspaces
  for each row execute function public.king_touch_updated_at();

drop trigger if exists trg_king_attendance_touch on public.king_attendance;
create trigger trg_king_attendance_touch before update on public.king_attendance
  for each row execute function public.king_touch_updated_at();

-- ─────────────────────────────────────────────────────────────
-- v1.3.4 추가 : 생년월일 (나이는 숫자로 저장하지 않고 화면에서 계산)
-- ─────────────────────────────────────────────────────────────
-- 카카오에서 정확한 생년월일을 받은 경우 birth_date, 앞 6자리만 받은 경우 birth6(yyMMdd, 세기 추정)
alter table public.king_users add column if not exists birth_date date;
alter table public.king_users add column if not exists birth6   text;
-- 적용 전에도 앱이 죽지 않도록, 현재 앱은 위 두 컬럼이 아니라 profile jsonb 안에도 같은 값을 함께 저장한다.
-- (컬럼이 생기면 DB 조회 화면·통계에서 바로 쓸 수 있다. 이 파일의 ALTER는 대시보드에서 직접 실행해야 반영된다.)

-- ─────────────────────────────────────────────────────────────
-- v1.3.21 메모 — 근무자 '근무 이력 · 주 업무 1·2·3'
--   가입·설정 화면에서 받는 값은 king_users.profile(jsonb) 안에 그대로 들어간다(스키마 변경 없음).
--     profile->>'career'  근무 이력 한 줄 (예: '물류센터 3년, 식품센터 피킹')
--     profile->>'skill1'  주 업무 1
--     profile->>'skill2'  주 업무 2
--     profile->>'skill3'  주 업무 3
--   값: 상하차 · 피킹 · 패킹 · 분류 · 재고관리 · 지게차(리치) · 지게차(카운터) · '기타:직접입력'
--   앱은 profile jsonb 를 통째로 읽고 써서 저장·조회가 그대로 된다.
--   사업자가 업무별 검색·집계를 자주 하게 되면 아래처럼 컬럼으로 승격하면 인덱스를 쓸 수 있다.
--   (지금은 적용하지 않았다. 적용할 때는 앱의 userToRow/rowToUser 에도 같은 키를 넣어야 한다.)
--   alter table public.king_users add column if not exists career text;
--   alter table public.king_users add column if not exists skill1 text;
--   alter table public.king_users add column if not exists skill2 text;
--   alter table public.king_users add column if not exists skill3 text;
--   create index if not exists king_users_skill1_idx on public.king_users (skill1);
--   create index if not exists king_users_skill2_idx on public.king_users (skill2);
