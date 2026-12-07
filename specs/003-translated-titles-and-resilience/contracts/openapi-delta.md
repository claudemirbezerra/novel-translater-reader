# OpenAPI delta — títulos PT e resiliência

Aplicar estas mudanças em `specs/001-portuguese-novel-reader/contracts/openapi.yaml` (contrato canônico) durante a implementação. Este arquivo é o desenho; não substitui o YAML canônico sozinho.

## Schemas

### `WorkSummary`

Campos novos (não required):

| Campo | Tipo | Nota |
|-------|------|------|
| `source_title` | string, nullable | Título extraído da página; pode ser omitido/null. |
| `title_pt` | string, nullable | Nome em português; null = UI usa `source_title` ou `source_url`. |

### `Work`

Mesmos campos novos `source_title` e `title_pt` (nullable). `chapters[]` passa a usar `ChapterSummary` estendido.

### `ChapterSummary`

| Campo | Tipo | Nota |
|-------|------|------|
| `title` | string (já required) | Continua sendo o título de **origem**. |
| `title_pt` | string, nullable | Título em português; null = UI usa `title`. |

### `ChapterReading`

| Campo | Tipo | Nota |
|-------|------|------|
| `title` | string (já required) | **Display**: `title_pt` do capítulo se houver, senão título de origem (mesma regra da listagem). |
| `title_pt` | string, nullable | Opcional espelho do valor persistido; clientes podem usar só `title` se a API já coalescer o display em `title`. |

**Regra de implementação recomendada**: em `ChapterReading`, `title` MUST ser o valor de display (`title_pt ?? source title`) para o ReaderPage atual continuar mostrando um único campo. Incluir `title_pt` nullable no schema se o cliente quiser distinguir; senão basta coalescer em `title` e documentar no summary da operação.

Para `ChapterSummary` na listagem, preferir campos separados (`title` origem + `title_pt`) para a UI poder mostrar progresso (origem → PT) sem ambiguidade.

## Comportamento documentado (descriptions)

- `GET/POST /api/works` e `GET /api/works/{work_id}`: podem devolver `title_pt` null; não falham só porque a tradução de títulos falhou.
- `GET /api/works/{work_id}/chapters/{chapter_id}`: `502` `unreachable` — mensagem amigável inalterada; a causa fica só nos logs do servidor. `warning` quando a leitura anterior é mantida: idem, causa nos logs.

## Fora deste delta

- Sem novos paths.
- Sem novos códigos de erro.
- Preferências, descoberta e posição inalteradas.
