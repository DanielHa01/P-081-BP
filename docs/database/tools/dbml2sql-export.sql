-- SQL dump generated using DBML (dbml.dbdiagram.io)
-- Database: PostgreSQL
-- Generated at: 2026-12-12T10:30:08.713Z

CREATE TYPE "booking_status" AS ENUM (
  'PENDING_DISPATCH',
  'CONFIRMED',
  'NO_VEHICLE',
  'FAILED',
  'CANCELLED'
);

CREATE TYPE "call_status" AS ENUM (
  'ACTIVE',
  'WAITING_HUMAN',
  'HUMAN_ACTIVE',
  'ENDED'
);

CREATE TYPE "confirmation_channel" AS ENUM (
  'VOICE',
  'BUTTON',
  'OPERATOR_VERBAL'
);

CREATE TYPE "confirmation_status" AS ENUM (
  'PENDING',
  'CONFIRMED',
  'REJECTED',
  'EXPIRED',
  'INVALIDATED'
);

CREATE TYPE "dispatch_mode" AS ENUM (
  'SIMULATED'
);

CREATE TYPE "fare_basis" AS ENUM (
  'PROJECT_DEMO',
  'PUBLIC_REFERENCE_ESTIMATE'
);

CREATE TYPE "handoff_status" AS ENUM (
  'WAITING',
  'CLAIMED',
  'RESOLVED',
  'CANCELLED'
);

CREATE TYPE "idempotency_status" AS ENUM (
  'PROCESSING',
  'SUCCEEDED',
  'FAILED',
  'UNKNOWN'
);

CREATE TYPE "input_channel" AS ENUM (
  'VOICE',
  'TEXT',
  'BUTTON',
  'SYSTEM'
);

CREATE TYPE "quote_status" AS ENUM (
  'READY',
  'CONSUMED',
  'EXPIRED',
  'INVALIDATED'
);

CREATE TYPE "speaker_role" AS ENUM (
  'CUSTOMER',
  'AGENT',
  'OPERATOR',
  'SYSTEM'
);

CREATE TYPE "tool_effect" AS ENUM (
  'READ_ONLY',
  'MUTATING'
);

CREATE TYPE "tool_status" AS ENUM (
  'RUNNING',
  'SUCCEEDED',
  'FAILED',
  'UNKNOWN'
);

CREATE TYPE "user_role" AS ENUM (
  'CUSTOMER',
  'OPERATOR'
);

CREATE TYPE "user_status" AS ENUM (
  'ACTIVE',
  'DISABLED'
);

CREATE TYPE "voice_mode" AS ENUM (
  'MOCK',
  'LIVE'
);

CREATE TABLE "agent_tool_calls" (
  "finished_at" timestamptz,
  "error_code" varchar(60),
  "result_redacted" jsonb,
  "idempotency_record_id" uuid,
  "id" uuid PRIMARY KEY NOT NULL,
  "call_session_id" uuid NOT NULL,
  "logical_operation_id" uuid NOT NULL,
  "attempt_no" smallint NOT NULL DEFAULT 1,
  "tool_name" varchar(80) NOT NULL,
  "effect" tool_effect NOT NULL,
  "status" tool_status NOT NULL DEFAULT ('RUNNING'::tool_status),
  "context_revision" integer NOT NULL,
  "audio_epoch" integer NOT NULL,
  "request_redacted" jsonb NOT NULL,
  "started_at" timestamptz NOT NULL DEFAULT (now()),
  CONSTRAINT "agent_tool_calls_check" CHECK (((attempt_no >= 1) AND (context_revision >= 0) AND (audio_epoch >= 0)))
);

CREATE TABLE "bookings" (
  "failure_code" varchar(60),
  "id" uuid PRIMARY KEY NOT NULL,
  "booking_code" varchar(32) NOT NULL,
  "call_session_id" uuid NOT NULL,
  "customer_id" uuid NOT NULL,
  "quote_id" uuid NOT NULL,
  "selected_option_id" uuid NOT NULL,
  "confirmation_request_id" uuid NOT NULL,
  "idempotency_record_id" uuid NOT NULL,
  "status" booking_status NOT NULL,
  "fare_vnd" bigint NOT NULL,
  "dispatch_mode" dispatch_mode NOT NULL DEFAULT ('SIMULATED'::dispatch_mode),
  "dispatch_snapshot" jsonb,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now()),
  "fleet_vehicle_ref" text,
  "confirmed_at" timestamptz,
  "cancelled_at" timestamptz,
  "fleet_catalog_location" jsonb,
  CONSTRAINT "allocated_booking_confirmed" CHECK (((fleet_vehicle_ref IS NULL) OR ((status = 'CONFIRMED'::booking_status) AND (dispatch_snapshot IS NOT NULL) AND (failure_code IS NULL) AND (NOT ((dispatch_snapshot ->> 'vehicle_ref'::text) IS DISTINCT FROM fleet_vehicle_ref))))),
  CONSTRAINT "booking_catalog_location_shape" CHECK ((jsonb_typeof(fleet_catalog_location) = ANY (ARRAY['object'::text, 'null'::text]))),
  CONSTRAINT "bookings_fare_vnd_check" CHECK ((fare_vnd >= 0))
);

