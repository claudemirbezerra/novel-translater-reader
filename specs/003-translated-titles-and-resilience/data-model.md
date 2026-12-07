# Data model: Títulos traduzidos e resiliência do modelo

Extensão do modelo em [../001-portuguese-novel-reader/data-model.md](../001-portuguese-novel-reader/data-model.md). Persistência continua SQLite neste instalador. Glossário, Reading e Discovery **não** mudam de forma; só a versão ativa do prompt literário passa a ser `literary_pt_v2` para gerações novas.

## Work (estendido)

| Campo | Regra |
|-------|--------|
| id | Inalterado. |
| source_url | Inalterado; chave única. |
| created_at | Inalterado. |
| source_title | Nullable. Título/cabeçalho extraído da página de origem na abertura (ou na primeira oportunidade). Null se a página não tiver título identificável. |
| title_pt | Nullable. Nome da obra em português. Preenchido por cópia de `source_title` se já for português, ou por tradução literal. Null enquanto indisponível; a UI usa fallback. |

Reabrir o mesmo `source_url` não cria segunda obra. Se `source_title`/`title_pt` ainda forem null, um `GET`/`POST` posterior MAY preenchê-los sem recriar capítulos.

## Chapter (estendido)

| Campo | Regra |
|-------|--------|
| id, work_id, source_url, order_index | Inalterados. |
| title | Texto do link na página de origem (inalterado). |
| title_pt | Nullable. Título em português para listagem e leitura. Mesmas regras de preenchimento que `Work.title_pt`. |

Exibição: `title_pt` se presente, senão `title` (ou rótulo neutro se `title` vazio — ex. ordem).

## Reading / GlossaryEntry

Inalterados. `Reading.prompt_version` para gerações novas com corpo traduzido será `literary_pt_v2`. Leituras com `literary_pt_v1` permanecem válidas enquanto `source_hash` e essa versão coincidirem com o pedido de cache.

`GlossaryEntry.original_shown`: com v2, a primeira geração que encontra `original_shown=false` MUST marcar `true` após incluir o original na prosa.

## Tentativa de chamada ao modelo (não persistida)

Conceito de runtime, não tabela:

| Campo | Regra |
|-------|--------|
| attempt_index | 1..3 |
| http_status | Se houver resposta |
| outcome | success \| retryable (429/5xx) \| fatal |

Só `retryable` agenda nova tentativa com backoff. Não há persistência destas tentativas; o log do 502/aviso carrega a causa final.

## Migração SQLite

`CREATE TABLE IF NOT EXISTS` não altera tabelas existentes. Em `init_db` / `_add_missing_columns`:

- `ALTER TABLE work ADD COLUMN source_title TEXT`
- `ALTER TABLE work ADD COLUMN title_pt TEXT`
- `ALTER TABLE chapter ADD COLUMN title_pt TEXT`

Colunas novas nullable; obras antigas funcionam com fallback até a primeira tradução.

## Transições novas

```text
open_work HTML ok
  -> extract source_title (maybe null)
  -> chapters with title (source)
  -> best-effort title_translate batch
  -> work.title_pt / chapter.title_pt (maybe still null)

get_work with missing title_pt
  -> optional best-effort translate again
  -> same fallbacks

read_chapter generation
  -> system prompt = literary_pt_v2
  -> cache hit if source_hash + prompt_version match stored reading

LLM 429/5xx
  -> retry up to 3 attempts
  -> else LlmError -> GenerationFailed or keep prior Reading + warning
  -> log cause; 502 body stays friendly
```
