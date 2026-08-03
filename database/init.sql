CREATE TABLE IF NOT EXISTS calls (
    id SERIAL PRIMARY KEY,
    prospect_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    company VARCHAR(150),
    setter VARCHAR(100) NOT NULL,
    call_datetime TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    initial_notes TEXT,

    audio_filename VARCHAR(255),
    audio_path TEXT,
    audio_mime_type VARCHAR(100),
    audio_size_bytes BIGINT,
    audio_duration_seconds DOUBLE PRECISION,
    transcription TEXT,

    ai_summary TEXT,
    crm_summary TEXT,
    ai_json JSONB,
    ai_score INTEGER,
    ai_diagnosis VARCHAR(150),
    analysis_date TIMESTAMP,

    status VARCHAR(30) NOT NULL DEFAULT 'registered',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