CREATE TABLE "call_events" (
  "message_id" uuid,
  "id" uuid PRIMARY KEY NOT NULL,
  "call_session_id" uuid NOT NULL,
  "seq" bigint NOT NULL,
  "client_event_id" uuid,
  "event_type" varchar(80) NOT NULL,
  "context_revision" integer NOT NULL,
  "audio_epoch" integer NOT NULL,
  "payload_redacted" jsonb NOT NULL,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  CONSTRAINT "call_events_check" CHECK (((seq >= 1) AND (context_revision >= 0) AND (audio_epoch >= 0)))
);

CREATE TABLE "call_sessions" (
  "ended_at" timestamptz,
  "id" uuid PRIMARY KEY NOT NULL,
  "customer_id" uuid NOT NULL,
  "status" call_status NOT NULL DEFAULT ('ACTIVE'::call_status),
  "voice_mode" voice_mode NOT NULL DEFAULT ('MOCK'::voice_mode),
  "context_revision" integer NOT NULL DEFAULT 0,
  "audio_epoch" integer NOT NULL DEFAULT 0,
  "state_snapshot" jsonb NOT NULL,
  "started_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now()),
  CONSTRAINT "call_sessions_check" CHECK (((context_revision >= 0) AND (audio_epoch >= 0)))
);

CREATE TABLE "call_voice_owners" (
  "call_id" uuid PRIMARY KEY NOT NULL,
  "actor_id" uuid NOT NULL,
  "transport" text NOT NULL,
  "owner_id" uuid NOT NULL,
  "generation" bigint NOT NULL,
  "active" boolean NOT NULL DEFAULT (true),
  "lease_expires_at" timestamptz NOT NULL,
  "worker_expires_at" timestamptz NOT NULL,
  "room_name" text,
  "dispatch_state" text NOT NULL DEFAULT ('PENDING'::text),
  "dispatch_id" text,
  "dispatch_started_at" timestamptz,
  "interrupt_requested" boolean NOT NULL DEFAULT (false),
  "interrupt_applied" boolean NOT NULL DEFAULT (false),
  "last_sweep_at" timestamptz,
  "agent_name" text,
  CONSTRAINT "call_voice_owners_check" CHECK (((transport = 'LIVEKIT'::text) = (room_name IS NOT NULL))),
  CONSTRAINT "call_voice_owners_dispatch_state_check" CHECK ((dispatch_state = ANY (ARRAY['PENDING'::text, 'SENDING'::text, 'READY'::text, 'UNKNOWN'::text, 'CLOSED'::text]))),
  CONSTRAINT "call_voice_owners_generation_check" CHECK ((generation > 0)),
  CONSTRAINT "call_voice_owners_transport_check" CHECK ((transport = ANY (ARRAY['WS'::text, 'LIVEKIT'::text])))
);

CREATE TABLE "confirmation_requests" (
  "confirmed_at" timestamptz,
  "confirmed_via" confirmation_channel,
  "confirmed_event_id" uuid,
  "presented_event_id" uuid,
  "id" uuid PRIMARY KEY NOT NULL,
  "call_session_id" uuid NOT NULL,
  "customer_id" uuid NOT NULL,
  "quote_id" uuid NOT NULL,
  "selected_option_id" uuid NOT NULL,
  "context_revision" integer NOT NULL,
  "amount_vnd" bigint NOT NULL,
  "summary_hash" varchar(64) NOT NULL,
  "status" confirmation_status NOT NULL DEFAULT ('PENDING'::confirmation_status),
  "expires_at" timestamptz NOT NULL,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "summary_text" text NOT NULL,
  "summary_version" integer NOT NULL,
  CONSTRAINT "confirmation_requests_check" CHECK (((context_revision >= 0) AND (amount_vnd >= 0)))
);

CREATE TABLE "conversation_messages" (
  "id" uuid PRIMARY KEY NOT NULL,
  "call_session_id" uuid NOT NULL,
  "speaker" speaker_role NOT NULL,
  "channel" input_channel NOT NULL,
  "turn_id" uuid NOT NULL,
  "audio_epoch" integer NOT NULL,
  "text_redacted" text NOT NULL,
  "is_final" boolean NOT NULL DEFAULT (true),
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  CONSTRAINT "conversation_messages_audio_epoch_check" CHECK ((audio_epoch >= 0))
);

CREATE TABLE "fleet_measurement_feeds" (
  "region_code" text PRIMARY KEY NOT NULL,
  "source_id" text NOT NULL,
  "captured_at" timestamptz NOT NULL,
  "content_sha256" text NOT NULL,
  "active" boolean NOT NULL
);

