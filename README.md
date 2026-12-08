# Leitor de novels em português

Aplicação web para descobrir uma novel pelo título, listar os capítulos de uma página de novel e ler cada capítulo em português do Brasil, como prosa e não como tradução palavra por palavra. Funciona para novels escritas em japonês ou coreano.

O que dá para fazer:

- **Descobrir novel**: você digita o título (em inglês ou como conhece). O app busca `{título} original name`, mostra o nome original publicado e, no botão **Procurar sites com novel**, lista até 10 sites. Clicar num site abre a obra em Capítulos.
- **Capítulos**: você cola o endereço da página de uma novel (ou chega por um site da descoberta). O app lê a lista de capítulos na ordem da página, inclui episódios que o HTML já traz fora das âncoras visíveis, avisa se a lista pode estar incompleta e oferece um campo para pedir um capítulo pelo número ou título.
- **Leitura**: abrir um capítulo mostra o texto em português, com os botões Anterior, Próximo e Voltar à lista.
- **Tema claro ou noturno**: a escolha fica gravada e volta igual depois de recarregar.
- **Continuar de onde parou**: o app grava o parágrafo no topo da tela. Ao voltar, "Continuar leitura" abre o capítulo nesse parágrafo.

## Como o app funciona

```text
Navegador (React)  ──HTTP/JSON──►  API (FastAPI)  ──►  SQLite
                                        │
                                        ├──► modelo de linguagem (API compatível com OpenAI)
                                        ├──► API de busca (estilo Serper)
                                        └──► páginas de novel (um GET por página)
```

O navegador só fala com a API do próprio projeto. Quem busca páginas de novel, chama o modelo e consulta a busca é o backend.

### Descobrir novel

1. A confirmação do título dispara uma busca `{título} original name` (sem pedir japonês ou coreano e sem chamar o modelo para inventar o nome).
2. O nome original é um trecho que aparece num resultado orgânico. Sem nome publicado, ou com falha da busca, a tela avisa e não lista sites.
3. Com um nome confirmado (único ou escolhido entre vários), o botão **Procurar sites com novel** busca `{nome original} novel` e lista até 10 sites. Essa busca não roda ao recuperar o nome.
4. Clicar num site abre Capítulos com aquele endereço. Se a busca de sites falhar, o nome continua na tela e a falha vem num aviso.

### Capítulos e leitura

1. A página informada é baixada uma vez. Âncoras de capítulo e episódios embutidos no mesmo HTML entram na lista, na ordem da página. Só essa página e os capítulos abertos são baixados; cada host recebe no máximo uma requisição a cada 1,5 s, com User-Agent próprio. Na mesma abertura, o app tenta extrair o nome da obra e traduzir (de forma literal) o nome e os títulos dos capítulos para o português; se a tradução de títulos falhar, a listagem continua com o texto de origem. Se a página declarar um total maior que a lista, um aviso diz que a lista pode estar incompleta.
2. O campo **Capítulo** procura na página já aberta (ou no endereço após `no_chapters`). Um resultado vira botão para abrir; vários pedem escolha; nenhum avisa que não está nesta página e não inventa capítulo.
3. Ao abrir um capítulo, o texto é extraído da página. Se já estiver em português, é mostrado como veio. Se não, o modelo escreve a versão literária com o prompt ativo (`literary_pt_v2`) e o glossário da obra (nomes e termos recorrentes, para que um nome não mude de forma entre capítulos). Leituras antigas geradas com `literary_pt_v1` permanecem válidas no cache enquanto a fonte e essa versão coincidirem.
4. A resposta do modelo é validada (mesmo número de parágrafos, sem texto a menos ou a mais) antes de ser guardada.
5. A leitura fica em cache, chaveada pelo conteúdo da página de origem e pela versão do prompt. Abrir o mesmo capítulo de novo não chama o modelo e não muda o texto. Se a página ou o prompt mudar e a nova geração falhar, a leitura anterior volta com um aviso (a causa fica só nos logs do servidor).

### Segurança das requisições

O endereço colado pelo leitor não é confiável. O backend só abre `http` e `https`, recusa endereços de loopback, rede privada e metadados de nuvem (inclusive em redirecionamentos), limita o tamanho da resposta e fixa o IP já verificado para a conexão. As chaves ficam só em variáveis de ambiente.

## Estrutura do repositório

```text
backend/            API em Python
  app/api/          rotas HTTP (discoveries, works, chapters, position, preferences)
  app/domain/       regras: descoberta de título, lista de capítulos, leitura, validação
  app/persistence/  SQLite (obras, capítulos, leituras, glossário, posição, preferências)
  app/providers/    adaptadores: modelo, busca, páginas, idioma (e dublês para testes)
  app/prompts/      prompts versionados
  tests/            testes (sem rede, sem modelo real)
frontend/           app React + TypeScript + Vite
  src/pages/        Descobrir, Capítulos, Leitor
  src/components/   menu, navegação entre capítulos, tema
  src/api/          cliente da API
specs/              especificação, plano, contrato OpenAPI e tarefas (Spec Kit)
```

Cada serviço externo é uma porta com um adaptador real e um dublê em memória. Por isso a suíte de testes roda sem chaves e sem internet.

## Rodando o projeto

### Pré-requisitos

