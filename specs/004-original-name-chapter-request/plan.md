# Implementation Plan: Nome original, sites e pedido de capítulo

**Branch**: `004-original-name-chapter-request` (artefatos deste plano em `cursor/plan-original-name-chapters-c63f`) | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/004-original-name-chapter-request/spec.md`

## Summary

Descobrir novel deixa de pedir japonês ou coreano e deixa de chamar o modelo. O título confirmado dispara uma busca `{título} original name` no adaptador já existente; o nome original é um trecho que aparece numa resposta orgânica, nunca uma tradução inventada. O botão **Procurar sites com novel** é que dispara `{nome original} novel` e lista até 10 sites. Clicar num site abre a obra na tela de capítulos.

Na lista, os capítulos passam a incluir os que a página só guarda fora dos links visíveis, quando o próprio HTML já traz esses episódios (no Kakuyomu citado, 7 âncoras e 160 episódios no JSON da mesma resposta). Se a página declarar mais capítulos do que foi possível ler, a lista avisa que pode estar incompleta. Um campo procura o capítulo pedido só nessa página. Abrir o capítulo segue a leitura já existente.

Decisões em [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+ (backend); TypeScript (frontend React + Vite) — já estabelecidos.

**Primary Dependencies**: FastAPI; React/Vite; adaptador de busca Serper (`SerperWebSearch`); fetch de uma página (`HttpFetcher`). Sem modelo novo e sem browser.

**Storage**: SQLite local. `discovery.target_language` passa a aceitar vazio (consultas antigas podem ser descartadas: valem só a visita). `work.chapters_incomplete` registra se a página declarou mais capítulos do que a lista guardou. Ver [data-model.md](data-model.md).

**Testing**: pytest com busca e HTML fixos, sem rede e sem modelo. Vitest/RTL no cliente. Sem suíte ao vivo.

**Target Platform**: O mesmo instalador (navegador + backend local).

**Project Type**: Web app com backend e frontend separados (constitution V/VIII).

**Performance Goals**: Nome original e lista de sites em até 30 segundos, uma busca por confirmação. Abrir a página da obra continua uma única leitura dessa URL. Pedido de capítulo em até 30 segundos, reutilizando a página já lida quando a lista está completa.

**Constraints**: Sem fila, sem segundo banco, sem segredo novo. Sem percorrer outras páginas do site. Sem prompt literário novo. Sem campo para reescrever o nome original. Busca de sites só no clique do botão. Capítulo ausente desta página não é inventado.

**Scale/Scope**: Um leitor. Quatro histórias: nome original, sites e abertura da lista, capítulos embutidos na página, pedido de capítulo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Resultado |
|-----------|-----------|
| I. Tradução literária | Passa. O corpo do capítulo, o glossário e o prompt literário não mudam. O nome original sai da busca, não de uma tradução das palavras digitadas. |
| II. Do link à leitura | Passa. O site escolhido vira o endereço informado. A lista continua a ordem da página. Episódio sem link visível entra só se o mesmo HTML já o identifica e a forma do endereço já aparece numa âncora dessa página. Se a página declarar mais capítulos do que isso, o aviso de lista incompleta substitui uma lista curta silenciosa. Nada é inventado. |
| III. Leitura calma | Passa. O campo de capítulo fica na lista, não na leitura. A tela de leitura não ganha painel. |
| IV. Sem espelho do site | Passa. A descoberta não abre os sites sozinha. Abrir um site baixa só aquele endereço. O JSON de episódios é o corpo dessa resposta, não um segundo pedido. Pedido de capítulo não segue outro URL. |
| V. Contrato antes do paralelo | Passa. Delta em [contracts/openapi-delta.md](contracts/openapi-delta.md) e telas em [contracts/client-screens.md](contracts/client-screens.md), aplicados ao OpenAPI canônico de `001` na implementação. |
| VI. Stories independentes | Passa. US1 (nome, sem sites), US2 (botão de sites e abrir a lista), US3 (capítulos embutidos e aviso), US4 (campo de pedido) testam-se em separado sobre a fundação já existente. |
| VII. Teste sem modelo ao vivo | Passa. Busca e HTML são fixos. Esta feature não chama o modelo para descobrir o nome. A leitura, se exercida, usa o dublê já existente. |
| VIII. Simplicidade e segredos | Passa. Reusa Serper e o fetch. Sem browser, sem fila, sem serviço novo. A chave de busca continua em variável de ambiente. |

Revisão pós-Phase 1: os contratos não acrescentam serviço nem um segundo fetch de catálogo. O gate permanece passando. Complexity Tracking vazio.

## Project Structure

### Documentation (this feature)

```text
specs/004-original-name-chapter-request/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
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
│   ├── api/discoveries.py      # POST sem idioma; POST /sites separado da seleção
│   ├── api/works.py            # chapters_incomplete; POST /api/chapter-requests
│   ├── domain/discovery.py     # não busca sites na criação nem na seleção
│   ├── domain/original_name.py # trechos do resultado orgânico
│   ├── domain/chapters.py      # âncoras + episódios embutidos no mesmo HTML
│   ├── domain/chapter_lookup.py
│   ├── domain/works.py         # merge ao reabrir; flag de lista incompleta
│   ├── persistence/            # schema discovery e coluna da obra
│   └── providers/search.py     # já descarta anúncio; dedupe fica no domínio
└── tests/

frontend/
├── src/
│   ├── App.tsx                 # site escolhido abre Capítulos
│   ├── api/types.ts
│   ├── api/client.ts
│   ├── pages/DiscoverPage.tsx  # sem idioma; botão Procurar sites com novel
│   └── pages/ChaptersPage.tsx  # aviso e campo de capítulo
└── tests/
```

**Structure Decision**: O corte backend/frontend permanece. O contrato canônico continua `specs/001-portuguese-novel-reader/contracts/openapi.yaml`; esta feature só descreve o delta.

## Complexity Tracking

> Nenhuma violação a justificar.