CREATE TABLE "fleet_vehicles" (
  "vehicle_ref" text PRIMARY KEY NOT NULL,
  "vehicle_category" text NOT NULL,
  "region_code" text NOT NULL,
  "approach_m" integer NOT NULL,
  "remaining_range_m" integer NOT NULL,
  "reserve_m" integer NOT NULL,
  "eta_s" integer NOT NULL,
  "available" boolean NOT NULL DEFAULT (true),
  "service_code" varchar(40),
  "model_code" text,
  "vehicle_label" text,
  "plate_display" text,
  "driver_display_name" text,
  "battery_pct" smallint,
  "lat" double precision,
  "lng" double precision,
  "observed_at" timestamptz,
  "observed_status" text,
  "allocated_at" timestamptz,
  CONSTRAINT "fleet_position_pair" CHECK (((lat IS NULL) = (lng IS NULL))),
  CONSTRAINT "fleet_vehicles_approach_m_check" CHECK ((approach_m >= 0)),
  CONSTRAINT "fleet_vehicles_battery_pct_check" CHECK (((battery_pct >= 0) AND (battery_pct <= 100))),
  CONSTRAINT "fleet_vehicles_eta_s_check" CHECK ((eta_s >= 0)),
  CONSTRAINT "fleet_vehicles_lat_check" CHECK (((lat >= ('-90'::integer)::double precision) AND (lat <= (90)::double precision))),
  CONSTRAINT "fleet_vehicles_lng_check" CHECK (((lng >= ('-180'::integer)::double precision) AND (lng <= (180)::double precision))),
  CONSTRAINT "fleet_vehicles_observed_status_check" CHECK ((observed_status = ANY (ARRAY['AVAILABLE'::text, 'BUSY'::text, 'CHARGING'::text, 'OFFLINE'::text]))),
  CONSTRAINT "fleet_vehicles_remaining_range_m_check" CHECK ((remaining_range_m >= 0)),
  CONSTRAINT "fleet_vehicles_reserve_m_check" CHECK ((reserve_m >= 0)),
  CONSTRAINT "fleet_vehicles_vehicle_category_check" CHECK ((vehicle_category = ANY (ARRAY['CAR'::text, 'MOTORBIKE'::text])))
);

CREATE TABLE "handoff_requests" (
  "resolved_at" timestamptz,
  "claimed_at" timestamptz,
  "assigned_operator_id" uuid,
  "id" uuid PRIMARY KEY NOT NULL,
  "call_session_id" uuid NOT NULL,
  "reason_code" varchar(60) NOT NULL,
  "status" handoff_status NOT NULL DEFAULT ('WAITING'::handoff_status),
  "context_summary" jsonb NOT NULL,
  "requested_at" timestamptz NOT NULL DEFAULT (now()),
  "shared_location" jsonb,
  "voice_invitation" jsonb
);

CREATE TABLE "idempotency_records" (
  "http_status" smallint,
  "id" uuid PRIMARY KEY NOT NULL,
  "actor_id" uuid NOT NULL,
  "operation" varchar(80) NOT NULL,
  "key" uuid NOT NULL,
  "request_hash" varchar(64) NOT NULL,
  "status" idempotency_status NOT NULL DEFAULT ('PROCESSING'::idempotency_status),
  "response_body" jsonb,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now()),
  "expires_at" timestamptz NOT NULL
);

CREATE TABLE "operator_handoff_notes" (
  "handoff_id" uuid NOT NULL,
  "note_id" uuid NOT NULL,
  "author_id" uuid NOT NULL,
  "body" text NOT NULL,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  CONSTRAINT "operator_handoff_notes_body_check" CHECK ((((length(body) >= 1) AND (length(body) <= 500)) AND (btrim(body) <> ''::text))),
  PRIMARY KEY ("handoff_id", "note_id")
);

CREATE TABLE "operator_verbal_consents" (
  "event_id" uuid PRIMARY KEY NOT NULL,
  "handoff_id" uuid NOT NULL,
  "operator_id" uuid NOT NULL,
  "customer_id" uuid NOT NULL,
  "call_session_id" uuid NOT NULL,
  "context_revision" integer NOT NULL,
  "purpose" text NOT NULL,
  "summary_hash" varchar(64) NOT NULL,
  "route_snapshot" jsonb,
  "confirmation_request_id" uuid,
  "attested_at" timestamptz NOT NULL,
  CONSTRAINT "operator_verbal_consents_check" CHECK ((((purpose = 'ROUTE'::text) AND (route_snapshot IS NOT NULL) AND (confirmation_request_id IS NULL)) OR ((purpose = 'BOOKING'::text) AND (route_snapshot IS NULL) AND (confirmation_request_id IS NOT NULL))))
);

