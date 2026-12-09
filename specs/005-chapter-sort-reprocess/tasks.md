---

description: "Task list for chapter sort preference and translation reprocess"
---

# Tasks: Ordenação de capítulos e reprocessamento de tradução

**Input**: Design documents from `/specs/005-chapter-sort-reprocess/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Incluídas. A constitution (VII) e o [quickstart.md](quickstart.md) exigem verificação sem modelo ao vivo.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Web app**: `backend/app/`, `backend/tests/`, `frontend/src/`, `frontend/tests/`
- Paths follow `specs/005-chapter-sort-reprocess/plan.md`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Orientar a implementação nesta feature sobre o app já existente (sem novo scaffold)

- [x] T001 Confirm `.specify/feature.json` `feature_directory` is `specs/005-chapter-sort-reprocess` and that `plan.md`, `spec.md`, `research.md`, `data-model.md`, `quickstart.md`, `tasks.md`, and `contracts/` are present under that directory
- [x] T002 [P] Read `specs/005-chapter-sort-reprocess/contracts/openapi-delta.md` and `specs/005-chapter-sort-reprocess/contracts/client-screens.md`; apply contract edits only to the canonical `specs/001-portuguese-novel-reader/contracts/openapi.yaml` plus the files named in each task

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Contrato canônico compartilhado e coluna de preferência que US1/US2 usam. Sem isso, stories de preferências e `refresh` divergem.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T003 Update `Preferences` and `GET`/`PUT /api/preferences` in `specs/001-portuguese-novel-reader/contracts/openapi.yaml` per `specs/005-chapter-sort-reprocess/contracts/openapi-delta.md`: add required `chapter_sort` enum `source` | `reversed` (default behavior for legacy DBs: `source`). Also document query parameter `refresh` (boolean, optional, default `false`) on `GET /api/works/{work_id}/chapters/{chapter_id}` in the same file so `backend/tests/test_openapi_routes.py` can stay aligned once routes land
- [ ] T004 In `backend/app/persistence/schema.sql` and `_add_missing_columns` in `backend/app/persistence/db.py`, add `reader_preference.chapter_sort TEXT NOT NULL DEFAULT 'source'` (constraint/enum values exactly `source` and `reversed` as in data-model.md). Existing single-row theme preference keeps working
- [ ] T005 Extend `backend/app/persistence/preferences.py` and `backend/app/api/preferences.py` so get/put read and write both `theme` and `chapter_sort`; reject unknown `chapter_sort` with a clear request error; never touch reading position when saving preferences

**Checkpoint**: Foundation ready — OpenAPI + preferences persistence support `chapter_sort` and document `refresh`

---

## Phase 3: User Story 1 - Reprocessar tradução de um capítulo (Priority: P1) 🎯 MVP

**Goal**: Na leitura, o leitor força regeneração (`refresh=true`); sucesso substitui a reading; falha preserva a anterior com aviso.

**Independent Test**: Abrir capítulo com reading em cache, acionar reprocessar, ver nova geração (`served_from_cache=false`); em falha simulada, texto anterior permanece com `warning` ou mensagem amigável.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T006 [P] [US1] Add failing tests in `backend/tests/test_reading.py` (or `backend/tests/test_reading_refresh.py`): `GET` without `refresh` still serves cache when source_hash + prompt_version match; `GET` with `refresh=true` calls the fake LLM even with a valid cache; successful refresh replaces stored paragraphs and returns `served_from_cache=false`; failed refresh with prior reading returns prior paragraphs + `warning` and logs the cause; failed refresh without prior returns 502 `unreachable` with the friendly message
- [ ] T007 [P] [US1] Add failing tests in `frontend/tests/ReaderPage.test.tsx`: a Reprocessar control is visible when a reading is shown; activating it calls `readChapter` with `refresh=true` without clearing the current paragraphs until the response; in-flight click is disabled / ignored; success updates paragraphs; hard failure keeps prior text and shows a friendly alert

### Implementation for User Story 1

- [ ] T008 [US1] Add `refresh: bool = False` to `read_chapter` in `backend/app/domain/reading.py` so that when `refresh` is true the cache-hit path is skipped and a new generation runs; on success upsert/replace the stored reading; on failure keep the existing keep-prior + `warning` / `GenerationFailed` behavior and log the cause
- [ ] T009 [US1] Wire query param `refresh` in `backend/app/api/chapters.py` (`GET /{work_id}/chapters/{chapter_id}`) and pass it into the domain; default omitted/`false` preserves current behavior
- [ ] T010 [US1] Extend `readChapter` in `frontend/src/api/client.ts` (and types if needed in `frontend/src/api/types.ts`) to accept optional `refresh` and call `GET .../chapters/{id}?refresh=true` when set
- [ ] T011 [US1] Add the Reprocessar action in `frontend/src/pages/ReaderPage.tsx` per `specs/005-chapter-sort-reprocess/contracts/client-screens.md`: show regenerating state without wiping current text; abort in-flight open on unmount/chapter change as today; block concurrent reprocess of the same chapter

**Checkpoint**: User Story 1 works — explicit reprocess bypasses cache and recovers bad stored readings

---

## Phase 4: User Story 2 - Alternar a ordenação da lista de capítulos (Priority: P1)

**Goal**: Preferência `chapter_sort` inverte a listagem e anterior/próximo; default `source`; persiste no instalador.

**Independent Test**: Em obra com vários capítulos, alternar para `reversed` sobe o último da fonte ao topo; reload mantém a escolha; anterior/próximo seguem a mesma ordem.

### Tests for User Story 2 ⚠️

- [ ] T012 [P] [US2] Add failing tests in `backend/tests/test_preferences.py` (or extend the existing preferences test module): `GET` returns `chapter_sort` default `source`; `PUT` with `reversed` persists and round-trips; invalid value is rejected; `PUT` does not alter reading position
- [ ] T013 [P] [US2] Add failing tests in `frontend/tests/ChaptersPage.test.tsx` and `frontend/tests/ChapterNav.test.tsx` (create nav test file if missing): with `chapter_sort=source` list and neighbors follow ascending `order_index`; with `reversed` the list and previous/next invert together; changing sort triggers `putPreferences` with `{ theme, chapter_sort }`

### Implementation for User Story 2

- [ ] T014 [P] [US2] Load and expose `chapter_sort` with theme in `frontend/src/App.tsx` and `frontend/src/api/types.ts` (`Preferences.chapter_sort: 'source' | 'reversed'`), including optimistic PUT + revert-on-failure consistent with theme
- [ ] T015 [US2] Add a simple sort control and apply display order in `frontend/src/pages/ChaptersPage.tsx` (sort by `order_index`, then reverse when `chapter_sort === 'reversed'`); do not change backend `order_index` or request a sorted work payload
- [ ] T016 [US2] Update `frontend/src/components/ChapterNav.tsx` to accept the active display order (or pre-ordered chapters) so previous/next follow `chapter_sort`, not a hard-coded ascending `order_index` only

**Checkpoint**: User Stories 1 and 2 work independently — refresh and sort do not depend on each other

---

## Phase 5: User Story 3 - Detectar e reduzir traduções incompletas (Priority: P2)

**Goal**: Batches com prosa residual substancial na língua de origem são rejeitados (`ValidationError`), entram no retry/split existente, e não viram reading definitiva bem-sucedida.

**Independent Test**: Fixture com blocos CJK não traduzidos falha validação; fixture PT com original entre parênteses / glossário passa; retries still fire; logs record the rejection reason.

### Tests for User Story 3 ⚠️

- [ ] T017 [P] [US3] Add failing unit tests in `backend/tests/test_reading_validation.py`: paragraph that is mostly leftover CJK/hangul source prose raises `ValidationError`; Portuguese paragraph with a glossary `source_form` and/or first-occurrence original in parentheses is accepted; short/empty source edge cases do not false-positive; length/count rules still apply
- [ ] T018 [P] [US3] Add failing integration coverage in `backend/tests/test_reading.py`: a soft-model answer with residual source script is not stored as a successful reading; with prior reading, keep-prior + warning path still works after exhausted retries

### Implementation for User Story 3

- [ ] T019 [US3] Implement source-script residue detection in `backend/app/domain/reading_validation.py` inside `validate_model_reading` after existing parse/count/length checks: strip justified spans (existing/update glossary `source_form`s and parenthetical originals after Portuguese forms), then reject when remaining CJK/hangul density is substantial per research.md; raise `ValidationError` with a clear message for logs
- [ ] T020 [US3] Confirm `backend/app/domain/reading.py` retry/split path already treats the new `ValidationError` like other validation failures (no new pipeline); adjust only if incomplete failures incorrectly skip retry or get stored; ensure final failure logs include the incomplete-translation cause

**Checkpoint**: All three stories independently functional

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Alinhar contrato/cliente e validar o quickstart sem complexidade extra (FR-013)

- [ ] T021 [P] Ensure `frontend/src/api/client.ts` `getPreferences` / `putPreferences` and any OpenAPI route tests in `backend/tests/test_openapi_routes.py` match the updated canonical `specs/001-portuguese-novel-reader/contracts/openapi.yaml`
- [ ] T022 [P] Skim UI copy/accessibility for the sort control and Reprocessar button in `frontend/src/pages/ChaptersPage.tsx` and `frontend/src/pages/ReaderPage.tsx` (clear labels, no extra panels)
- [ ] T023 Run the validation commands in `specs/005-chapter-sort-reprocess/quickstart.md` (`uv run pytest`, `npm test`, `npm run lint`) and fix regressions introduced by this feature only
- [ ] T024 Open/update the PR from branch `005-chapter-sort-reprocess` summarizing US1–US3 (delivery note from spec Assumptions)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Setup — **BLOCKS** all user stories
- **US1 (Phase 3)** and **US2 (Phase 4)**: Both P1; after Foundational they can proceed in parallel (different files: reading/chapters vs preferences/list UI)
- **US3 (Phase 5)**: After Foundational; independent of US2; pairs naturally with US1 refresh but is testable alone via validation fixtures
- **Polish (Phase 6)**: After desired stories are complete

### User Story Dependencies

- **User Story 1 (P1)**: After Foundational — needs documented `refresh` + chapter read path; no dependency on sort
- **User Story 2 (P1)**: After Foundational — needs `chapter_sort` persistence; no dependency on refresh
- **User Story 3 (P2)**: After Foundational — validation-only backend; refresh (US1) is the recovery UX for old bad readings but US3 itself is independently testable

### Parallel Opportunities

- T001 and T002 in Setup
- Within US1: T006 ∥ T007 before implementation
- Within US2: T012 ∥ T013; T014 can start once preferences API from T005 exists
- Within US3: T017 ∥ T018
- After Foundational: one agent on US1, another on US2 in parallel

---

## Parallel Example: User Story 1

```bash
# Tests in parallel:
Task: "Add failing refresh/cache tests in backend/tests/test_reading.py"
Task: "Add failing Reprocessar UI tests in frontend/tests/ReaderPage.test.tsx"

