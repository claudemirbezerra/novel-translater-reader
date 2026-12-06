---

description: "Task list for the Portuguese novel reader"
---

# Tasks: Leitor de novels em português

**Input**: Design documents from `/specs/001-portuguese-novel-reader/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Incluídas. A constitution exige teste automatizado sem modelo ao vivo antes de a story fechar, e o quickstart.md descreve a suíte.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Web app**: `backend/app/`, `backend/tests/`, `frontend/src/`, `frontend/tests/`
- Paths follow `specs/001-portuguese-novel-reader/plan.md`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Create `backend/app/api/`, `backend/app/domain/`, `backend/app/persistence/`, `backend/app/providers/`, `backend/app/prompts/`, `backend/tests/`, `frontend/src/pages/`, `frontend/src/components/`, `frontend/src/api/`, and `frontend/tests/` as specified in `specs/001-portuguese-novel-reader/plan.md`
- [X] T002 Add FastAPI, uvicorn, httpx, pydantic-settings, and pytest dependencies in `backend/pyproject.toml`
- [X] T003 [P] Add the React, TypeScript, and Vite app with dev server port 5173 in `frontend/package.json`, `frontend/tsconfig.json`, and `frontend/vite.config.ts`
- [X] T004 [P] Add `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `SEARCH_API_URL`, `SEARCH_API_KEY`, and `FRONTEND_ORIGINS=http://localhost:5173` to `.env.example`, and ignore `.env` in `.gitignore`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T005 Create the SQLite schema in `backend/app/persistence/schema.sql` for ReaderPreference, Work, Chapter, ChapterSource, Reading, GlossaryEntry, ReadingPosition, Discovery, DiscoveryCandidate, DiscoverySelection, and DiscoverySite, using the field rules in `specs/001-portuguese-novel-reader/data-model.md`
- [X] T006 [P] Add the versioned chapter prompt in `backend/app/prompts/literary_pt_v1.md` and the separate title prompt in `backend/app/prompts/title_identify_v1.md`, whose JSON outcome is only `single`, `ambiguous`, `unrecognized`, or `no_published_title`
- [X] T007 [P] Define the Llm, WebSearch, PageFetch, and LanguageId ports in `backend/app/providers/ports.py`
- [X] T008 [P] Add in-memory fakes with no network in `backend/app/providers/fakes.py`
- [X] T009 Create the FastAPI app, JSON errors `{code, message}`, and CORS restricted to `FRONTEND_ORIGINS` (default `http://localhost:5173`) in `backend/app/main.py`
- [X] T010 [P] Add the app shell and an API client that calls only the backend in `frontend/src/main.tsx` and `frontend/src/api/client.ts`
- [X] T011 Add a pytest fixture with temporary SQLite and the fakes from `backend/app/providers/fakes.py` in `backend/tests/conftest.py`

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Achar o título e os sites da novel (Priority: P1) 🎯 MVP

**Goal**: Descobrir novel devolve o título original publicado em japonês ou coreano e, quando a novel está escolhida, até 10 sites. Não cria obra.

**Independent Test**: Informar o título em inglês ou português de uma única novel conhecida, escolher coreano ou japonês, e conferir o título original publicado nesse idioma, mais até 10 sites da busca. Informar um título que sirva a duas novels e conferir que os sites só aparecem depois da escolha. Repetir com um título que não corresponde a nenhuma novel e conferir o aviso, sem título inventado e sem sites. Conferir que a prateleira de capítulos não ganhou obra nenhuma.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T012 [P] [US1] Add failing API tests for `POST /api/discoveries` and `POST /api/discoveries/{discovery_id}/selection` in `backend/tests/test_discovery.py`
- [X] T013 [P] [US1] Add a failing screen test for the discover outcomes in `frontend/tests/DiscoverPage.test.tsx`

### Implementation for User Story 1