CREATE TABLE "phone_otp_challenges" (
  "id" uuid PRIMARY KEY NOT NULL,
  "issuer" text NOT NULL,
  "phone_hash" text NOT NULL,
  "client_hash" text NOT NULL,
  "created_at" timestamptz NOT NULL DEFAULT (clock_timestamp()),
  "expires_at" timestamptz NOT NULL,
  "attempts" smallint NOT NULL DEFAULT 0,
  "session_info" text,
  CONSTRAINT "phone_otp_challenges_attempts_check" CHECK (((attempts >= 0) AND (attempts <= 5)))
);

CREATE TABLE "pricing_policies" (
  "expires_at" timestamptz,
  "source_url" text,
  "id" uuid PRIMARY KEY NOT NULL,
  "service_type_id" uuid NOT NULL,
  "version" varchar(40) NOT NULL,
  "region_code" varchar(40) NOT NULL,
  "basis" fare_basis NOT NULL DEFAULT ('PROJECT_DEMO'::fare_basis),
  "rules" jsonb NOT NULL,
  "effective_at" timestamptz NOT NULL,
  "is_active" boolean NOT NULL DEFAULT (true),
  "created_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "quote_options" (
  "id" uuid PRIMARY KEY NOT NULL,
  "quote_id" uuid NOT NULL,
  "service_type_id" uuid NOT NULL,
  "pricing_policy_id" uuid NOT NULL,
  "rank" smallint NOT NULL,
  "fare_vnd" bigint NOT NULL,
  "eta_s" integer NOT NULL,
  "vehicle_ready" boolean NOT NULL,
  "fare_breakdown" jsonb NOT NULL,
  "fare_basis" fare_basis NOT NULL,
  "pricing_policy_version" varchar(40) NOT NULL,
  "vehicle_category" text NOT NULL DEFAULT ('CAR'::text),
  "route_metrics" jsonb NOT NULL,
  CONSTRAINT "quote_options_check1" CHECK ((((vehicle_category = 'CAR'::text) AND ((route_metrics ->> 'travel_mode'::text) = 'DRIVE'::text)) OR ((vehicle_category = 'MOTORBIKE'::text) AND ((route_metrics ->> 'travel_mode'::text) = 'TWO_WHEELER'::text)))),
  CONSTRAINT "quote_options_rank_fare_eta" CHECK ((((rank >= 1) AND (rank <= 4)) AND (fare_vnd >= 0) AND (eta_s >= 0))),
  CONSTRAINT "quote_options_vehicle_category_check" CHECK ((vehicle_category = ANY (ARRAY['CAR'::text, 'MOTORBIKE'::text])))
);

CREATE TABLE "quotes" (
  "id" uuid PRIMARY KEY NOT NULL,
  "call_session_id" uuid NOT NULL,
  "customer_id" uuid NOT NULL,
  "status" quote_status NOT NULL DEFAULT ('READY'::quote_status),
  "basis" fare_basis NOT NULL DEFAULT ('PROJECT_DEMO'::fare_basis),
  "context_revision" integer NOT NULL,
  "pickup" jsonb NOT NULL,
  "dropoff" jsonb NOT NULL,
  "distance_m" integer NOT NULL,
  "duration_s" integer NOT NULL,
  "expires_at" timestamptz NOT NULL,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "booking_for" text NOT NULL DEFAULT ('SELF'::text),
  "availability" jsonb,
  CONSTRAINT "quotes_booking_for_check" CHECK ((booking_for = ANY (ARRAY['SELF'::text, 'OTHER'::text]))),
  CONSTRAINT "quotes_check" CHECK (((context_revision >= 0) AND (distance_m >= 0) AND (duration_s >= 0)))
);

CREATE TABLE "service_types" (
  "id" uuid PRIMARY KEY NOT NULL,
  "code" varchar(40) NOT NULL,
  "display_name" varchar(120) NOT NULL,
  "enabled" boolean NOT NULL DEFAULT (true),
  "sort_order" smallint NOT NULL DEFAULT 0,
  "vehicle_category" text NOT NULL DEFAULT ('CAR'::text),
  "travel_mode" text NOT NULL DEFAULT ('DRIVE'::text),
  CONSTRAINT "service_types_check" CHECK ((((vehicle_category = 'CAR'::text) AND (travel_mode = 'DRIVE'::text)) OR ((vehicle_category = 'MOTORBIKE'::text) AND (travel_mode = 'TWO_WHEELER'::text))))
);

CREATE TABLE "users" (
  "id" uuid PRIMARY KEY NOT NULL,
  "email" varchar(254),
  "password_hash" text,
  "display_name" varchar(120) NOT NULL,
  "role" user_role NOT NULL,
  "status" user_status NOT NULL DEFAULT ('ACTIVE'::user_status),
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now()),
  "phone_issuer" text,
  "phone_subject" text,
  "email_otp_address" text,
  "email_otp_verified_at" timestamptz,
  "avatar_url" varchar(2048),
  CONSTRAINT "users_complete_identity" CHECK ((((email IS NULL) = (password_hash IS NULL)) AND ((phone_issuer IS NULL) = (phone_subject IS NULL)) AND ((email IS NOT NULL) OR (phone_subject IS NOT NULL) OR (email_otp_address IS NOT NULL)))),
  CONSTRAINT "users_email_otp_normalized" CHECK ((((email_otp_verified_at IS NULL) OR (email_otp_address IS NOT NULL)) AND ((email_otp_address IS NULL) OR ((phone_subject IS NULL) AND (email_otp_address = lower(btrim(email_otp_address))) AND ((length(email_otp_address) >= 3) AND (length(email_otp_address) <= 254)) AND (length(email_otp_address) = octet_length(email_otp_address))))))
);