# Then implementation sequence:
Task: "Domain refresh bypass in backend/app/domain/reading.py"
Task: "Wire refresh query in backend/app/api/chapters.py"
Task: "Client readChapter(refresh) + ReaderPage button"
```

---

## Parallel Example: User Story 2

```bash
Task: "Preferences chapter_sort tests in backend/tests/test_preferences.py"
Task: "ChaptersPage + ChapterNav order tests in frontend/tests/"
Task: "App preferences wiring + ChaptersPage control + ChapterNav display order"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 Setup
2. Phase 2 Foundational (OpenAPI + `chapter_sort` column — even if US2 UI waits)
3. Phase 3 User Story 1 (reprocess)
4. **STOP and VALIDATE** via Independent Test + quickstart rows for Refresh
5. Demo recovery of bad stored chapters

### Incremental Delivery

1. Setup + Foundational
2. US1 reprocess → demo
3. US2 sort → demo
4. US3 incomplete validation → demo
5. Polish + PR

### Parallel Team Strategy

1. Together: Setup + Foundational
2. Agent A: US1 (refresh)
3. Agent B: US2 (sort)
4. Either: US3 (validation) after or overlapping A
5. Together: Polish

---

## Notes

- [P] = different files, no dependency on incomplete tasks in the same phase
- Do not rewrite `order_index` for display sort; discovery order stays source order
- Do not add queues, incomplete badges, or diagnostic panels (FR-013)
- Default GET without `refresh` must keep constitution cache behavior
- Commit after each task or logical group during `/speckit-implement`
)
