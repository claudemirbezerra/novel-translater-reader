# Research: Títulos traduzidos e resiliência do modelo

## 1. Onde guardar e como expor títulos em português

**Decision**: Colunas nullable `title_pt` em `chapter` e `work`; em `work` também `source_title` (texto extraído da página). No OpenAPI, campos opcionais/nullable `title_pt` em `WorkSummary`, `Work`, `ChapterSummary` e `ChapterReading`; `source_title` nullable em `Work`/`WorkSummary`. O campo existente `title` do capítulo permanece o texto de origem. A UI mostra `title_pt ?? title` (e `title_pt ?? source_title ?? source_url` para a obra).

**Rationale**: Extensão aditiva — não reinterpreta `title` já persistido e testado. Fallback imediato cumpre FR-007 (lista nunca bloqueia).

**Alternatives considered**:
- Fazer `title` virar o display e adicionar `source_title` no capítulo: muda semântica do contrato atual; risco em clientes/testes existentes.
- Tabela separada de traduções: complexidade sem ganho com um título por capítulo.

## 2. Extração do nome da obra

**Decision**: Ao abrir a página da obra (mesmo HTML já baixado em `open_work`), extrair nesta ordem: `meta property="og:title"`, depois `<title>`, depois o primeiro `<h1>` visível de texto. Normalizar whitespace; se vazio, `source_title` fica null e a UI usa o endereço.

**Rationale**: Uma passagem no HTML já obtido (constitution IV). `og:title` costuma ser o nome da novel em sites de leitura; `<title>` e `<h1>` cobrem o restante.

**Alternatives considered**:
- Ligar à descoberta (título publicado): a spec assume que Capítulos funciona sem Descobrir.
- Só `<title>`: muitas páginas embutem “Site | Novel | Capítulo” — og:title/h1 são melhores; limpeza leve de sufixos comuns pode entrar na implementação sem novo serviço.

## 3. Como traduzir títulos (literal)

**Decision**: Prompt versionado `title_translate_v1.md` + uma chamada LLM em lote: lista de strings de origem → lista alinhada em português. Usar a porta `Llm` existente. Se o texto já for português (`LanguageId.is_portuguese`), copiar para `title_pt` sem chamar o modelo. Falha da chamada: deixar `title_pt` null; não falhar `open_work`/`get_work`.

**Rationale**: Spec autoriza literal e reutilizar o provedor. Lote reduz 429. Sem dependência nova (constitution VIII).

**Alternatives considered**:
- API de tradução dedicada: fora do escopo; exigiria nova porta e segredo.
- Uma chamada por título: pior sob rate limit.
- Traduzir só no frontend: proibido (constitution V — modelo só no backend).

## 4. Quando traduzir (sync vs progressivo)

**Decision**: Best-effort síncrono no fluxo de abertura/`GET` da obra: após persistir capítulos (ou ao reabrir obra com `title_pt` faltando), tentar um lote de tradução e gravar o que vier. A resposta HTTP já inclui `title_pt` quando disponível. Se o modelo estiver lento/indisponível, devolve origem; um `GET` posterior pode completar títulos ainda null. Sem fila, sem endpoint de polling dedicado nesta versão.

**Rationale**: Spec permite mostrar original primeiro; síncrono best-effort evita fila (VIII) e mantém um único contrato GET/POST works. Opcionalmente o cliente pode re-buscar a obra após abrir se quiser atualizar — não obrigatório no aceite mínimo se a tradução completar na mesma request na maioria dos casos.

**Alternatives considered**:
- Job em background + SSE/poll: fila implícita, fora da stack fechada.
- Bloquear open_work até todos os títulos: piora latência da listagem.

## 5. Prompt literário v2 (original só na 1ª ocorrência)

**Decision**: Novo arquivo `literary_pt_v2.md` (cópia evoluída de v1). Alterar a constante `LITERARY` em `app/prompts/__init__.py` para `literary_pt_v2`. Na seção Glossário, trocar o “pode mostrar” por **deve** mostrar a forma original entre parênteses na primeira ocorrência quando `original_shown=false`, e nunca depois. Não editar `literary_pt_v1.md`. Cache de `Reading` por `prompt_version` já invalida só gerações novas.

**Rationale**: Constitution I — prompt versionado, artefato de produto; “MAY” da constitution permite exigir na versão nova. Leituras antigas intactas (FR-008).

**Alternatives considered**:
- Editar v1 in-place: quebra rastreio de versões e o contrato de cache.
- Pós-processar o texto no backend para injetar originais: frágil com flexão/contexto; o modelo + glossário já é o caminho.

## 6. Retry 429 / 5xx

**Decision**: Em `ChatCompletionsLlm.complete`, até **3 tentativas** no total. Retentar somente se `status_code == 429` ou `500 <= status_code <= 599`. Espera entre tentativas: **0,5s** depois da 1ª falha, **1,0s** depois da 2ª (injetável/substituível nos testes). Outros 4xx e erros de transporte httpx: falha imediata com `LlmError` (mensagem com status quando houver, sem vazar a API key). Opcional: honrar `Retry-After` em 429 se for número de segundos curto (≤ 5s); senão usar o backoff fixo.

**Rationale**: Spec pede poucas tentativas (2–3); cobre rate limit e instabilidade transitória. Testes atuais que esperam falha em 429/500 precisam de mock que falhe 3 vezes ou de client com `sleep` no-op e contagem de requests.

**Alternatives considered**:
- Retry também em timeout de rede: spec limita a 429/5xx.
- Library tenacity: dependência nova desnecessária para um loop curto.

## 7. Registrar causa do 502

**Decision**: Em `api/chapters.py`, ao mapear `GenerationFailed` → `ApiError(502, ...)`, fazer `logger.exception` ou `logger.error(..., exc_info=exc)` com a mensagem/causa encadeada. No domínio `read_chapter`, quando `LlmError`/`ValidationError` viram warning com leitura anterior, também `logger.warning` com a causa. Mensagem ao cliente permanece a string amigável atual.

**Rationale**: FR-013/014 — diagnóstico no instalador, UX inalterada. Usa `logging` já presente em `errors.py`.

**Alternatives considered**:
- Devolver causa no JSON de erro: vaza detalhe interno; spec proíbe.
- Tabela de incidentes no SQLite: overkill.

## 8. Contrato canônico vs pasta 003

**Decision**: Documentar o delta em `specs/003-.../contracts/`; na implementação, aplicar as mudanças em `specs/001-portuguese-novel-reader/contracts/openapi.yaml` e nos tipos/rotas, porque a suíte `test_openapi_routes` e o cliente leem o contrato de 001.

**Rationale**: Uma fonte OpenAPI evita drift. A pasta 003 guarda o desenho da feature para `/speckit-tasks`.

**Alternatives considered**: Duplicar openapi completo em 003 — risco de divergência.