CREATE TABLE "voice_cleanup_counters" (
  "name" text PRIMARY KEY NOT NULL,
  "value" bigint NOT NULL DEFAULT 0,
  CONSTRAINT "voice_cleanup_counters_name_check" CHECK ((name = ANY (ARRAY['automatic_attempts_reserved'::text, 'manual_attempts_reserved'::text, 'cleanup_failed'::text, 'absence_verified'::text, 'quarantine_entered'::text, 'manual_resolved'::text, 'late_reschedules_after_quarantine'::text, 'details_compacted_unresolved'::text, 'details_compacted_resolved'::text, 'manual_record_restored'::text, 'shutdown_deferred'::text]))),
  CONSTRAINT "voice_cleanup_counters_value_check" CHECK ((value >= 0))
);

CREATE TABLE "voice_room_cleanup" (
  "room_name" text PRIMARY KEY NOT NULL,
  "not_before" timestamptz NOT NULL DEFAULT (now()),
  "attempts" integer NOT NULL DEFAULT 0,
  "claim_id" uuid,
  "claim_until" timestamptz,
  "uncertain" boolean NOT NULL DEFAULT (false),
  "automation_attempts" integer NOT NULL DEFAULT 0,
  "manual_rechecks" integer NOT NULL DEFAULT 0,
  "quarantined_at" timestamptz,
  "last_checked_at" timestamptz,
  "last_outcome" text,
  "resolved_at" timestamptz,
  CONSTRAINT "voice_room_cleanup_automation_attempts_check" CHECK ((automation_attempts >= 0)),
  CONSTRAINT "voice_room_cleanup_last_outcome_check" CHECK ((last_outcome = ANY (ARRAY['REMOVED'::text, 'FAILED'::text, 'RESCHEDULED'::text]))),
  CONSTRAINT "voice_room_cleanup_manual_rechecks_check" CHECK ((manual_rechecks >= 0))
);

CREATE TABLE "voice_session_ids" (
  "id" uuid PRIMARY KEY NOT NULL,
  "call_id" uuid NOT NULL,
  "cleanup_disposition" text,
  CONSTRAINT "voice_session_ids_cleanup_disposition_check" CHECK ((cleanup_disposition = ANY (ARRAY['QUARANTINED'::text, 'RESOLVED'::text])))
);

CREATE TABLE "web_sessions" (
  "id" uuid PRIMARY KEY NOT NULL,
  "user_id" uuid NOT NULL,
  "cookie_digest" bytea NOT NULL,
  "expires_at" timestamptz NOT NULL
);

CREATE UNIQUE INDEX "agent_tool_calls_call_session_id_logical_operation_id_attem_idx" ON "agent_tool_calls" ("call_session_id", "logical_operation_id", "attempt_no");

CREATE INDEX "agent_tool_calls_call_session_id_started_at_idx" ON "agent_tool_calls" ("call_session_id", "started_at");

CREATE UNIQUE INDEX "active_booking_per_call" ON "bookings" ("call_session_id");

CREATE UNIQUE INDEX "bookings_booking_code_key" ON "bookings" ("booking_code");

CREATE UNIQUE INDEX "bookings_confirmation_request_id_key" ON "bookings" ("confirmation_request_id");

CREATE INDEX "bookings_customer_id_created_at_idx" ON "bookings" ("customer_id", "created_at");

CREATE UNIQUE INDEX "bookings_fleet_vehicle_ref_key" ON "bookings" ("fleet_vehicle_ref");

CREATE UNIQUE INDEX "bookings_idempotency_record_id_key" ON "bookings" ("idempotency_record_id");

CREATE UNIQUE INDEX "bookings_quote_id_key" ON "bookings" ("quote_id");

CREATE INDEX "bookings_status_created_at_idx" ON "bookings" ("status", "created_at");

CREATE UNIQUE INDEX "call_events_call_session_id_client_event_id_idx" ON "call_events" ("call_session_id", "client_event_id");

CREATE UNIQUE INDEX "call_events_call_session_id_seq_idx" ON "call_events" ("call_session_id", "seq");

CREATE UNIQUE INDEX "call_events_id_call_session_id_idx" ON "call_events" ("id", "call_session_id");

CREATE INDEX "call_sessions_customer_id_started_at_idx" ON "call_sessions" ("customer_id", "started_at");

CREATE UNIQUE INDEX "call_sessions_id_customer_id_idx" ON "call_sessions" ("id", "customer_id");

