# Implementation Plan: Ordenação de capítulos e reprocessamento de tradução

**Branch**: `005-chapter-sort-reprocess` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-chapter-sort-reprocess/spec.md`

## Summary

Três melhorias no leitor local, sem novos serviços: (1) **reprocessar** um capítulo já guardado via ação explícita na leitura (`refresh` no GET do capítulo), substituindo a tradução só em sucesso; (2) **preferência de ordenação** da lista (`source` | `reversed`) persistida junto do tema, com anterior/próximo seguindo a mesma ordem de exibição; (3) **rejeitar traduções incompletas** que ainda trazem prosa substancial na língua de origem, reaproveitando o retry/split de validação já existente e registrando a causa nos logs.

Abordagem: estender `Preferences`/`reader_preference`; query `refresh` no contrato de leitura; checagem de escrita de origem em `reading_validation` (sem painel técnico na UI). Decisões em [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+ (backend); TypeScript (frontend React + Vite) — já estabelecidos.

**Primary Dependencies**: FastAPI; React/Vite; porta LLM OpenAI-compatible; SQLite; validação de leitura já em `app.domain.reading_validation`.

**Storage**: SQLite local — coluna nova em `reader_preference` para ordenação (ver [data-model.md](data-model.md)); leituras continuam na tabela `reading` existente (substituição no reprocessamento bem-sucedido).

**Testing**: pytest (backend, dublês HTTP/LLM, sem rede); Vitest/RTL (frontend). Sem modelo ao vivo na suíte padrão.

**Target Platform**: Mesmo instalador (navegador + backend local).

**Project Type**: Web app backend/frontend separados (constitution V/VIII).

**Performance Goals**: Alternar ordenação é imediato (só reordena a lista em memória). Reprocessar tem o mesmo custo de uma geração nova. Validação de completude é O(tamanho do batch), sem I/O extra.

**Constraints**: Sem fila, sem segundo banco, sem auth; descoberta e `order_index` na fonte intactos; cache de releitura permanece o padrão salvo `refresh=true`; segredos só em env; CORS inalterado; FR-013 — sem complexidade desnecessária.

**Scale/Scope**: Um leitor; dezenas de obras; três user stories (reprocessar, ordenação, validação de incompleto).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Resultado |
|-----------|-----------|
| I. Tradução literária | Passa. Corpo continua literário; validação de incompleto reforça prosa em português; glossário/primeira ocorrência não contam como falha. |
| II. Do link à leitura | Passa. Descoberta e `order_index` da fonte inalterados; ordenação invertida é preferência de **exibição**. Cache de releitura permanece; `refresh` é exceção **só** sob ação explícita do leitor (FR-002). |
| III. Leitura calma | Passa. Um controle de ordem na listagem e um botão de reprocessar na leitura; sem painéis novos. |
| IV. Sem espelho do site | Passa. Sem crawl novo. |
| V. Contrato antes do paralelo | Passa. Delta OpenAPI + telas em [contracts/](contracts/); implementação atualiza o canônico `specs/001-.../contracts/openapi.yaml`. |
| VI. Stories independentes | Passa. US1 refresh, US2 sort, US3 incomplete validation — testáveis em separado. |
| VII. Teste sem modelo ao vivo | Passa. Fake LLM / fixtures de validação; preferências e ordenação sem rede. |
| VIII. Simplicidade e segredos | Passa. Estende preferências e validação existentes; sem fila/auth/serviço novo. |

Revisão pós-Phase 1: artefatos não introduzem serviço externo nem quebram o corte frontend/backend. Gate permanece passando. Complexity Tracking vazio.

## Project Structure

### Documentation (this feature)

```text
specs/005-chapter-sort-reprocess/
├── plan.md              # este arquivo
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/
│   ├── openapi-delta.md
│   └── client-screens.md
├── checklists/
│   └── requirements.md
└── tasks.md             # só em /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/              # preferences.py (chapter_sort); chapters.py (refresh query)
│   ├── domain/           # reading.py (force regenerate); reading_validation.py (source-script leftover)
│   └── persistence/      # preferences schema + get/set chapter_sort
└── tests/                # preferences, refresh/cache bypass, incomplete validation

frontend/
├── src/
│   ├── api/              # types + client (preferences, readChapter refresh)
│   ├── pages/            # ChaptersPage sort control; ReaderPage reprocess
│   └── components/       # ChapterNav respects display order
└── tests/
```

**Structure Decision**: Continuar o layout backend/frontend já ratificado. Contratos desta feature são deltas; a implementação mergeia no OpenAPI de `001` (fonte única consumida pelos testes de contrato).

## Complexity Tracking

> Nenhuma violação a justificar.
