# Data model: Nome original, sites e pedido de capítulo

Estende [../001-portuguese-novel-reader/data-model.md](../001-portuguese-novel-reader/data-model.md) e o schema em `backend/app/persistence/schema.sql`. Obra, capítulo, leitura e glossário permanecem; a descoberta muda o que grava e a obra ganha um flag.

## Discovery

| Campo | Regra |
|-------|--------|
| id | Inalterado. |
| typed_title | Título confirmado pelo leitor, espaços internos colapsados. Vazio não grava busca. |
| target_language | Nulo nas consultas desta feature. Linhas antigas `ja`/`ko` deixam de existir na recriação da tabela (visita atual). |
| outcome | `empty_title`, `single`, `ambiguous`, `unrecognized`, `no_published_title`. Sem valor novo. |
| prompt_version | Nulo. Esta consulta não usa prompt. |

### DiscoveryCandidate

| Campo | Regra |
|-------|--------|
| id, discovery_id | Inalterados. |
| original_title | Trecho publicado achado num resultado orgânico. Não é tradução das palavras digitadas. |

### DiscoverySelection

Continua no máximo uma escolha. Em `single`, a candidata única é selecionada na criação, com `searched_at` nulo. Em `ambiguous`, a seleção só ocorre no `POST /selection` e também deixa `searched_at` nulo. `searched_at` passa a significar “a busca `{nome} novel` desta escolha terminou e os sites foram gravados”. Falha dessa busca não preenche `searched_at`, para o botão poder repetir.

### DiscoverySite

Até 10 linhas, `rank` 1..n na ordem dos orgânicos, endereço único. Sem sites até o `POST /sites`.

### Transições

1. Título vazio → `empty_title`, zero candidatas, zero sites. Sem chamada de busca.
2. Busca do nome falha → `unrecognized`, `search_error`, zero candidatas.
3. Busca volta sem nome original → `no_published_title`, zero candidatas, sem `search_error`.
4. Um nome → `single`, uma candidata selecionada, sites vazios.
5. Vários nomes → `ambiguous`, sem seleção, sites vazios. `POST /selection` grava a escolha e continua sem sites.
6. `POST /sites` com candidata confirmada → grava sites ou `search_error`. O nome permanece.
7. Novo título no cliente → outra discovery. A anterior sai da tela; não precisa ser apagada para o aceite.

## Work (estendido)

| Campo | Regra |
|-------|--------|
| id, source_url, created_at, source_title, title_pt | Inalterados. O mesmo `source_url` continua uma obra só. |
| chapters_incomplete | Nulo: ainda não avaliado por este extrator (obras de antes). `0`: a página não declarou total maior que a lista guardada. `1`: declarou total maior. Não apaga capítulos. |

Reabrir (`already_existed`) com flag nulo ou `1` relê essa mesma `source_url` e acrescenta capítulos cujo endereço ainda não existe. Não remove capítulo já lido. Reordena `order_index` para a ordem obtida da página.

## Chapter

Campos inalterados. Capítulo descoberto no JSON da página usa o `title` do registro e o endereço montado pela forma das âncoras da própria página. `title_pt` segue o preenchimento que a abertura já faz. Pedido de capítulo que acha um endereço novo insere a linha antes de devolvê-la; não cria capítulo sem endereço presente na página.

## Pedido de capítulo (não persistido)

| Campo | Regra |
|-------|--------|
| query | Texto do leitor, depois de cortar as pontas. Vazio não consulta. |
| work_id ou source_url | Um dos dois. `work_id` quando a obra já está na prateleira. `source_url` quando a abertura respondeu `no_chapters` e ainda não há obra. |
| matches | Zero, um ou mais capítulos desta página, cada um com `id`, `title`, `title_pt`, `order_index`. |
| work | Presente quando o pedido por `source_url` achou capítulo e gravou a obra. Ausente quando não achou: a prateleira não ganha linha. |
| message | Presente quando não há match: o capítulo não está nesta página. |

## Reading / GlossaryEntry / ReaderPreference

Inalterados. Abrir o capítulo selecionado usa a leitura, o cache e a navegação já especificados.
