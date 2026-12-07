---

description: "Task list for translated titles and model resilience"
---

# Tasks: Títulos traduzidos e resiliência do modelo

**Input**: Design documents from `/specs/003-translated-titles-and-resilience/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Incluídas. FR-015 e a constitution (VII) exigem verificação sem modelo ao vivo; o [quickstart.md](quickstart.md) descreve a suíte.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Web app**: `backend/app/`, `backend/tests/`, `frontend/src/`, `frontend/tests/`
- Paths follow `specs/003-translated-titles-and-resilience/plan.md`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Orientar a implementação nesta feature sobre o app já existente (sem novo scaffold)

- [x] T001 Confirm feature pointer in `.specify/feature.json` is `specs/003-translated-titles-and-resilience` and that `plan.md`, `spec.md`, `research.md`, `data-model.md`, and `contracts/` are present under that directory
- [x] T002 [P] Skim `specs/003-translated-titles-and-resilience/contracts/openapi-delta.md` and `contracts/client-screens.md` so later tasks apply the delta to the canonical `specs/001-portuguese-novel-reader/contracts/openapi.yaml` without inventing new paths

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Contrato canônico, schema e prompt de títulos — bloqueiam as stories de produto

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T003 Apply the OpenAPI delta from `specs/003-translated-titles-and-resilience/contracts/openapi-delta.md` into `specs/001-portuguese-novel-reader/contracts/openapi.yaml`: add nullable `source_title` and `title_pt` on `Work`/`WorkSummary`; add nullable `title_pt` on `ChapterSummary`; document `ChapterReading.title` as display (`title_pt ??` source title) and optional nullable `title_pt`
- [x] T004 [P] Extend SQLite in `backend/app/persistence/schema.sql` and `_add_missing_columns` in `backend/app/persistence/db.py` with nullable columns: `work.source_title TEXT`, `work.title_pt TEXT`, `chapter.title_pt TEXT` (per `data-model.md`: all nullable; existing rows keep working with UI fallbacks)
- [x] T005 [P] Add versioned literal title prompt `backend/app/prompts/title_translate_v1.md` and export a constant (e.g. `TITLE_TRANSLATE = "title_translate_v1"`) from `backend/app/prompts/__init__.py` without editing shipped `literary_pt_v1.md`
- [x] T006 Update `WorkRecord` / `ChapterRecord` / create-list helpers in `backend/app/persistence/works.py` to read and write `source_title`, `title_pt` (work) and `title_pt` (chapter), preserving `chapter.title` as the source-link text

**Checkpoint**: Foundation ready — user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Ver capítulos e obra em português na listagem (Priority: P1) 🎯 MVP

**Goal**: Listagem mostra nome da obra em português e títulos de capítulo traduzidos (literal); o topo da leitura usa o mesmo display.

**Independent Test**: Abrir uma obra com títulos em outra língua; conferir nome da obra em PT na listagem, títulos PT na lista e o mesmo título ao abrir um capítulo — sem exigir prompt v2 nem retry.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T007 [P] [US1] Add failing backend tests for work/chapter `title_pt` fill, Portuguese passthrough without LLM, LLM failure leaving `title_pt` null while `open_work`/`get_work` still 200, and display coalescing on chapter read in `backend/tests/test_open_work.py` and/or new `backend/tests/test_title_translate.py`
- [x] T008 [P] [US1] Add failing frontend tests that Capítulos shows work `title_pt` (fallback `source_title` then URL) and chapter `title_pt ?? title`, and Reader shows the same display title, in `frontend/tests/ChaptersPage.test.tsx` and `frontend/tests/ReaderPage.test.tsx`

### Implementation for User Story 1

- [x] T009 [P] [US1] Extract work `source_title` from the already-fetched HTML (`og:title`, then `<title>`, then first text `<h1>`) in a new helper such as `backend/app/domain/work_title.py`, returning null when none is identifiable (no invented novel title)
- [x] T010 [P] [US1] Implement batch literal title translation in `backend/app/domain/title_translate.py` using only `title_translate_v1` + the existing `Llm` port: skip LLM when `LanguageId.is_portuguese`; on `LlmError` leave `title_pt` null and do not fail the work open
- [x] T011 [US1] Wire extraction + best-effort translate into `backend/app/domain/works.py` on `open_work` and on `get` path when `title_pt` values are still missing; persist via `backend/app/persistence/works.py`
- [x] T012 [US1] Expose `source_title` / `title_pt` on work responses and `title_pt` on `ChapterSummary`; coalesce `ChapterReading.title` to display in `backend/app/api/works.py` and `backend/app/api/chapters.py` per the updated OpenAPI
- [x] T013 [US1] Extend `frontend/src/api/types.ts` with nullable `source_title` / `title_pt` on work types and `title_pt` on `ChapterSummary` / reading as needed
- [x] T014 [US1] Show work Portuguese name and chapter `title_pt ?? title` on the listing (and resume label) in `frontend/src/pages/ChaptersPage.tsx`; keep Reader title aligned via API display `title` / same coalesce in `frontend/src/pages/ReaderPage.tsx` per `contracts/client-screens.md`

**Checkpoint**: User Story 1 is functional and testable without literary v2 or LLM retries

---

## Phase 4: User Story 2 - Nome original só na primeira ocorrência (Priority: P1)

**Goal**: Gerações novas usam `literary_pt_v2`, que obriga a forma original entre parênteses só na primeira ocorrência do glossário; cache v1 permanece válido.

**Independent Test**: Gerar um capítulo com glossário `original_shown=false` sob v2 e ver original só na 1ª ocorrência; reabrir sem mudança de fonte serve cache; novo capítulo da obra não repete o original.

### Tests for User Story 2 ⚠️

- [ ] T015 [P] [US2] Add failing tests that active literary prompt is `literary_pt_v2`, that cache with `literary_pt_v1` is served when source hash matches, and that a new generation stores `prompt_version=literary_pt_v2`, in `backend/tests/test_reading.py` (and prompt load coverage as needed)
- [ ] T016 [P] [US2] Add a failing unit/fixture check that `literary_pt_v2.md` requires first-occurrence originals when `original_shown=false` (text contract / snapshot of the MUST wording) in `backend/tests/test_foundation.py` or `backend/tests/test_reading.py`

### Implementation for User Story 2

- [ ] T017 [P] [US2] Add `backend/app/prompts/literary_pt_v2.md` evolved from v1: when `original_shown=false`, MUST show Portuguese form then original in parentheses on first occurrence; never again when `original_shown=true`; do not edit `literary_pt_v1.md` in place
- [ ] T018 [US2] Point `LITERARY` in `backend/app/prompts/__init__.py` at `literary_pt_v2` so `backend/app/domain/reading.py` uses v2 for new generations while cache keys remain `prompt_version` + `source_hash`

**Checkpoint**: User Stories 1 and 2 both work independently

---

## Phase 5: User Story 3 - Retry e causa registrada nas falhas do modelo (Priority: P2)

**Goal**: Adaptador retenta 429/5xx até 3 tentativas; 502 e avisos de geração falha registram a causa nos logs sem mudar a mensagem amigável.

**Independent Test**: Mock 429→200 succeeds with >1 request; 500×3 raises `LlmError`; 400 is single request; chapter 502 / prior-reading warning logs the cause (`caplog`) while the API body stays friendly.

### Tests for User Story 3 ⚠️

- [ ] T019 [P] [US3] Extend `backend/tests/test_llm_adapter.py` with failing cases: 429 then 200 → success and request count > 1; three 503s → `LlmError`; 401/400 → exactly one request; injectable sleep so tests do not wait real 0.5s/1s
- [ ] T020 [P] [US3] Add failing API/domain tests that `GenerationFailed` → 502 logs the cause and keeps the friendly message, and that keeping a prior reading after `LlmError` also logs a warning with cause, in `backend/tests/test_reading.py` (caplog)

### Implementation for User Story 3

- [ ] T021 [US3] Implement up to 3 attempts in `backend/app/providers/llm.py` (`ChatCompletionsLlm.complete`): retry only on HTTP 429 or 5xx with waits 0.5s then 1.0s (injectable sleeper); other 4xx and transport errors fail immediately with `LlmError` that includes status when present and never leaks the API key
- [ ] T022 [US3] Log the chained cause with `logger.exception` / `logger.error` when mapping `GenerationFailed` to 502 in `backend/app/api/chapters.py`, and `logger.warning` with cause in `backend/app/domain/reading.py` when falling back to a prior reading after model/validation failure; keep client messages unchanged

**Checkpoint**: All three user stories are independently functional

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Docs and full-suite validation across stories

- [ ] T023 [P] Update the “Limites conhecidos” / README note in `README.md` so 429/5xx retries and title translation behavior match the new product behavior
- [ ] T024 [P] Align any stale prompt-version mentions in `specs/001-portuguese-novel-reader/` docs only if they claim v1 is the sole active literary prompt (prefer a short note pointing at v2 for new generations)
- [ ] T025 Run the validation in `specs/003-translated-titles-and-resilience/quickstart.md` (`uv run pytest`, `npm test`, `npm run lint`) and fix regressions without calling a live model

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup — **BLOCKS** all user stories
- **User Stories (Phase 3–5)**: All depend on Foundational; then can proceed in parallel
- **Polish (Phase 6)**: Depends on the stories you intend to ship

### User Story Dependencies

- **User Story 1 (P1)**: After Foundational — no dependency on US2/US3
- **User Story 2 (P1)**: After Foundational — no dependency on US1/US3 (prompt/reading only)
- **User Story 3 (P2)**: After Foundational — no dependency on US1/US2 (adapter + logging only)

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Domain helpers before API wiring before frontend
- Story complete before treating the next as required for MVP

### Parallel Opportunities

- T001–T002 setup; T004–T005 foundational [P]
- After Phase 2: US1, US2, and US3 can run on three agents if they avoid the same files (`works.py`/`llm.py`/`prompts` conflicts — coordinate or serialize file owners)
- T007∥T008, T009∥T010, T015∥T016, T019∥T020, T023∥T024

---

## Parallel Example: User Story 1

```bash
# Tests in parallel:
Task: "T007 failing backend title_pt tests in backend/tests/test_open_work.py / test_title_translate.py"
Task: "T008 failing frontend Chapters/Reader title display tests"

