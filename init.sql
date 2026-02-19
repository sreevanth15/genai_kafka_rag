-- Samsung Prism Event Tracking Database Schema

-- Raw events table
CREATE TABLE IF NOT EXISTS raw_events (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100) UNIQUE NOT NULL,
    user_id VARCHAR(100),
    action_type VARCHAR(50),
    ip_address VARCHAR(50),
    location VARCHAR(100),
    device VARCHAR(50),
    content TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    raw_data JSONB
);

-- Tagged events table
CREATE TABLE IF NOT EXISTS tagged_events (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100) REFERENCES raw_events(event_id) ON DELETE CASCADE,
    tags TEXT[],
    confidence FLOAT,
    tagging_method VARCHAR(20),
    search_score FLOAT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Alerts table
CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100),
    alert_type VARCHAR(50),
    severity VARCHAR(20),
    message TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMP
);

-- Feedback table for continuous improvement
CREATE TABLE IF NOT EXISTS feedback (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100) REFERENCES raw_events(event_id),
    original_tag VARCHAR(50),
    corrected_tag VARCHAR(50),
    corrected_by VARCHAR(100),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Performance indexes
CREATE INDEX IF NOT EXISTS idx_tags ON tagged_events USING GIN(tags);
CREATE INDEX IF NOT EXISTS idx_timestamp ON raw_events(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_user_id ON raw_events(user_id);
CREATE INDEX IF NOT EXISTS idx_action_type ON raw_events(action_type);
CREATE INDEX IF NOT EXISTS idx_alert_timestamp ON alerts(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_unresolved_alerts ON alerts(resolved) WHERE resolved = FALSE;
CREATE INDEX IF NOT EXISTS idx_event_id ON tagged_events(event_id);

-- Views for analytics
CREATE OR REPLACE VIEW event_stats AS
SELECT 
    COUNT(*) as total_events,
    COUNT(DISTINCT user_id) as unique_users,
    COUNT(DISTINCT action_type) as event_types,
    MAX(timestamp) as last_event_time,
    MIN(timestamp) as first_event_time
FROM raw_events;

CREATE OR REPLACE VIEW tag_distribution AS
SELECT 
    unnest(tags) as tag,
    COUNT(*) as count,
    ROUND(AVG(confidence)::numeric, 2) as avg_confidence,
    tagging_method
FROM tagged_events
GROUP BY tag, tagging_method
ORDER BY count DESC;

CREATE OR REPLACE VIEW alert_summary AS
SELECT 
    alert_type,
    severity,
    COUNT(*) as count,
    COUNT(*) FILTER (WHERE resolved = FALSE) as unresolved,
    MAX(timestamp) as last_occurrence
FROM alerts
GROUP BY alert_type, severity
ORDER BY count DESC;
