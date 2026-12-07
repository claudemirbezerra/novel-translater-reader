# Implementation Plan: Títulos traduzidos e resiliência do modelo

**Branch**: `003-translated-titles-and-resilience` (artefatos deste plano em `cursor/003-plan-titles-resilience-4740`) | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-translated-titles-and-resilience/spec.md`

## Summary

O leitor passa a ver o **nome da obra em português** e os **títulos dos capítulos traduzidos** (literal) na listagem e no topo da leitura. Gerações novas de capítulo usam `literary_pt_v2`, que **obriga** a forma original só na primeira ocorrência de cada entidade do glossário. O adaptador do modelo **repete** chamadas com 429/5xx (até 3 tentativas) e, quando a preparação falha com 502 (ou cai no aviso de leitura anterior), o backend **registra a causa** nos logs sem expor detalhe na tela.

Abordagem: estender Work/Chapter no SQLite e no OpenAPI com `title_pt` (e `source_title` na obra); extrair título da página ao abrir; traduzir títulos em lote via prompt curto `title_translate_v1` na porta LLM já existente; apontar `LITERARY` para v2; retries e logging no adaptador/rota. Decisões em [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+ (backend); TypeScript (frontend React + Vite) — já estabelecidos.

**Primary Dependencies**: FastAPI; React/Vite; porta LLM OpenAI-compatible (`ChatCompletionsLlm`); SQLite; httpx (já usado no adaptador).

**Storage**: SQLite local — novas colunas em `work` e `chapter` (ver [data-model.md](data-model.md)); migração via `_add_missing_columns`.

**Testing**: pytest (backend, dublês HTTP/LLM, sem rede); Vitest/RTL (frontend). Sem modelo ao vivo na suíte padrão.

**Target Platform**: Mesmo instalador (navegador + backend local).

**Project Type**: Web app backend/frontend separados (constitution V/VIII).

**Performance Goals**: Listagem utilizável imediatamente com títulos de origem; tradução de títulos best-effort na mesma abertura ou no `GET` da obra, sem fila. Retry total ≤ ~poucos segundos de espera acumulada (0,5s + 1s entre tentativas).

**Constraints**: Sem provedor de tradução novo; sem fila; sem segundo banco; segredos só em env; CORS inalterado; prompt literário versionado (não editar `literary_pt_v1` in-place).

**Scale/Scope**: Um leitor; dezenas de obras; três user stories (títulos PT, prompt v2, retry/log).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Resultado |
|-----------|-----------|
| I. Tradução literária | Passa. Corpo do capítulo continua literário via prompt versionado; v2 só endurece a 1ª ocorrência. Títulos usam tradução **literal** explícita na spec (fora do padrão literário do corpo). Glossário e porta de modelo preservados. |
| II. Do link à leitura | Passa. Fluxo URL → lista → capítulo inalterado; só enriquecem títulos e resiliência. |
| III. Leitura calma | Passa. Capítulos mostra nome da obra; sem novos painéis. |
| IV. Sem espelho do site | Passa. Só a página informada e capítulos já descobertos; extrair `<title>`/h1 da mesma página já baixada. |
| V. Contrato antes do paralelo | Passa. Delta OpenAPI e telas em [contracts/](contracts/); implementação atualiza o contrato canônico `specs/001-.../contracts/openapi.yaml`. |
| VI. Stories independentes | Passa. US1 títulos, US2 prompt v2, US3 retry/log — testáveis em separado após fundação já existente. |
| VII. Teste sem modelo ao vivo | Passa. Retries com MockTransport; títulos com LLM fake; prompt v2 por fixture de texto; log de 502 com caplog. |
| VIII. Simplicidade e segredos | Passa. Sem fila/banco/auth novos; reutiliza porta LLM. |

Revisão pós-Phase 1: artefatos não introduzem serviço externo novo nem quebram o corte frontend/backend. Gate permanece passando. Complexity Tracking vazio.

## Project Structure

### Documentation (this feature)

```text
specs/003-translated-titles-and-resilience/
├── plan.md              # este arquivo
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/
│   ├── openapi-delta.md # mudanças a aplicar no OpenAPI canônico
│   └── client-screens.md
├── checklists/
│   └── requirements.md
└── tasks.md             # só em /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/              # works.py, chapters.py — title_pt + log 502
│   ├── domain/           # open_work: extract title; title_translate; reading → LITERARY v2
│   ├── persistence/      # schema + works columns; _add_missing_columns
│   ├── providers/        # llm.py retries 429/5xx
│   └── prompts/          # literary_pt_v2.md, title_translate_v1.md
└── tests/                # llm retry, titles, 502 logging, prompt version

frontend/
├── src/
│   ├── api/types.ts      # title_pt / title na Work e Chapter
│   ├── pages/ChaptersPage.tsx  # nome da obra + títulos PT
│   └── pages/ReaderPage.tsx    # título display
└── tests/
```

**Structure Decision**: Continuar o layout backend/frontend já ratificado. Contratos desta feature são deltas; a implementação mergeia no OpenAPI de `001` (fonte única consumida pelos testes de contrato).

## Complexity Tracking

> Nenhuma violação a justificar.
