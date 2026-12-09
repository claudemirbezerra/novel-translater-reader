# OpenAPI delta — ordenação e reprocessamento

Aplicar estas mudanças em `specs/001-portuguese-novel-reader/contracts/openapi.yaml` (contrato canônico) durante a implementação. Este arquivo é o desenho; não substitui o YAML canônico sozinho.

## Schemas

### `Preferences`

| Campo | Tipo | Required | Nota |
|-------|------|----------|------|
| `theme` | `light` \| `night` | sim (já existe) | Inalterado. |
| `chapter_sort` | `source` \| `reversed` | sim | Novo. Default de implementação para DBs antigos / GET sem valor: `source`. |

`GET` e `PUT /api/preferences` passam a exigir/devolver os dois campos. `PUT` sem `chapter_sort` é inválido (cliente sempre envia o objeto completo, como já faz com `theme`).

## Paths

### `GET /api/works/{work_id}/chapters/{chapter_id}`

Novo parâmetro de query:

| Nome | In | Schema | Required | Default |
|------|-----|--------|----------|---------|
| `refresh` | query | boolean | não | `false` |

Descrição a documentar na operação:

- `refresh=false` (omitido): comportamento atual — servir cache quando fonte e versão do prompt não mudaram.
- `refresh=true`: forçar nova geração; em sucesso substituir a leitura guardada; em falha, se houver leitura anterior, mantê-la e preencher `warning`; senão `502` `unreachable` com mensagem amigável. Causa técnica só nos logs.

Respostas e schema `ChapterReading` **inalterados** (incluindo `served_from_cache`, `warning`).

## Fora deste delta

- Sem novos paths.
- Sem novos códigos de erro.
- `Work` / `ChapterSummary` / ordem de `chapters[]` inalterados (sempre ordem da fonte).
- Descoberta e posição inalteradas.
