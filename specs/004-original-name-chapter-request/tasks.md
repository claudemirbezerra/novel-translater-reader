---

description: "Task list for original-name discovery and chapter request"
---

# Tasks: Nome original, sites e pedido de capítulo

**Input**: Design documents from `/specs/004-original-name-chapter-request/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Incluídas. FR-024 e a constitution (VII) exigem verificação sem modelo ao vivo; o [quickstart.md](quickstart.md) descreve a suíte.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Web app**: `backend/app/`, `backend/tests/`, `frontend/src/`, `frontend/tests/`
- Paths follow `specs/004-original-name-chapter-request/plan.md`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Orientar a implementação nesta feature sobre o app já existente (sem novo scaffold)

- [x] T001 Confirm `.specify/feature.json` `feature_directory` is `specs/004-original-name-chapter-request` and that `plan.md`, `spec.md`, `research.md`, `data-model.md`, `quickstart.md`, and `contracts/` are present under that directory
- [x] T002 [P] Read `specs/004-original-name-chapter-request/contracts/openapi-delta.md` and `specs/004-original-name-chapter-request/contracts/client-screens.md` and apply later edits only to the canonical `specs/001-portuguese-novel-reader/contracts/openapi.yaml` plus the files named in each task

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Schema e o pedaço do contrato que as rotas atuais já servem. Paths novos ficam na story que os implementa, para `backend/tests/test_openapi_routes.py` não ficar vermelho no meio do caminho.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T003 [P] Update existing discovery schemas in `specs/001-portuguese-novel-reader/contracts/openapi.yaml` per `specs/004-original-name-chapter-request/contracts/openapi-delta.md` without adding paths: `DiscoveryRequest` requires only `title`; `Discovery.target_language` is no longer required; `POST /api/discoveries` does not call a model and does not return sites; `POST /api/discoveries/{discovery_id}/selection` records the choice and does not search sites. Leave `POST /api/discoveries/{discovery_id}/sites` and `POST /api/chapter-requests` for US2 and US4
- [x] T004 In `backend/app/persistence/schema.sql` and `_add_missing_columns` in `backend/app/persistence/db.py`, rebuild only `discovery`, `discovery_candidate`, `discovery_selection`, and `discovery_site` when `sqlite_master` still has `target_language TEXT NOT NULL CHECK (target_language IN ('ja', 'ko'))`, so `target_language` may be null. Do not rebuild `work` or `chapter`. Add nullable `work.chapters_incomplete INTEGER` (null = not yet evaluated; existing inserts that omit the column keep working)
- [x] T005 Allow a null `target_language` and a null `prompt_version` on create/get in `backend/app/persistence/discovery.py`. `searched_at` means the `{original title} novel` search for that choice finished and its sites were stored; a failed site search leaves `searched_at` null so the button can retry

**Checkpoint**: Foundation ready — user story implementation can now begin

---

## Phase 3: User Story 1 - Recuperar o nome original do título digitado (Priority: P1) 🎯 MVP

**Goal**: Confirmar um título dispara a busca `{título} original name` e mostra o nome original publicado, com o botão **Procurar sites com novel** e zero sites.

**Independent Test**: Enviar `Rodya the hammer` e ver `鉄槌のロージャ ～フラレた後のファンタジー～` quando esse trecho está num resultado orgânico. Título vazio, eco do título digitado ou busca sem nome original não inventam título e não listam sites. Digitar uma letra não chama a API.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T006 [P] [US1] Retarget `backend/tests/test_discovery.py` and add `backend/tests/test_original_name.py` so they fail on the new contract: create searches exactly `{normalized title} original name` and returns zero sites; a verbatim snippet span `鉄槌のロージャ ～フラレた後のファンタジー～` becomes the single candidate; the typed title echoed back, or a translation of those words, is not a candidate; empty/whitespace title is `empty_title` with no search call; provider failure is `outcome=unrecognized`, `search_error` set, candidates empty, nothing stored as a title; results with no original are `no_published_title` and no `search_error`; two non-prefix candidates are `ambiguous` and `POST /selection` stores the choice without calling search again. Drop model/`502`/ja/ko expectations from this flow
- [x] T007 [P] [US1] Add failing tests in `frontend/tests/DiscoverPage.test.tsx`: no Japanese/Korean selector; changing the input does not call `createDiscovery`; submit calls it once with `{ title }` only; `single` shows `original_title` and a button named `Procurar sites com novel` and renders no site list; `no_published_title` shows a notice and no sites button; `search_error` with zero candidates shows that message instead of the unrecognized-novel copy

### Implementation for User Story 1

- [x] T008 [US1] Implement original-title extraction in `backend/app/domain/original_name.py`: from each organic result title or snippet alone, take a contiguous hiragana/katakana/kanji/hangul span (spaces and `～〜~ー・` allowed, at least 2 script characters) or the phrase after `original name`, `original title`, `原題`, or `原作名` in that same field; drop the squashed typed title and the phrase `original name`; if one candidate is a prefix of another, keep the longer; one remaining candidate is `single`, two or more are `ambiguous`, zero is `no_published_title`. Do not assemble a title across results and do not call the LLM
- [x] T009 [US1] Change `create_discovery` and `select_candidate` in `backend/app/domain/discovery.py` so create runs only the original-name search, stores `prompt_version` null and `target_language` null, selects the single candidate with `searched_at` null, and never calls the `{title} novel` search. Selection on `ambiguous` only stores the choice
- [x] T010 [US1] Match the updated contract in `backend/app/api/discoveries.py`: `DiscoveryRequest` is `title` only; search-provider failure returns 200 with `search_error` (not 502); `single` and `ambiguous` responses have `sites: []`
- [x] T011 [US1] Update `createDiscovery` in `frontend/src/api/client.ts` and `frontend/src/api/types.ts` to send `{ title }` only, and update `frontend/src/pages/DiscoverPage.tsx` per `specs/004-original-name-chapter-request/contracts/client-screens.md`: remove the language select, show the original name, show **Procurar sites com novel** without rendering sites or calling a sites endpoint yet

**Checkpoint**: User Story 1 is functional — original name is visible, site list is empty

---

## Phase 4: User Story 2 - Procurar sites e abrir a lista de capítulos (Priority: P1)

**Goal**: O botão busca `{nome original} novel`, lista até 10 sites, e o clique abre a lista de capítulos daquele endereço no app.

**Independent Test**: Partir de um nome original já confirmado, clicar o botão, ver até 10 sites com título e endereço, e abrir `https://kakuyomu.jp/works/1177354054885391346` na tela de capítulos sem colar o endereço.

