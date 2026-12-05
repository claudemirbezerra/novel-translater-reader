# Implementation Plan: Leitor de novels em português

**Branch**: `001-portuguese-novel-reader` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-portuguese-novel-reader/spec.md`

## Summary

O leitor tem um menu com dois destinos. Descobrir novel devolve o título original publicado em japonês ou coreano e, depois da novel certa, os 10 primeiros sites orgânicos de uma busca no Google para esse título mais a palavra novel. Capítulos continua o fluxo já especificado: endereço, lista na ordem da página, leitura literária em português, anterior/próximo/lista, tema noturno e retomada do parágrafo.

O backend FastAPI é o único que baixa páginas, chama o modelo e consulta a busca. O cliente React não faz nada disso. Os dois lados se encontram pelo contrato em [contracts/openapi.yaml](contracts/openapi.yaml). A suíte padrão usa dublês. Decisões em [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+ no backend (o ambiente local está em 3.14). TypeScript no frontend.

**Primary Dependencies**: FastAPI, com CORS e OpenAPI gerados pela aplicação. React montado pelo Vite. Porta de modelo compatível com um endpoint HTTP de chat, atrás de interface. Porta de busca configurável por ambiente. SQLite no processo do backend.

**Storage**: Um arquivo SQLite neste instalador. Ver [data-model.md](data-model.md).

**Testing**: pytest no backend, com dublês e SQLite temporário. Testes de componente no frontend. Sem modelo, busca ou site real na suíte padrão.

**Target Platform**: Navegador no telefone e no desktop, falando com o backend neste instalador.

**Project Type**: Aplicação web com backend e frontend separados.

**Performance Goals**: Lista de capítulos, ou o aviso de falha, em até 30 segundos quando a origem responde. Título da descoberta, ou o aviso, no mesmo prazo. Sites, ou `search_error`, em até 30 segundos depois que o título existe. Releitura com fonte e prompt iguais não chama o modelo.

**Constraints**: Sem conta, sem fila, sem segundo banco. Segredos só em ambiente. CORS só para `FRONTEND_ORIGINS`, padrão `http://localhost:5173`. Pedidos à origem da novel espaçados e com User-Agent próprio. A descoberta não abre os sites que lista.

**Scale/Scope**: Um leitor. Dezenas de obras na prateleira. Duas áreas de tela e a leitura do capítulo. Sete stories da spec, depois de uma fase fundacional.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Resultado |
|-----------|-----------|
| I. Tradução literária | Passa. Prompt de capítulo versionado, único, separado do prompt de título. Glossário por obra. Modelo atrás de porta. |
| II. Do link à leitura | Passa. URL, ordem da página, anterior/próximo/lista, posição e cache estão no contrato. |
| III. Leitura calma | Passa. Tema claro/noturno persistido. Cliente descrito em [contracts/client-screens.md](contracts/client-screens.md). |
| IV. Sem espelho do site | Passa com exceção registrada abaixo. Capítulos só buscam o URL informado e as páginas dos capítulos. A descoberta não abre esses sites. |
| V. Contrato antes do paralelo | Passa. OpenAPI é a fronteira. O navegador não extrai HTML. |
| VI. Stories independentes | Passa. A fase fundacional entrega API, SQLite, portas e prompts. As stories da spec permanecem separadas para `/speckit-tasks`. |
| VII. Teste sem modelo ao vivo | Passa. Suíte padrão em [quickstart.md](quickstart.md) usa dublês. |
| VIII. Simplicidade e segredos | Passa com exceção registrada abaixo. Stack fechada. Chaves fora do Git. |

Revisão depois do desenho: os artefatos de Phase 1 não acrescentam fila, banco extra, conta nem busca de páginas além do contrato. O gate segue passando, com as duas exceções abaixo.

## Project Structure

### Documentation (this feature)

```text
specs/001-portuguese-novel-reader/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── openapi.yaml
│   └── client-screens.md
└── tasks.md              # só em /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/              # rotas do OpenAPI
│   ├── domain/           # obras, leitura, descoberta
│   ├── persistence/      # SQLite
│   ├── providers/        # modelo, busca, páginas, idioma
│   └── prompts/          # literário e título, versionados
└── tests/

frontend/
├── src/
│   ├── pages/            # Descobrir novel, Capítulos, leitura
│   ├── components/       # menu, tema, texto
│   └── api/              # cliente do OpenAPI
└── tests/
```

**Structure Decision**: Backend e frontend separados, como a constitution fixa. Nenhum dos dois absorve o outro. Agentes de extração, de contrato e de tela podem trabalhar em pastas diferentes depois da fase fundacional.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Porta de busca externa, além do URL que o leitor cola | A spec pede os 10 primeiros sites de uma busca no Google para o título original mais a palavra novel. | A Custom Search JSON API está fechada para clientes novos e encerra em 2027-01-01. A busca oficial de web inteira é restrita a parceiros. Raspar o HTML do Google não é contrato estável. Um índice que não seja o Google falha o aceite da spec. |
| A descoberta consulta essa porta, o que a regra IV não listava | Sem os sites, a página de descoberta não existe. | Limitar o backend ao URL colado em Capítulos deixa a spec sem o primeiro item do menu. A exceção não autoriza abrir os sites nem gravar capítulos a partir deles. |
