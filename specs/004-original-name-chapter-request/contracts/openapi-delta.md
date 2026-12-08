# OpenAPI delta — nome original, sites e pedido de capítulo

Aplicar em `specs/001-portuguese-novel-reader/contracts/openapi.yaml` na implementação. Este arquivo é o desenho.

## `POST /api/discoveries`

- Body: `DiscoveryRequest` exige só `title`. Remover `target_language` do request.
- Não chama o modelo. `502` deixa de ser a falha de identificação por modelo. Falha do provedor de busca volta `200` com `search_error`.
- `single` e `ambiguous` voltam com `sites: []`. A busca `{título} original name` não devolve essa lista.
- Summary: recupera o nome original publicado e não busca sites.

## `POST /api/discoveries/{discovery_id}/selection`

- Continua exigindo `outcome=ambiguous` e `candidate_id` desta consulta (`409` / `404` como hoje).
- Não busca sites. A resposta traz a candidata escolhida e `sites` vazios, salvo sites já gravados por um `POST /sites` anterior da mesma escolha.

## `POST /api/discoveries/{discovery_id}/sites` (novo)

- `operationId`: `searchDiscoverySites`
- Sem body. Usa a candidata selecionada (a única, no `single`, ou a escolhida).
- `200`: `Discovery` com até 10 `sites` na ordem da busca `{original_title} novel`, ou `search_error` e o nome ainda presente.
- `404`: consulta inexistente.
- `409`: não há candidata confirmada (`ambiguous` sem seleção, ou outcome sem nome).

## `Discovery`

- `target_language` deixa de ser required e sai do enum obrigatório. Omitir nas consultas novas.
- `outcome` mantém o enum atual.
- `search_error` também cobre a falha da busca do nome original (candidatas vazias). No sucesso da busca de sites, ausente.
- `notice` pode continuar nulo. Não é mais “o modelo não foi confirmado”.

## `Work` e `GET/POST /api/works`, `GET /api/works/{work_id}`

Campo novo, não required para clientes antigos, mas a implementação sempre envia:

| Campo | Tipo | Nota |
|-------|------|------|
| `chapters_incomplete` | boolean | `true` quando a página declarou mais capítulos do que a lista contém. `false` quando não declarou sobra. |

`POST` no endereço já aberto continua `already_existed: true` e a mesma `id`. Pode acrescentar capítulos e atualizar o flag.

## `POST /api/chapter-requests` (novo)

- `operationId`: `requestChapter`
- Body `ChapterRequest`: `query` required. Exatamente um de `work_id` ou `source_url`.
- `200` schema `ChapterRequestResult`:
  - `matches`: array de `ChapterSummary` (zero ou mais), só capítulos desta página.
  - `work`: `Work`, presente só quando `source_url` achou capítulo e a obra foi gravada agora (ou reaberta se o endereço já existia).
  - `message`: string, presente quando `matches` está vazio. Texto: o capítulo não está nesta página.
- `400` `invalid_request`: `query` vazio ou só espaços, ou body sem exatamente um alvo. Não procura.
- `404`: `work_id` inexistente.
- `422` / `502`: `source_url` inválido ou página inacessível. Nenhuma obra é criada.
- `no_chapters` na abertura da obra continua sem gravar. O pedido com `source_url` também não grava se `matches` vier vazio. Grava só capítulos cujo endereço a página já identifica.

## Fora deste delta

`GET /api/works/{work_id}/chapters/{chapter_id}` não muda. É o abrir/traduzir depois da seleção.