### Tests for User Story 2 ⚠️

- [x] T012 [P] [US2] Add failing backend tests in `backend/tests/test_discovery.py` (or `backend/tests/test_discovery_sites.py`): `POST /api/discoveries/{id}/sites` searches exactly `{original_title} novel`; create plus selection do not perform that search; first 10 organic hits stay in order; a repeated URL is kept once and the list is not backfilled; fewer than 10 stays short; provider failure sets `search_error`, leaves the candidate, and leaves `searched_at` null; `POST /sites` with no confirmed candidate is 409; unknown discovery is 404
- [x] T013 [P] [US2] Add failing frontend tests in `frontend/tests/DiscoverPage.test.tsx` and `frontend/tests/App.test.tsx`: the button calls the sites endpoint; each site shows its title and URL; activating a site calls open-work for that URL in the chapters view and does not use `target=_blank`

### Implementation for User Story 2

- [x] T014 [US2] Add the site search in `backend/app/domain/discovery.py`: query `{confirmed original title} novel`, keep the first 10 organic results, drop a later duplicate URL, set `searched_at` only after sites are stored, and on `SearchError` return the existing friendly message without clearing the candidate
- [x] T015 [US2] Add `POST /api/discoveries/{discovery_id}/sites` (`searchDiscoverySites`, no body) in `backend/app/api/discoveries.py` and the path in `specs/001-portuguese-novel-reader/contracts/openapi.yaml` in the same change, so `backend/tests/test_openapi_routes.py` matches the app. 409 when no candidate is confirmed; 404 when the discovery is missing
- [x] T016 [US2] Add the client call in `frontend/src/api/client.ts` and wire **Procurar sites com novel** plus the ordered site list (title and address) in `frontend/src/pages/DiscoverPage.tsx`. A new title submit clears the previous name and sites before the next response
- [x] T017 [US2] Pass the chosen site URL from `frontend/src/pages/DiscoverPage.tsx` through `frontend/src/App.tsx` into `frontend/src/pages/ChaptersPage.tsx`, which opens it with the existing `POST /api/works`. An existing `source_url` reopens that work (`already_existed`) and does not create a second copy

**Checkpoint**: User Stories 1 and 2 work — title, button, sites, in-app chapter list

---

## Phase 5: User Story 3 - Ver os capítulos que a página escondia (Priority: P1)

**Goal**: A lista inclui episódios que o mesmo HTML traz fora das âncoras visíveis, na ordem da página, e avisa quando a página declara um total maior.

