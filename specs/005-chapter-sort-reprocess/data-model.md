# Data model: Ordenação de capítulos e reprocessamento de tradução

Extensão do modelo em [../001-portuguese-novel-reader/data-model.md](../001-portuguese-novel-reader/data-model.md) e preferências já usadas pelo tema. Work/Chapter/`order_index` de descoberta **não** mudam de significado.

## ReaderPreference (estendido)

Tabela existente `reader_preference` (uma linha, `id = 1`).

| Campo | Regra |
|-------|--------|
| theme | Inalterado: `light` \| `night`. |
| chapter_sort | Novo. `source` (padrão) \| `reversed`. Preferência **global** do instalador. `source` = ordem de descoberta (`order_index` crescente). `reversed` = mesma sequência invertida para exibição e navegação anterior/próximo. |

### Validação

- Valores fora do enum → erro de pedido (não gravar).
- Ausência da coluna em DBs antigos → migração adiciona com default `source`.

### Migração SQLite

Em `init_db` / `_add_missing_columns`:

- `ALTER TABLE reader_preference ADD COLUMN chapter_sort TEXT NOT NULL DEFAULT 'source'`

(ou equivalente seguro se a tabela for recriada só em installs novos; installs existentes usam `_add_missing_columns`).

## Work / Chapter

Inalterados. `order_index` continua 0-based na ordem da página de origem. Respostas da API de obra listam capítulos por `order_index` crescente; a inversão é só no cliente conforme `chapter_sort`.

## Reading

Inalterado em schema. Comportamento:

| Evento | Efeito |
|--------|--------|
| GET capítulo sem `refresh` | Cache hit se `source_hash` + `prompt_version` batem (inalterado). |
| GET com `refresh=true` | Ignora cache hit; gera de novo; sucesso → substitui linha de `reading` daquele capítulo; falha → mantém linha anterior + `warning` na resposta. |
| Validação rejeita incompleto | Nada é gravado como sucesso daquela tentativa; retries/split existentes; se tudo falhar, mesmo desfecho que outras `GenerationFailed` / keep-prior. |

Não há coluna `incomplete` nem soft-delete: leituras antigas ruins são corrigidas só via `refresh`.

## Tradução incompleta (runtime, não persistida)

Conceito de validação:

| Campo | Regra |
|-------|--------|
| source_script_residue | Caracteres CJK/hangul no parágrafo traduzido após remover spans justificados (glossário / original entre parênteses). |
| outcome | Se residual for substancial → `ValidationError` (batch rejeitado). |

Não há tabela nova.

## Transições

```text
GET /preferences
  -> { theme, chapter_sort }

PUT /preferences { theme, chapter_sort }
  -> persiste ambos; posição de leitura intocada

ChaptersPage / ChapterNav
  -> ordena por order_index; se chapter_sort=reversed, inverte

GET .../chapters/{id}            (refresh ausente ou false)
  -> cache hit? servir : gerar + validar (incl. incompleto)

GET .../chapters/{id}?refresh=true
  -> sempre gerar + validar
  -> ok: upsert reading; served_from_cache=false
  -> falha com reading anterior: warning + prior paragraphs
  -> falha sem prior: 502 unreachable (log com causa)
```
