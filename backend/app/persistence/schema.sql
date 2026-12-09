-- SQLite schema for the Portuguese novel reader.
-- Field rules follow specs/001-portuguese-novel-reader/data-model.md.
-- Every statement is idempotent so the schema can run on each start.

-- ReaderPreference: a single row.
-- chapter_sort: source = discovery order; reversed = inverted for display.
CREATE TABLE IF NOT EXISTS reader_preference (
    id           INTEGER PRIMARY KEY CHECK (id = 1),
    theme        TEXT NOT NULL DEFAULT 'light' CHECK (theme IN ('light', 'night')),
    chapter_sort TEXT NOT NULL DEFAULT 'source' CHECK (chapter_sort IN ('source', 'reversed'))
);

-- Only id+theme so older DBs without chapter_sort still accept this seed;
-- new tables get chapter_sort from the column DEFAULT; migrations add it later.
INSERT OR IGNORE INTO reader_preference (id, theme) VALUES (1, 'light');

-- Work: one row per source_url.
-- source_title / title_pt are nullable; older rows keep working with UI fallbacks.
-- chapters_incomplete: null = not yet evaluated; 0 = page did not declare a
-- larger total; 1 = page declared more chapters than the stored list.
CREATE TABLE IF NOT EXISTS work (
    id                  TEXT PRIMARY KEY,
    source_url          TEXT NOT NULL UNIQUE,
    created_at          TEXT NOT NULL,
    source_title        TEXT,
    title_pt            TEXT,
    chapters_incomplete INTEGER
);

-- Chapter: order_index starts at 0 and is unique inside the work.
-- title stays the source-link text; title_pt is the Portuguese display (nullable).
CREATE TABLE IF NOT EXISTS chapter (
    id          TEXT PRIMARY KEY,
    work_id     TEXT NOT NULL REFERENCES work (id) ON DELETE CASCADE,
    source_url  TEXT NOT NULL,
    title       TEXT NOT NULL,
    title_pt    TEXT,
    order_index INTEGER NOT NULL CHECK (order_index >= 0),
    UNIQUE (work_id, order_index),
    -- Lets other tables prove that a chapter belongs to a given work.
    UNIQUE (id, work_id)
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
-- paragraphs is a JSON array of strings, in reading order. The CHECK enforces
-- the array; the triggers below enforce the string elements, because SQLite
-- does not allow a subquery inside a CHECK constraint.
-- prompt_version is NULL when the source was already Portuguese.
CREATE TABLE IF NOT EXISTS reading (
    chapter_id     TEXT PRIMARY KEY REFERENCES chapter (id) ON DELETE CASCADE,
    paragraphs     TEXT NOT NULL CHECK (
        json_valid(paragraphs) AND json_type(paragraphs) = 'array'
    ),
    prompt_version TEXT,
    source_hash    TEXT NOT NULL,
    created_at     TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS reading_paragraphs_are_strings_insert
BEFORE INSERT ON reading
WHEN CASE
    WHEN json_valid(NEW.paragraphs) AND json_type(NEW.paragraphs) = 'array'
    THEN EXISTS (SELECT 1 FROM json_each(NEW.paragraphs) WHERE type <> 'text')
    ELSE 0
END
BEGIN
    SELECT RAISE(ABORT, 'reading.paragraphs must be an array of strings');
END;

CREATE TRIGGER IF NOT EXISTS reading_paragraphs_are_strings_update
BEFORE UPDATE OF paragraphs ON reading
WHEN CASE
    WHEN json_valid(NEW.paragraphs) AND json_type(NEW.paragraphs) = 'array'
    THEN EXISTS (SELECT 1 FROM json_each(NEW.paragraphs) WHERE type <> 'text')
    ELSE 0
END
BEGIN
    SELECT RAISE(ABORT, 'reading.paragraphs must be an array of strings');
END;

-- GlossaryEntry: one Portuguese form per source form inside a work.
CREATE TABLE IF NOT EXISTS glossary_entry (
    work_id         TEXT NOT NULL REFERENCES work (id) ON DELETE CASCADE,
    source_form     TEXT NOT NULL,
    portuguese_form TEXT NOT NULL,
    original_shown  INTEGER NOT NULL DEFAULT 0 CHECK (original_shown IN (0, 1)),
    PRIMARY KEY (work_id, source_form)
);

-- ReadingPosition: one per work. The composite foreign key guarantees the
-- chapter belongs to the same work. paragraph_index is clamped by the domain
-- to the last stored paragraph.
CREATE TABLE IF NOT EXISTS reading_position (
    work_id         TEXT PRIMARY KEY REFERENCES work (id) ON DELETE CASCADE,
    chapter_id      TEXT NOT NULL,
    paragraph_index INTEGER NOT NULL CHECK (paragraph_index >= 0),
    FOREIGN KEY (chapter_id, work_id)
        REFERENCES chapter (id, work_id) ON DELETE CASCADE
);

-- Discovery: one title lookup. It never creates a work.
-- target_language and prompt_version are null for original-name lookups
-- (no language pick, no model prompt). init_db rebuilds this table family
-- when an older NOT NULL ja/ko constraint is still present.
CREATE TABLE IF NOT EXISTS discovery (
    id              TEXT PRIMARY KEY,
    typed_title     TEXT NOT NULL,
    target_language TEXT,
    outcome         TEXT NOT NULL CHECK (
        outcome IN ('single', 'ambiguous', 'unrecognized', 'no_published_title', 'empty_title')
    ),
    prompt_version  TEXT
);

-- DiscoveryCandidate: original published title recovered from organic results.
-- (id, discovery_id) is unique so a selection can only point at a
-- candidate of its own discovery.
CREATE TABLE IF NOT EXISTS discovery_candidate (
    id             TEXT PRIMARY KEY,
    discovery_id   TEXT NOT NULL REFERENCES discovery (id) ON DELETE CASCADE,
    original_title TEXT NOT NULL,
    UNIQUE (id, discovery_id)
);

-- DiscoverySelection: at most one choice per discovery.
-- searched_at means the `{original title} novel` search for that choice
-- finished and its sites were stored. A failed site search leaves
-- searched_at NULL so the button can retry. init_db adds the column to
-- older databases.
CREATE TABLE IF NOT EXISTS discovery_selection (
    discovery_id TEXT PRIMARY KEY REFERENCES discovery (id) ON DELETE CASCADE,
    candidate_id TEXT NOT NULL,
    searched_at  TEXT,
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
