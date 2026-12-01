
-- =========================================
-- CAMPUS CONNECT - DATABASE SCHEMA
-- PostgreSQL
-- =========================================

-- Drop existing tables in dependency order
DROP TABLE IF EXISTS rsvps;
DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS users;


-- =========================================
-- 1. USERS TABLE
-- =========================================

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT,
    role TEXT NOT NULL DEFAULT 'student'
        CHECK (role IN ('student', 'admin'))
);

-- =========================================
-- 2. EVENTS TABLE
-- =========================================

CREATE TABLE events (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    club TEXT NOT NULL,

    category TEXT NOT NULL
        CHECK (category IN ('Tech', 'Cultural', 'Sports')),

    event_date DATE NOT NULL,

    seats INTEGER NOT NULL
        CHECK (seats > 0),

    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);


-- =========================================
-- 3. RSVPS TABLE
-- =========================================

CREATE TABLE rsvps (
    id SERIAL PRIMARY KEY,

    user_id INTEGER NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    event_id INTEGER NOT NULL
        REFERENCES events(id)
        ON DELETE CASCADE,

    created_at TIMESTAMP NOT NULL DEFAULT NOW(),

    -- A user can register only once for an event
    CONSTRAINT unique_user_event
        UNIQUE (user_id, event_id)
);


-- =========================================
-- 4. INDEXES
-- =========================================

CREATE INDEX idx_rsvps_user_id
ON rsvps(user_id);

CREATE INDEX idx_rsvps_event_id
ON rsvps(event_id);

CREATE INDEX idx_events_date
ON events(event_date);


-- =========================================
-- SCHEMA CREATED SUCCESSFULLY
-- =========================================