- Python 3.12 ou mais novo e [uv](https://docs.astral.sh/uv/)
- Node.js e npm
- Um modelo com endpoint compatível com OpenAI (`/chat/completions`) — API na nuvem **ou** Ollama local — e uma chave de uma API de busca no formato Serper. A busca é necessária para Descobrir; o modelo, para traduzir títulos e a prosa. Listar capítulos e ler texto já em português não usam o modelo.
- (Opcional) Docker com GPU NVIDIA, se for usar Ollama local

### 1. Configurar o ambiente

Na raiz do repositório:

```powershell
Copy-Item .env.example .env
```

Preencha o `.env` (ele não é versionado):

| Variável | Para que serve |
| --- | --- |
| `LLM_BASE_URL` | URL base do endpoint compatível com OpenAI |
| `LLM_API_KEY` | chave do modelo (no Ollama local use qualquer valor, ex. `ollama`) |
| `LLM_MODEL` | nome do modelo |
| `SEARCH_API_URL` | URL da API de busca |
| `SEARCH_API_KEY` | chave da busca |
| `FRONTEND_ORIGINS` | origens do frontend aceitas pelo CORS (padrão `5173`/`5174` em `localhost` e `127.0.0.1`) |
| `DATABASE_PATH` | opcional; padrão `backend/data/reader.sqlite3` |

Sem as chaves o app sobe, mas as ações que dependem delas respondem com um erro claro.

#### Ollama local (Docker)

Com Docker + GPU NVIDIA:

```powershell
docker compose -f docker-compose.ollama.yml up -d
docker exec -it ollama ollama pull qwen2.5:7b
```

No `.env`:

```env
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:7b
```

Reinicie o backend depois de mudar o `.env`.

### 2. Subir o backend

```powershell
cd backend
uv sync
uv run uvicorn app.main:app --port 8000
```

A API fica em `http://127.0.0.1:8000` e a documentação interativa em `/docs`. O banco SQLite é criado na primeira execução.

### 3. Subir o frontend

Em outro terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abra a URL que o Vite imprimir (em geral `http://localhost:5173`, ou `5174` se a `5173` estiver ocupada). Se o backend estiver em outro endereço, defina `VITE_API_BASE_URL` (padrão `http://127.0.0.1:8000`). Se o frontend rodar em outra porta além de `5173`/`5174`, inclua essa origem em `FRONTEND_ORIGINS`.

### 4. Usar

1. Em **Descobrir novel**, digite um título e confirme. Veja o nome original; clique em **Procurar sites com novel** e abra um resultado em Capítulos.
2. Em **Capítulos**, você também pode colar o endereço da página de uma novel (por exemplo `https://kakuyomu.jp/works/1177354054885391346`) e clicar em Abrir. Use o campo **Capítulo** para pedir um número ou título quando a lista estiver longa ou incompleta.
3. Clique num capítulo (da lista ou do pedido). A primeira abertura chama o modelo e pode levar alguns segundos; as seguintes vêm do cache.
4. Use **Tema noturno** no topo para trocar o tema. Feche e volte: **Continuar leitura** retoma no parágrafo em que você parou.

## Testes

```powershell
cd backend
uv run pytest

cd ../frontend
npm test
npm run lint
npm run build
```

A suíte não chama modelo, busca nem sites reais. Ela também confere que todas as rotas estão no contrato `specs/001-portuguese-novel-reader/contracts/openapi.yaml` e que nenhuma chave é versionada.

A checagem manual, com chaves reais, está em [`specs/001-portuguese-novel-reader/quickstart.md`](specs/001-portuguese-novel-reader/quickstart.md).

## API

Contrato completo em [`contracts/openapi.yaml`](specs/001-portuguese-novel-reader/contracts/openapi.yaml).

| Método | Rota | Função |
| --- | --- | --- |
| `GET`, `PUT` | `/api/preferences` | tema (`light` ou `night`) |
| `POST` | `/api/discoveries` | buscar o nome original (`{título} original name`); sem sites |
| `POST` | `/api/discoveries/{discovery_id}/selection` | escolher um nome quando há mais de um |
| `POST` | `/api/discoveries/{discovery_id}/sites` | buscar até 10 sites (`{nome} novel`) |
| `GET`, `POST` | `/api/works` | listar a prateleira, abrir uma obra por endereço |
| `GET` | `/api/works/{work_id}` | obra, capítulos em ordem e posição de leitura |
| `GET` | `/api/works/{work_id}/chapters/{chapter_id}` | leitura em português do capítulo |
| `PUT` | `/api/works/{work_id}/position` | gravar o parágrafo em que o leitor está |
| `POST` | `/api/chapter-requests` | pedir um capítulo na página aberta (ou no `source_url` após `no_chapters`) |

## Limites conhecidos

- A descoberta do nome original depende dos resultados da busca `{título} original name`. Se o nome publicado não aparecer nos resultados, o app prefere "sem título publicado" a inventar um nome.
- Em falhas transitórias do provedor (429 ou 5xx), o backend tenta de novo até três vezes (com curta espera) antes de desistir. Se mesmo assim a geração falhar, o capítulo mostra "Não foi possível preparar a leitura deste capítulo agora" (ou mantém a leitura anterior com aviso); a causa detalhada fica nos logs do servidor. Capítulos já traduzidos não dependem do provedor.
- A tradução dos títulos da obra/capítulos é best-effort e independente da prosa literária: se falhar, a listagem mostra o título de origem e a obra continua utilizável.
- O app lê páginas com texto no HTML. Páginas que montam o texto só com JavaScript não são suportadas.
- Os dados ficam num SQLite local, para uma pessoa só, sem login.