CREATE UNIQUE INDEX "call_voice_owners_owner_id_key" ON "call_voice_owners" ("owner_id");

CREATE INDEX "confirmation_requests_call_session_id_created_at_idx" ON "confirmation_requests" ("call_session_id", "created_at");

CREATE UNIQUE INDEX "confirmation_requests_id_quote_id_selected_option_id_idx" ON "confirmation_requests" ("id", "quote_id", "selected_option_id");

CREATE INDEX "conversation_messages_call_session_id_created_at_idx" ON "conversation_messages" ("call_session_id", "created_at");

CREATE UNIQUE INDEX "conversation_messages_id_call_session_id_idx" ON "conversation_messages" ("id", "call_session_id");

CREATE INDEX "fleet_available_order" ON "fleet_vehicles" ("region_code", "vehicle_category", "approach_m", "vehicle_ref");

CREATE INDEX "fleet_available_service_order" ON "fleet_vehicles" ("region_code", "service_code", "approach_m", "vehicle_ref");

CREATE UNIQUE INDEX "active_handoff_per_call" ON "handoff_requests" ("call_session_id");

CREATE INDEX "handoff_operator_claimed_page" ON "handoff_requests" ("assigned_operator_id", "claimed_at" DESC, "id" DESC);

CREATE INDEX "handoff_operator_resolved_page" ON "handoff_requests" ("assigned_operator_id", "resolved_at" DESC, "id" DESC);

CREATE INDEX "handoff_requests_status_requested_at_idx" ON "handoff_requests" ("status", "requested_at");

CREATE UNIQUE INDEX "idempotency_records_actor_id_operation_key_idx" ON "idempotency_records" ("actor_id", "operation", "key");

CREATE INDEX "operator_handoff_notes_page" ON "operator_handoff_notes" ("handoff_id", "created_at" DESC, "note_id" DESC);

CREATE UNIQUE INDEX "operator_verbal_consent_handoff_route_revision" ON "operator_verbal_consents" ("handoff_id", "context_revision");

CREATE UNIQUE INDEX "operator_verbal_consents_confirmation_request_id_key" ON "operator_verbal_consents" ("confirmation_request_id");

CREATE INDEX "phone_otp_client" ON "phone_otp_challenges" ("issuer", "client_hash", "created_at");

CREATE INDEX "phone_otp_created" ON "phone_otp_challenges" ("created_at");

CREATE INDEX "phone_otp_phone" ON "phone_otp_challenges" ("issuer", "phone_hash", "created_at");

CREATE UNIQUE INDEX "pricing_policies_service_type_id_region_code_version_idx" ON "pricing_policies" ("service_type_id", "region_code", "version");

CREATE UNIQUE INDEX "quote_options_id_quote_id_idx" ON "quote_options" ("id", "quote_id");

CREATE UNIQUE INDEX "quote_options_quote_id_rank_idx" ON "quote_options" ("quote_id", "rank");

CREATE INDEX "quotes_call_session_id_created_at_idx" ON "quotes" ("call_session_id", "created_at");

CREATE UNIQUE INDEX "quotes_id_call_session_id_customer_id_idx" ON "quotes" ("id", "call_session_id", "customer_id");

CREATE UNIQUE INDEX "service_types_code_key" ON "service_types" ("code");

CREATE UNIQUE INDEX "users_email_key" ON "users" ("email");

CREATE UNIQUE INDEX "users_email_otp_identity" ON "users" ("email_otp_address");

CREATE INDEX "users_legacy_email_normalized" ON "users" ((lower(btrim(email::text COLLATE "C", ' \t\n\r\f\v'::text))));

CREATE UNIQUE INDEX "users_phone_identity" ON "users" ("phone_issuer", "phone_subject");

CREATE INDEX "voice_cleanup_eligible" ON "voice_room_cleanup" ("not_before", "room_name");

CREATE UNIQUE INDEX "web_sessions_cookie_digest_key" ON "web_sessions" ("cookie_digest");

CREATE INDEX "web_sessions_expiry" ON "web_sessions" ("expires_at");

CREATE INDEX "web_sessions_user" ON "web_sessions" ("user_id");

COMMENT ON TABLE "agent_tool_calls" IS 'Trace từng lần gọi tool của agent. Không phải nguồn sự thật của booking.';

COMMENT ON TABLE "bookings" IS 'Booking CONFIRMED cùng phân bổ xe. 017 hủy chuyến, 018 vị trí catalog của xe. Mỗi cuộc gọi một booking đang hiệu lực.';

COMMENT ON TABLE "call_events" IS 'Sự kiện điều khiển và kiểm toán, seq tăng do server cấp. Không lưu chunk audio.';

COMMENT ON TABLE "call_sessions" IS 'Một phiên gọi của một khách. context_revision và audio_epoch là hàng rào chống kết quả cũ. Không lưu audio.';