**Independent Test**: Abrir uma página com 7 âncoras `第1話`–`第7話` e episódios JSON posteriores, inclusive `第8話`. A lista traz esses posteriores. `publicEpisodeCount` maior que a lista mostra o aviso de lista incompleta. Links de navegação, comentários e outras obras ficam de fora.

### Tests for User Story 3 ⚠️

- [x] T018 [P] [US3] Add failing extractor tests in `backend/tests/test_chapter_extraction.py`: 7 episode anchors plus embedded episode objects (`id`, `title`, `publishedAt`) yield the later episodes in `publishedAt` then `id` order; each extra URL is an existing anchor with only the last segment replaced by that `id`; ids that do not fit that shape are ignored; a declared total greater than the distinct chapter URLs sets incomplete; no declared total leaves incomplete false; the fixture fetch is not called for any other URL
- [x] T019 [P] [US3] Add failing open/reopen tests in `backend/tests/test_open_work.py`: the same `source_url` stays one work; newly found chapter URLs are inserted; stored chapters are not deleted; `order_index` follows the page order; an existing `title_pt` is kept; `chapters_incomplete` null or `1` refetches that same `source_url` once; `0` does not refetch

### Implementation for User Story 3

- [x] T020 [P] [US3] Extend `extract_chapter_links` in `backend/app/domain/chapters.py` to also read episode objects embedded in the same HTML (`application/json`, including `__NEXT_DATA__`) and to report whether the page states a total greater than the chapters found. Build an extra URL only by substituting the episode `id` into the last path segment of an anchor already chosen as a chapter. Order extras by `publishedAt` then `id`, and do not duplicate a URL
- [x] T021 [P] [US3] Read and write nullable `chapters_incomplete` in `backend/app/persistence/works.py`, and add a merge that inserts missing chapter URLs without deleting existing rows, rewriting `order_index` to the page order (use temporary negative indexes to satisfy `UNIQUE (work_id, order_index)`)
- [x] T022 [US3] Use that extract-and-merge path in `backend/app/domain/works.py` on first open and when reopening a work whose `chapters_incomplete` is null or `1`. New chapters still go through the existing best-effort title fill; stored `title_pt` stays. Map the flag to the API boolean in `backend/app/api/works.py` and add `chapters_incomplete` on `Work` in `specs/001-portuguese-novel-reader/contracts/openapi.yaml` (`true` = page declared a larger total, `false` = it did not)
- [x] T023 [US3] Show a visible incomplete-list notice when `chapters_incomplete` is true in `frontend/src/pages/ChaptersPage.tsx`, and add the boolean to `frontend/src/api/types.ts`. Listed items are only the returned chapters. Direct URL open uses the same notice

**Checkpoint**: User Story 3 lists embedded episodes and warns when the page says the list is short

---

## Phase 6: User Story 4 - Pedir o capítulo que quero abrir (Priority: P1)

**Goal**: Um campo procura o capítulo na página já aberta. Um resultado é oferecido para abrir; vários pedem escolha; nenhum avisa e não inventa capítulo. A leitura segue a de hoje.

**Independent Test**: Numa página que contém `第12話`, pedir `12` e abrir o capítulo oferecido pela leitura já existente. Pedir `999` mostra que não está nesta página e cria zero capítulos. Consulta em branco não busca.

### Tests for User Story 4 ⚠️

- [x] T024 [P] [US4] Add failing tests in `backend/tests/test_chapter_lookup.py`: `query` `12` matches a chapter titled like `第12話`; a title-number and a 1-based position that point at different chapters both come back for the reader to choose; `999` returns `matches: []`, the “não está nesta página” message, and zero new chapter rows; blank or whitespace `query` is 400 `invalid_request` and does not fetch; `source_url` after a no-chapter page does not insert a work when nothing matches, and inserts a work only with chapters the page actually identifies when something matches; a lookup does not request any URL other than that work’s `source_url`
- [x] T025 [P] [US4] Add failing tests in `frontend/tests/ChaptersPage.test.tsx`: the chapter field is on an open work and after `no_chapters` for the address just submitted; empty submit does not call the API; one match renders a button and does not open the reader by itself; several matches render a choice; zero matches show `message`; open work sends `work_id`; the no-chapters case sends `source_url`; choosing a match opens the existing reader

### Implementation for User Story 4