- [X] T014 [P] [US1] Persist Discovery in `backend/app/persistence/discovery.py` with `target_language` only `ja` or `ko`, `outcome` only `single`, `ambiguous`, `unrecognized`, `no_published_title`, or `empty_title`, and DiscoverySite `rank` from 1 to 10
- [X] T015 [P] [US1] Implement the search adapter in `backend/app/providers/search.py` so the query is the original title plus the word `novel`, paid ads are dropped, and the site URLs are not fetched
- [X] T046 [P] [US1] Implement the chat-completions model adapter in `backend/app/providers/llm.py` (any OpenAI-compatible endpoint from `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`) and wire it and the search adapter in `default_providers` in `backend/app/deps.py`, with adapter tests in `backend/tests/test_llm_adapter.py` and `backend/tests/test_search_adapter.py` (added because no earlier task covered a real `Llm` adapter, and US1 needs one)
- [X] T016 [US1] Implement title identification in `backend/app/domain/title_identify.py` using only `backend/app/prompts/title_identify_v1.md`: empty title does not search, one recognized novel may search, two or more wait for a choice, and unrecognized or no published title invents nothing
- [X] T017 [US1] Implement `POST /api/discoveries` and `POST /api/discoveries/{discovery_id}/selection` in `backend/app/api/discoveries.py` per `specs/001-portuguese-novel-reader/contracts/openapi.yaml`
- [X] T018 [US1] Build Descobrir novel and the two-item menu in `frontend/src/pages/DiscoverPage.tsx` and `frontend/src/components/AppMenu.tsx` per `specs/001-portuguese-novel-reader/contracts/client-screens.md`

**Checkpoint**: User Story 1 is functional and testable without chapter import

---

## Phase 4: User Story 2 - Ver os capítulos a partir do link (Priority: P1)

**Goal**: Um endereço vira a lista de capítulos na ordem da página, ou um erro sem obra inventada.

**Independent Test**: Informar um endereço de uma página que lista capítulos e conferir a ordem. Informar uma página sem sequência de capítulos e conferir a mensagem explícita, com zero capítulos inventados.

### Tests for User Story 2 ⚠️

- [X] T019 [P] [US2] Add failing tests for chapter order, `no_chapters`, `invalid_url`, `unreachable`, and `already_existed` in `backend/tests/test_open_work.py`
- [X] T020 [P] [US2] Add a failing shelf and chapter-list test in `frontend/tests/ChaptersPage.test.tsx`

### Implementation for User Story 2

- [X] T021 [P] [US2] Persist Work and Chapter in `backend/app/persistence/works.py` with `source_url` unique, `order_index` an integer from 0 unique within the work, and no Work row for an invalid, unreachable, or chapter-less page
- [X] T022 [P] [US2] Fetch only the submitted page, with a proper User-Agent and a delay between requests to the same host, in `backend/app/providers/fetch.py`
- [X] T023 [US2] Extract chapter links in document order and drop mailto, javascript, empty anchors, and site chrome in `backend/app/domain/chapters.py`, without inventing a chapter from the page body
- [X] T024 [US2] Implement `POST /api/works`, `GET /api/works`, and `GET /api/works/{work_id}` in `backend/app/api/works.py`
- [X] T025 [US2] Build the chapter list and shelf in `frontend/src/pages/ChaptersPage.tsx`

**Checkpoint**: User Stories 1 and 2 both work independently

---

## Phase 5: User Story 3 - Ler o capítulo em português literário (Priority: P1)

**Goal**: Abrir um capítulo mostra prosa em português, com glossário estável, sem traduzir texto que já está em português.

**Independent Test**: Abrir um capítulo já identificado de uma obra e ler o português. Conferir que a prosa não é um decalque palavra por palavra e que um nome recorrente usa uma única forma em português nos capítulos dessa obra.

### Tests for User Story 3 ⚠️

- [ ] T026 [P] [US3] Add failing tests that the literary prompt version and glossary are sent to the fake, Portuguese text skips the model, and an empty chapter with no prior reading returns `chapter_empty` in `backend/tests/test_reading.py`, plus failing tests for the model-output validator in `backend/tests/test_reading_validation.py` (invalid JSON, paragraph count different from the source, an empty paragraph, a paragraph far shorter or longer than its source paragraph, and a glossary update that changes an existing `portuguese_form` are all rejected; a faithful 1:1 output passes)