# Helpers in parallel after tests exist:
Task: "T009 extract source_title in backend/app/domain/work_title.py"
Task: "T010 batch title_translate in backend/app/domain/title_translate.py"
```

## Parallel Example: User Story 2

```bash
Task: "T015 failing reading/cache/v2 tests in backend/tests/test_reading.py"
Task: "T016 failing literary_pt_v2 wording fixture"
Task: "T017 add literary_pt_v2.md"
```

## Parallel Example: User Story 3

```bash
Task: "T019 failing llm retry tests in backend/tests/test_llm_adapter.py"
Task: "T020 failing 502/warning log tests in backend/tests/test_reading.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1–2
2. Complete Phase 3 (US1)
3. **STOP and VALIDATE** titles on listing/reader
4. Demo MVP without waiting for v2 or retries

### Incremental Delivery

1. Setup + Foundational → contract and schema ready
2. US1 → Portuguese titles MVP
3. US2 → literary_pt_v2 first-occurrence rule
4. US3 → retry + diagnostic logs
5. Polish → README + quickstart suite green

### Parallel Team Strategy

1. Team finishes Phase 1–2 together
2. Agent A: US1 (works/titles/UI) · Agent B: US2 (prompts/reading) · Agent C: US3 (llm/logging)
3. Integrate on shared OpenAPI/types only after Foundational

---

## Notes

- [P] = different files, no incomplete-task dependency
- Do not edit `literary_pt_v1.md` in place; add `literary_pt_v2.md`
- Canonical OpenAPI lives under `specs/001-.../contracts/`; 003 holds the delta
- Suíte padrão: fakes / MockTransport only — no live model
- Suggested MVP scope: **User Story 1** (Phases 1–3)

## Format Validation

- All tasks use `- [ ]`, sequential IDs T001–T025, optional `[P]`, story labels only on US phases, and concrete file paths — checklist format satisfied.
