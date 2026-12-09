# Research: Ordenação de capítulos e reprocessamento de tradução

## 1. Preferência de ordenação na API de preferências (não na obra)

**Decision**: Estender `GET`/`PUT /api/preferences` e a tabela `reader_preference` com `chapter_sort`: enum `source` (padrão) | `reversed`. A API de obras continua devolvendo `chapters[]` na ordem de descoberta (`order_index` crescente). O cliente aplica a ordenação de exibição na listagem e em anterior/próximo.

**Rationale**: A constitution (II) exige listar na ordem da fonte na descoberta; inverter na persistência da obra reescreveria `order_index` e confundiria merge/pedido de capítulo. Preferência global no instalador (assumida na spec) encaixa no padrão já usado pelo tema. Sem campo por obra = menos schema e UI.

**Alternatives considered**: Query `?sort=` em `GET /works/{id}` — duplica a regra em todo consumidor e não persiste sozinha. Coluna `chapter_sort` em `work` — contradiz a assunção de preferência global e complica merge. Só `localStorage` no frontend — quebra a regra de persistir preferências no instalador via API (tema já é SQLite).

## 2. Reprocessar via `refresh=true` no GET de leitura

**Decision**: Acrescentar parâmetro de query opcional `refresh` (boolean, default `false`) em `GET /api/works/{work_id}/chapters/{chapter_id}`. Com `refresh=true`, o domínio **ignora o cache hit** e força nova geração; em sucesso grava/substitui a `reading`; em falha mantém a leitura anterior e devolve `warning` (padrão já existente), com causa nos logs. O cliente mostra botão “Reprocessar” que chama o GET com `refresh=true`, mantendo os parágrafos anteriores visíveis até a resposta (ou estado de regeneração explícito).

**Rationale**: Um único path; sem POST novo; alinhado a “forçar refresh” sem inventar recurso. A constitution (II) exige cache quando fonte+prompt não mudam — a spec desta feature define exceção **somente** sob ação explícita do leitor; o default do GET sem `refresh` permanece cache.

**Alternatives considered**: `POST .../retranslate` — segundo path e corpo vazio só para side-effect. Apagar a `reading` no cliente e reabrir — race, e um GET normal poderia ainda achar cache se o delete falhasse. Bump artificial de `prompt_version` — suja o versionamento do prompt.

## 3. Detecção de prosa residual na língua de origem

**Decision**: Em `validate_model_reading`, após parse/contagem/comprimento, rejeitar o batch com `ValidationError` quando um parágrafo traduzido ainda contém **prosa substancial** em escrita de origem típica (CJK / hangul), medida por densidade de caracteres dessa escrita **depois** de remover spans justificados: formas `source_form` do glossário existente/atualização e trechos entre parênteses imediatamente após forma portuguesa (padrão de primeira ocorrência). Limiar: rejeitar se a fração de caracteres de escrita de origem restantes no parágrafo for alta o bastante para indicar bloco não traduzido (calibrar com fixtures; alvo — falhar cópia quase literal do japonês, passar prosa PT com um nome original entre parênteses). A rejeição entra no retry/split já existente em `reading.py`; logs já registram a mensagem da `ValidationError`.

**Rationale**: Capítulos “salvos com japonês” passaram validação de JSON/comprimento sem checar língua. Reaproveitar `ValidationError` evita novo pipeline. Não marcar leituras antigas incompletas no banco: o botão `refresh` recupera o passado; gerações novas ficam protegidas.

**Alternatives considered**: Classificador/LLM “está em português?” — custo e flaky. Flag `incomplete` na `reading` — schema e UI extras sem benefício se refresh existe. Heurística só por % de kana/kanji sem exceções de glossário — falsos positivos na primeira ocorrência. Reescrever o prompt literário só — ajuda, mas não impede aceitar resposta ruim.

## 4. Anterior/próximo seguem a ordem de exibição no cliente

**Decision**: `ChapterNav` e a listagem em `ChaptersPage` compartilham a mesma função de ordenação derivada de `preferences.chapter_sort` + `order_index`. O backend não calcula vizinhos.

**Rationale**: Vizinhos já são 100% cliente hoje. Manter assim evita mudar `ChapterReading` e duplicar a preferência no domínio de leitura.

**Alternatives considered**: Campos `previous_id`/`next_id` na API — exigiria passar sort em todo GET de capítulo.

## 5. Escopo de simplicidade (FR-013)

**Decision**: Sem filas, jobs, status de “capítulo quebrado” na lista, nem painel de diagnóstico. UI: toggle/controle de ordem + botão reprocessar. Backend: uma coluna de preferência, um query param, uma checagem de validação.

**Rationale**: Spec e constitution VIII pedem o mínimo que resolve os três problemas.

**Alternatives considered**: Fila de reprocessamento em lote; badge “incompleto” na lista — úteis depois, fora do escopo atual.