### Implementation for User Story 3

- [ ] T027 [P] [US3] Persist ChapterSource, Reading, and GlossaryEntry in `backend/app/persistence/reading.py` with paragraphs split on blank lines, `source_form` mapped to one `portuguese_form` per work, and `original_shown` true only after the first occurrence
- [ ] T028 [P] [US3] Add the language-id adapter in `backend/app/providers/language.py`
- [ ] T029 [US3] Build the reading service in `backend/app/domain/reading.py` using only `backend/app/prompts/literary_pt_v1.md` for non-Portuguese text. Validate every model answer with `backend/app/domain/reading_validation.py` before storing it: valid JSON, the same number of paragraphs as the source (split on blank lines), no empty paragraph, each paragraph's length within a documented ratio of its source paragraph (with a small absolute slack), and no glossary update that changes an existing `portuguese_form`. A rejected answer is a generation failure: it is never stored, a prior Reading is kept with `warning`, and without a prior Reading the chapter shows an error instead of partial text. The checks catch truncation, dropped or merged paragraphs, and glossary drift; they cannot catch an invented sentence, which stays a manual check on a real chapter
- [ ] T030 [US3] Implement `GET /api/works/{work_id}/chapters/{chapter_id}` in `backend/app/api/chapters.py`
- [ ] T031 [US3] Render the returned paragraphs in `frontend/src/pages/ReaderPage.tsx`

**Checkpoint**: A known chapter can be read in Portuguese without the navigation chrome of User Story 4

---

## Phase 6: User Story 4 - Seguir a leitura sem voltar à lista (Priority: P2)

**Goal**: No capítulo, anterior, próximo e lista levam ao vizinho certo sem outro endereço.

**Independent Test**: Com uma obra de pelo menos três capítulos e o do meio aberto, acionar anterior, próximo e lista, cada um numa ação, e chegar ao destino certo.

### Tests for User Story 4 ⚠️

- [ ] T032 [P] [US4] Add a failing navigation test for middle, first, and last chapters in `frontend/tests/ChapterNav.test.tsx`

### Implementation for User Story 4

- [ ] T033 [US4] Implement previous, next, and back-to-list in `frontend/src/components/ChapterNav.tsx`, with no previous on `order_index` 0 and no next on the last chapter

**Checkpoint**: Navigation works from the ordered chapter list

---

## Phase 7: User Story 5 - Ler com calma, de dia ou de noite (Priority: P2)

**Goal**: A leitura cabe no telefone e no desktop, e o tema claro ou noturno permanece.

**Independent Test**: Abrir um capítulo num telefone e num desktop, alternar o tema, sair e voltar, e conferir que o texto cabe na tela e que o tema escolhido permanece.

### Tests for User Story 5 ⚠️

- [ ] T034 [P] [US5] Add failing tests that theme is only `light` or `night`, defaults to `light`, is a single row, and saving it does not change ReadingPosition in `backend/tests/test_preferences.py`
- [ ] T035 [P] [US5] Add a failing theme and layout test in `frontend/tests/Theme.test.tsx`

### Implementation for User Story 5

- [ ] T036 [P] [US5] Persist ReaderPreference in `backend/app/persistence/preferences.py` with one row and theme `light` or `night`, default `light`
- [ ] T037 [US5] Implement `GET /api/preferences` and `PUT /api/preferences` in `backend/app/api/preferences.py`
- [ ] T038 [P] [US5] Add the theme control and the long-reading layout, without horizontal scrolling of the chapter text, in `frontend/src/components/ThemeToggle.tsx` and `frontend/src/styles/reader.css`

**Checkpoint**: Night theme survives a reload and does not move the reading point

---

## Phase 8: User Story 6 - Retomar a leitura já feita (Priority: P3)