- [x] T026 [US4] Implement lookup in `backend/app/domain/chapter_lookup.py` using the stored chapter list and, when `chapters_incomplete` is not false, the same `source_url` extract-and-merge from US3. A number matches the episode number in the title (`第12話`, `Episode 12`, `12화`, or a whole-number token) or, when titles are unnumbered, the 1-based page position. Other text matches a chapter title case-insensitively. Do not match site chrome. Do not invent a URL
- [x] T027 [US4] Add `POST /api/chapter-requests` in `backend/app/api/works.py` and the path plus `ChapterRequest` / `ChapterRequestResult` in `specs/001-portuguese-novel-reader/contracts/openapi.yaml` together. Body has `query` and exactly one of `work_id` or `source_url`. Empty `query` is 400 and does not search. Unknown `work_id` is 404. Invalid or unreachable `source_url` is 422 or 502 and creates no work. Empty matches include `message` and do not create a work. A hit on `source_url` creates or reopens the work and returns it in `work`
- [x] T028 [US4] Add the client function in `frontend/src/api/client.ts` and the chapter field in `frontend/src/pages/ChaptersPage.tsx` per `specs/004-original-name-chapter-request/contracts/client-screens.md`. Opening the offered chapter uses the existing `ReaderPage` path (anterior, próximo, volta à lista) with no reader layout change

**Checkpoint**: All four stories work — typed chapter opens the existing Portuguese reading

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Docs and full-suite validation across stories

- [ ] T029 [P] Update the discover/chapter notes in `README.md` so they describe the title search `{título} original name`, the button **Procurar sites com novel**, opening a result in Capítulos, and the chapter field — and no longer tell the reader to pick Japanese or Korean on that screen
- [ ] T030 Run the validation in `specs/004-original-name-chapter-request/quickstart.md` (`uv run pytest`, `npm test`, `npm run lint`) and fix regressions without a live model or a live search

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup — **BLOCKS** all user stories
- **User Stories (Phase 3–6)**: All depend on Foundational
- **Polish (Phase 7)**: Depends on the stories you intend to ship

### User Story Dependencies

- **User Story 1 (P1)**: After Foundational — no dependency on US2/US3/US4
- **User Story 2 (P1)**: After Foundational — backend `POST /sites` is testable with a candidate already stored. Frontend edits `frontend/src/pages/DiscoverPage.tsx` after US1 so the two stories do not rewrite that screen at the same time
- **User Story 3 (P1)**: After Foundational — no dependency on US1/US2. Direct URL open is enough
- **User Story 4 (P1)**: After Foundational for a lookup against chapters already stored. The refetch that finds a chapter absent from the stored list uses the extractor from US3 (`backend/app/domain/chapters.py`); do that Kakuyomu case after US3

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Domain helpers before API wiring before frontend
- Story complete before treating the next as required for MVP

### Parallel Opportunities

- T002 and T003 can run in parallel with T004 (different files). T005 follows T004
- T006 and T007 (US1 tests) can run in parallel
- T012 and T013 (US2 tests) can run in parallel
- T018 and T019 (US3 tests) can run in parallel; T020 and T021 can run in parallel after those tests
- T024 and T025 (US4 tests) can run in parallel
- After Foundational, US1’s backend (`backend/app/domain/discovery.py`) and US3’s extractor (`backend/app/domain/chapters.py`) are different files

---

## Parallel Example: User Story 1

```bash
# Tests together, then implementation:
# T006 backend/tests/test_discovery.py and backend/tests/test_original_name.py
# T007 frontend/tests/DiscoverPage.test.tsx

# After both tests fail for the right reason:
# T008 backend/app/domain/original_name.py
# then T009 backend/app/domain/discovery.py
# then T010 backend/app/api/discoveries.py
# then T011 frontend Discover page
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: A confirmed title shows the published original name and zero sites
5. Demo that screen before the sites button does anything

### Incremental Delivery

1. Setup + Foundational → schema and discovery contract ready
2. User Story 1 → original name, no sites (MVP)
3. User Story 2 → sites and in-app chapter list
4. User Story 3 → episodes embedded in the same page, plus the incomplete notice
5. User Story 4 → type a chapter and open the existing reading
6. Polish → quickstart suite

### Parallel Team Strategy

1. Finish Setup + Foundational together
2. Then one person can take US1 (discovery) and another US3 (chapter extract) on different backend files
3. US2 follows US1 on `DiscoverPage.tsx`. US4’s stored-list lookup can start after Foundational; the hidden-chapter lookup follows US3

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Verify tests fail before implementing
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Avoid: vague tasks, same file conflicts, cross-story dependencies that break independence
- Do not add a headless browser or a second site URL. Extra episode URLs come only from ids already in the fetched page
