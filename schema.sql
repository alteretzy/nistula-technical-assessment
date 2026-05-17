-- ============================================================
-- Nistula Unified Messaging Platform — PostgreSQL Schema
-- ============================================================

-- Hardest Design Decision:
-- Identity resolution across channels. If a guest messages on WhatsApp and
-- later books via Airbnb, a naive schema creates two separate guest profiles
-- and splits their conversation history. The fix is to separate the core
-- `guests` table from a `guest_identities` table. Multiple channel identifiers
-- (phone number, Airbnb token, booking.com ID, etc.) can all map to a single
-- master guest record. The UNIQUE constraint on (channel, channel_user_id)
-- prevents accidental duplicate identity rows and makes upsert logic clean.


-- One record per real-world guest, regardless of how many channels they use.
CREATE TABLE guests (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name       VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);


-- Links each channel-specific identifier back to a master guest record.
-- e.g. channel='whatsapp', channel_user_id='+919876543210'
--      channel='airbnb',   channel_user_id='airbnb_token_abc123'
CREATE TABLE guest_identities (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id        UUID NOT NULL REFERENCES guests(id) ON DELETE CASCADE,
    channel         VARCHAR(50)  NOT NULL,
    channel_user_id VARCHAR(255) NOT NULL,
    created_at      TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (channel, channel_user_id)
);


-- One row per booking. A guest can have multiple reservations over time.
CREATE TABLE reservations (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id    UUID NOT NULL REFERENCES guests(id),
    booking_ref VARCHAR(100) UNIQUE NOT NULL,
    property_id VARCHAR(100) NOT NULL,
    check_in    DATE,
    check_out   DATE,
    created_at  TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);


-- A conversation groups all messages for a single guest interaction.
-- It is linked to a guest and optionally to a reservation (pre-sales
-- enquiries may not have a reservation yet).
CREATE TABLE conversations (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id       UUID NOT NULL REFERENCES guests(id),
    reservation_id UUID REFERENCES reservations(id),
    created_at     TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);


-- Every message across every channel lives in this single table.
-- The direction column distinguishes guest messages (inbound) from
-- replies sent by the platform (outbound).
-- AI metadata columns are only populated for inbound messages.
CREATE TABLE messages (
    id              UUID PRIMARY KEY,
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    channel         VARCHAR(50)  NOT NULL,
    direction       VARCHAR(20)  NOT NULL CHECK (direction IN ('inbound', 'outbound')),
    content         TEXT         NOT NULL,

    -- AI classification — populated for inbound messages only
    query_type       VARCHAR(50),
    confidence_score DECIMAL(3,2),

    -- Audit trail for how the outbound reply was handled
    ai_drafted   BOOLEAN NOT NULL DEFAULT FALSE,
    agent_edited BOOLEAN NOT NULL DEFAULT FALSE,
    auto_sent    BOOLEAN NOT NULL DEFAULT FALSE,

    sent_at    TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================
-- Indexes
-- ============================================================

-- Fast lookup of all messages in a conversation (used constantly by the UI)
CREATE INDEX idx_messages_conversation ON messages(conversation_id);

-- Fast identity resolution when a new message arrives from a known channel
CREATE INDEX idx_identities_lookup ON guest_identities(channel, channel_user_id);

-- Supports ops dashboard queries like: "all complaints at Villa B1 this month"
CREATE INDEX idx_messages_query_type ON messages(query_type);