**Goal**: Voltar à obra reabre o mesmo parágrafo e o mesmo texto quando a fonte e o prompt não mudaram.

**Independent Test**: Ler um capítulo até um parágrafo intermediário, sair e voltar à obra: o mesmo capítulo, o mesmo ponto e o mesmo texto em português. Repetir a abertura sem mudança da origem e conferir que o texto não foi reescrito.

### Tests for User Story 6 ⚠️

- [ ] T039 [P] [US6] Add failing tests for paragraph restore, cache hit without a second model call, regeneration when source hash or prompt version changes, and `warning` when regeneration fails but a prior reading exists in `backend/tests/test_position.py`

### Implementation for User Story 6

- [ ] T040 [US6] Persist one ReadingPosition per work in `backend/app/persistence/position.py`, with `paragraph_index` at least 0 and limited to the last stored paragraph
- [ ] T041 [US6] Implement `PUT /api/works/{work_id}/position` in `backend/app/api/position.py` and return that position from `GET /api/works/{work_id}`
- [ ] T042 [US6] Restore the saved paragraph when the reader page loads in `frontend/src/pages/ReaderPage.tsx`

**Checkpoint**: Rereading and resume work for an already translated chapter

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] T043 [P] Add a route-list check against `specs/001-portuguese-novel-reader/contracts/openapi.yaml` in `backend/tests/test_openapi_routes.py`
- [ ] T044 Run the default suites named in `specs/001-portuguese-novel-reader/quickstart.md` from `backend/` and `frontend/`
- [ ] T045 [P] Confirm `.env` stays untracked and `.env.example` contains no real keys

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Foundational phase completion
  - User stories can then proceed in parallel (if staffed)
  - Or sequentially in priority order (P1 → P2 → P3)
- **Polish (Final Phase)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 2 (P1)**: Can start after Foundational (Phase 2) - No dependency on User Story 1
- **User Story 3 (P1)**: Can start after Foundational (Phase 2) - Needs a chapter row, which User Story 2 creates in the product, but the test can insert that row directly
- **User Story 4 (P2)**: Can start after Foundational (Phase 2) - Uses the ordered list; the test can supply three chapters without User Story 3
- **User Story 5 (P2)**: Can start after Foundational (Phase 2) - Theme API does not depend on translation
- **User Story 6 (P3)**: Can start after Foundational (Phase 2) - The test seeds a stored reading; the reader page edit follows User Story 3 if both touch `frontend/src/pages/ReaderPage.tsx`

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Models before services
- Services before endpoints
- Story complete before moving to the next priority when one agent is doing the work

### Parallel Opportunities

- All Setup tasks marked [P] can run in parallel
- All Foundational tasks marked [P] can run in parallel (within Phase 2)
- Once Foundational phase completes, all user stories can start in parallel (if team capacity allows)
- All tests for a user story marked [P] can run in parallel
- Models within a story marked [P] can run in parallel
- Different user stories can be worked on in parallel by different team members

---

## Parallel Example: User Story 1

```bash
Task: "T012 [P] [US1] Add failing API tests in backend/tests/test_discovery.py"
Task: "T013 [P] [US1] Add a failing screen test in frontend/tests/DiscoverPage.test.tsx"

Task: "T014 [P] [US1] Persist Discovery in backend/app/persistence/discovery.py"
Task: "T015 [P] [US1] Implement the search adapter in backend/app/providers/search.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Test User Story 1 independently
5. Deploy/demo if ready

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → Test independently → Deploy/Demo (MVP!)
3. Add User Story 2 → Test independently → Deploy/Demo
4. Add User Story 3 → Test independently → Deploy/Demo
5. Add User Stories 4 and 5 → Test independently → Deploy/Demo
6. Add User Story 6 → Test independently → Deploy/Demo
7. Each story adds value without breaking previous stories

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: User Story 1
   - Developer B: User Story 2
   - Developer C: User Story 5
3. Stories complete and integrate independently

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Verify tests fail before implementing
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Avoid: vague tasks, same file conflicts, cross-story dependencies that break independence