COMMENT ON TABLE "call_voice_owners" IS 'Tối đa một owner transport mỗi cuộc gọi (019, 020, 021): WS hoặc LIVEKIT, generation, lease, dispatch_state, cờ interrupt.';

COMMENT ON TABLE "confirmation_requests" IS 'Yêu cầu khách chấp thuận một option. summary_text bất biến; chuyển CONFIRMED cùng giao dịch tạo booking.';

COMMENT ON TABLE "conversation_messages" IS 'Transcript đã che (text_redacted). Chỉ bản final làm bằng chứng.';

COMMENT ON TABLE "fleet_measurement_feeds" IS 'Nguồn dữ liệu đo đội xe theo vùng (013), nhận diện bằng content_sha256.';

COMMENT ON TABLE "fleet_vehicles" IS 'Đội xe mô phỏng (005, 008, 013): vị trí, pin, trạng thái quan sát theo feed đo đạc.';

COMMENT ON TABLE "handoff_requests" IS 'Yêu cầu chuyển tổng đài viên. 011 thêm shared_location, 012 thêm voice_invitation. Một yêu cầu WAITING/CLAIMED mỗi cuộc gọi.';

COMMENT ON TABLE "idempotency_records" IS 'Actor + operation + key là danh tính request. Retry khác payload trả xung đột.';

COMMENT ON TABLE "operator_handoff_notes" IS 'Ghi chú của tổng đài viên theo ca (010), phân trang bằng (handoff_id, created_at, note_id).';

COMMENT ON TABLE "operator_verbal_consents" IS 'Lần đồng ý bằng lời do tổng đài viên ghi nhận (014, 015): purpose ROUTE hoặc BOOKING, gắn với call_events.';

COMMENT ON TABLE "phone_otp_challenges" IS 'Challenge OTP điện thoại (004). Chỉ lưu hash số điện thoại và client; session_info xóa sau khi dùng.';

COMMENT ON TABLE "pricing_policies" IS 'Biểu giá có phiên bản. Không ghi đè policy đã dùng, tạo version mới. LLM không ghi giá.';

COMMENT ON TABLE "quote_options" IS 'Một lựa chọn trong quote. 002 snapshot giá, 003 loại xe và route_metrics, 009 rank 1..4. Không giữ chỗ xe.';

COMMENT ON TABLE "quotes" IS 'Snapshot hành trình đã xác nhận. 009: tối đa 4 phương án. Đổi route làm quote INVALIDATED.';

COMMENT ON TABLE "service_types" IS 'Loại xe cho báo giá. 003 thêm vehicle_category/travel_mode; 008 là khóa tham chiếu của fleet_vehicles.service_code.';

COMMENT ON TABLE "users" IS 'Khách và tổng đài viên. Danh tính: email seed (dev), SMS phone_issuer+subject, hoặc email OTP (006). Không cho client tự cấp vai trò.';

COMMENT ON COLUMN "users"."email_otp_address" IS 'COLLATE "C"';

COMMENT ON TABLE "voice_cleanup_counters" IS 'Bộ đếm vận hành của hàng đợi dọn phòng (021), tên được CHECK giới hạn.';

COMMENT ON TABLE "voice_room_cleanup" IS 'Hàng đợi dọn phòng SFU (019, 020, 021): claim, lùi thời gian, quarantine, kết quả lần cuối.';

COMMENT ON TABLE "voice_session_ids" IS 'Mọi UUID phiên thoại đã dùng (019) nên request_id không dùng lại; 021 thêm cleanup_disposition.';

COMMENT ON TABLE "web_sessions" IS 'Phiên web thu hồi được (007). Chỉ lưu digest của cookie, không lưu cookie.';

