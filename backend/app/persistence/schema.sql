-- SQLite schema for the Portuguese novel reader.
-- Field rules follow specs/001-portuguese-novel-reader/data-model.md.
-- Every statement is idempotent so the schema can run on each start.

-- ReaderPreference: a single row.
CREATE TABLE IF NOT EXISTS reader_preference (
    id    INTEGER PRIMARY KEY CHECK (id = 1),
    theme TEXT NOT NULL DEFAULT 'light' CHECK (theme IN ('light', 'night'))
);

INSERT OR IGNORE INTO reader_preference (id, theme) VALUES (1, 'light');

-- Work: one row per source_url.
CREATE TABLE IF NOT EXISTS work (
    id         TEXT PRIMARY KEY,
    source_url TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

-- Chapter: order_index starts at 0 and is unique inside the work.
CREATE TABLE IF NOT EXISTS chapter (
    id          TEXT PRIMARY KEY,
    work_id     TEXT NOT NULL REFERENCES work (id) ON DELETE CASCADE,
    source_url  TEXT NOT NULL,
    title       TEXT NOT NULL,
    order_index INTEGER NOT NULL CHECK (order_index >= 0),
    UNIQUE (work_id, order_index)
);

-- ChapterSource: text extracted from the chapter page, one per chapter.
CREATE TABLE IF NOT EXISTS chapter_source (
    chapter_id    TEXT PRIMARY KEY REFERENCES chapter (id) ON DELETE CASCADE,
    text          TEXT NOT NULL,
    content_hash  TEXT NOT NULL,
    is_portuguese INTEGER NOT NULL CHECK (is_portuguese IN (0, 1)),
    fetched_at    TEXT NOT NULL
);

-- Reading: the current Portuguese text of a chapter.
-- paragraphs is a JSON array of strings, in reading order.
-- prompt_version is NULL when the source was already Portuguese.
CREATE TABLE IF NOT EXISTS reading (
    chapter_id     TEXT PRIMARY KEY REFERENCES chapter (id) ON DELETE CASCADE,
    paragraphs     TEXT NOT NULL CHECK (json_valid(paragraphs)),
    prompt_version TEXT,
    source_hash    TEXT NOT NULL,
    created_at     TEXT NOT NULL
);

-- GlossaryEntry: one Portuguese form per source form inside a work.
CREATE TABLE IF NOT EXISTS glossary_entry (
    work_id         TEXT NOT NULL REFERENCES work (id) ON DELETE CASCADE,
    source_form     TEXT NOT NULL,
    portuguese_form TEXT NOT NULL,
    original_shown  INTEGER NOT NULL DEFAULT 0 CHECK (original_shown IN (0, 1)),
    PRIMARY KEY (work_id, source_form)
);

-- ReadingPosition: one per work. paragraph_index is clamped by the domain
-- to the last stored paragraph.
CREATE TABLE IF NOT EXISTS reading_position (
    work_id         TEXT PRIMARY KEY REFERENCES work (id) ON DELETE CASCADE,
    chapter_id      TEXT NOT NULL REFERENCES chapter (id) ON DELETE CASCADE,
    paragraph_index INTEGER NOT NULL CHECK (paragraph_index >= 0)
);

-- Discovery: one title lookup. It never creates a work.
CREATE TABLE IF NOT EXISTS discovery (
    id              TEXT PRIMARY KEY,
    typed_title     TEXT NOT NULL,
    target_language TEXT NOT NULL CHECK (target_language IN ('ja', 'ko')),
    outcome         TEXT NOT NULL CHECK (
        outcome IN ('single', 'ambiguous', 'unrecognized', 'no_published_title', 'empty_title')
    ),
    prompt_version  TEXT
);

-- DiscoveryCandidate: original published title in target_language.
-- (id, discovery_id) is unique so a selection can only point at a
-- candidate of its own discovery.
CREATE TABLE IF NOT EXISTS discovery_candidate (
    id             TEXT PRIMARY KEY,
    discovery_id   TEXT NOT NULL REFERENCES discovery (id) ON DELETE CASCADE,
    original_title TEXT NOT NULL,
    UNIQUE (id, discovery_id)
);

-- DiscoverySelection: at most one choice per discovery.
CREATE TABLE IF NOT EXISTS discovery_selection (
    discovery_id TEXT PRIMARY KEY REFERENCES discovery (id) ON DELETE CASCADE,
    candidate_id TEXT NOT NULL,
    FOREIGN KEY (candidate_id, discovery_id)
        REFERENCES discovery_candidate (id, discovery_id) ON DELETE CASCADE
);

-- DiscoverySite: up to 10 organic results for the chosen candidate.
CREATE TABLE IF NOT EXISTS discovery_site (
    discovery_id TEXT NOT NULL REFERENCES discovery (id) ON DELETE CASCADE,
    rank         INTEGER NOT NULL CHECK (rank BETWEEN 1 AND 10),
    title        TEXT NOT NULL,
    url          TEXT NOT NULL,
    snippet      TEXT,
    PRIMARY KEY (discovery_id, rank)
);
