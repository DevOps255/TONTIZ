CREATE TABLE IF NOT EXISTS users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL UNIQUE, password bytea NOT NULL, salt bytea NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash text PRIMARY KEY, user_id bigint NOT NULL REFERENCES users,
    expires_at timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS groups (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_id bigint NOT NULL REFERENCES users, name text NOT NULL,
    amount bigint NOT NULL CHECK (amount > 0));
CREATE TABLE IF NOT EXISTS members (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    group_id bigint NOT NULL REFERENCES groups, name text NOT NULL);
-- Append-only ledger: corrections are new rows, never updates.
-- A member's position in the group gives the round in which they are paid out.
CREATE TABLE IF NOT EXISTS ledger (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    provider_ref text NOT NULL UNIQUE, member_id bigint NOT NULL REFERENCES members,
    round int NOT NULL CHECK (round > 0), amount bigint NOT NULL CHECK (amount <> 0),
    created_at timestamptz NOT NULL DEFAULT now());
CREATE OR REPLACE FUNCTION forbid_change() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN RAISE EXCEPTION 'ledger is append-only'; END $$;
CREATE OR REPLACE TRIGGER ledger_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON ledger
    FOR EACH STATEMENT EXECUTE FUNCTION forbid_change();
CREATE TABLE IF NOT EXISTS payouts (
    group_id bigint NOT NULL REFERENCES groups, round int NOT NULL,
    paid_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (group_id, round));
CREATE TABLE IF NOT EXISTS login_attempts (
    email text NOT NULL, at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS login_attempts_email ON login_attempts (email, at);
ALTER TABLE ledger ADD COLUMN IF NOT EXISTS method text NOT NULL DEFAULT 'webhook';
CREATE TABLE IF NOT EXISTS ai_calls (
    user_id bigint NOT NULL REFERENCES users, at timestamptz NOT NULL DEFAULT now());