ALTER TABLE "agent_tool_calls" ADD CONSTRAINT "tool_call" FOREIGN KEY ("call_session_id") REFERENCES "call_sessions" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "agent_tool_calls" ADD CONSTRAINT "tool_idempotency" FOREIGN KEY ("idempotency_record_id") REFERENCES "idempotency_records" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "bookings" ADD CONSTRAINT "booking_confirmation_selection" FOREIGN KEY ("confirmation_request_id", "quote_id", "selected_option_id") REFERENCES "confirmation_requests" ("id", "quote_id", "selected_option_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "bookings" ADD CONSTRAINT "booking_idempotency" FOREIGN KEY ("idempotency_record_id") REFERENCES "idempotency_records" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "bookings" ADD CONSTRAINT "booking_option_quote" FOREIGN KEY ("selected_option_id", "quote_id") REFERENCES "quote_options" ("id", "quote_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "bookings" ADD CONSTRAINT "booking_quote_owner" FOREIGN KEY ("quote_id", "call_session_id", "customer_id") REFERENCES "quotes" ("id", "call_session_id", "customer_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "bookings" ADD CONSTRAINT "bookings_fleet_vehicle_ref_fkey" FOREIGN KEY ("fleet_vehicle_ref") REFERENCES "fleet_vehicles" ("vehicle_ref") ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "call_events" ADD CONSTRAINT "event_call" FOREIGN KEY ("call_session_id") REFERENCES "call_sessions" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "call_events" ADD CONSTRAINT "event_message_same_call" FOREIGN KEY ("message_id", "call_session_id") REFERENCES "conversation_messages" ("id", "call_session_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "call_sessions" ADD CONSTRAINT "call_customer" FOREIGN KEY ("customer_id") REFERENCES "users" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "call_voice_owners" ADD CONSTRAINT "call_voice_owners_actor_id_fkey" FOREIGN KEY ("actor_id") REFERENCES "users" ("id") ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "call_voice_owners" ADD CONSTRAINT "call_voice_owners_call_id_fkey" FOREIGN KEY ("call_id") REFERENCES "call_sessions" ("id") ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "confirmation_requests" ADD CONSTRAINT "confirmation_evidence" FOREIGN KEY ("confirmed_event_id", "call_session_id") REFERENCES "call_events" ("id", "call_session_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "confirmation_requests" ADD CONSTRAINT "confirmation_option_quote" FOREIGN KEY ("selected_option_id", "quote_id") REFERENCES "quote_options" ("id", "quote_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "confirmation_requests" ADD CONSTRAINT "confirmation_presentation" FOREIGN KEY ("presented_event_id", "call_session_id") REFERENCES "call_events" ("id", "call_session_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "confirmation_requests" ADD CONSTRAINT "confirmation_quote_owner" FOREIGN KEY ("quote_id", "call_session_id", "customer_id") REFERENCES "quotes" ("id", "call_session_id", "customer_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "conversation_messages" ADD CONSTRAINT "message_call" FOREIGN KEY ("call_session_id") REFERENCES "call_sessions" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "fleet_vehicles" ADD CONSTRAINT "fleet_vehicles_service_code_fkey" FOREIGN KEY ("service_code") REFERENCES "service_types" ("code") ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "handoff_requests" ADD CONSTRAINT "handoff_call" FOREIGN KEY ("call_session_id") REFERENCES "call_sessions" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "handoff_requests" ADD CONSTRAINT "handoff_operator" FOREIGN KEY ("assigned_operator_id") REFERENCES "users" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "idempotency_records" ADD CONSTRAINT "idempotency_actor" FOREIGN KEY ("actor_id") REFERENCES "users" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "operator_handoff_notes" ADD CONSTRAINT "operator_handoff_notes_author_id_fkey" FOREIGN KEY ("author_id") REFERENCES "users" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "operator_handoff_notes" ADD CONSTRAINT "operator_handoff_notes_handoff_id_fkey" FOREIGN KEY ("handoff_id") REFERENCES "handoff_requests" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "operator_verbal_consents" ADD CONSTRAINT "operator_verbal_consents_call_session_id_fkey" FOREIGN KEY ("call_session_id") REFERENCES "call_sessions" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "operator_verbal_consents" ADD CONSTRAINT "operator_verbal_consents_confirmation_request_id_fkey" FOREIGN KEY ("confirmation_request_id") REFERENCES "confirmation_requests" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "operator_verbal_consents" ADD CONSTRAINT "operator_verbal_consents_customer_id_fkey" FOREIGN KEY ("customer_id") REFERENCES "users" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "operator_verbal_consents" ADD CONSTRAINT "operator_verbal_consents_event_id_fkey" FOREIGN KEY ("event_id") REFERENCES "call_events" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "operator_verbal_consents" ADD CONSTRAINT "operator_verbal_consents_handoff_id_fkey" FOREIGN KEY ("handoff_id") REFERENCES "handoff_requests" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "operator_verbal_consents" ADD CONSTRAINT "operator_verbal_consents_operator_id_fkey" FOREIGN KEY ("operator_id") REFERENCES "users" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "pricing_policies" ADD CONSTRAINT "policy_service" FOREIGN KEY ("service_type_id") REFERENCES "service_types" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "quote_options" ADD CONSTRAINT "option_policy" FOREIGN KEY ("pricing_policy_id") REFERENCES "pricing_policies" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "quote_options" ADD CONSTRAINT "option_quote" FOREIGN KEY ("quote_id") REFERENCES "quotes" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "quote_options" ADD CONSTRAINT "option_service" FOREIGN KEY ("service_type_id") REFERENCES "service_types" ("id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "quotes" ADD CONSTRAINT "quote_call_owner" FOREIGN KEY ("call_session_id", "customer_id") REFERENCES "call_sessions" ("id", "customer_id") ON DELETE RESTRICT ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "voice_session_ids" ADD CONSTRAINT "voice_session_ids_call_id_fkey" FOREIGN KEY ("call_id") REFERENCES "call_sessions" ("id") ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "web_sessions" ADD CONSTRAINT "web_sessions_user_id_fkey" FOREIGN KEY ("user_id") REFERENCES "users" ("id") ON DELETE CASCADE ON UPDATE NO ACTION DEFERRABLE INITIALLY IMMEDIATE;
