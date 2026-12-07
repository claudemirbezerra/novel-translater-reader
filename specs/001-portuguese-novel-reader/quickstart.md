# Quickstart: Leitor de novels em português

Validação da spec em [spec.md](spec.md). Contratos em [contracts/openapi.yaml](contracts/openapi.yaml) e [contracts/client-screens.md](contracts/client-screens.md). Dados em [data-model.md](data-model.md).

A suíte padrão não chama modelo, busca nem sites reais. Chaves reais ficam fora do repositório.

## Pré-requisitos

- Python 3.12 ou mais novo (neste ambiente, 3.14 serve)
- Node.js com o gerenciador do frontend
- Arquivo de ambiente local, não commitado, só para a checagem manual

Variáveis, vazias na suíte padrão:

```text
LLM_API_KEY
LLM_BASE_URL
LLM_MODEL
SEARCH_API_URL
SEARCH_API_KEY
FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

## Suíte padrão

Na raiz do backend, a suíte sobe a API contra SQLite temporário e dublês de modelo, idioma, busca e páginas.

```text
cd backend
python -m pytest
```

O esperado, sem rede:

- Página com capítulos grava a obra e a ordem dos links. Página sem capítulos, URL inválido ou página inacessível não grava obra.
- O mesmo endereço devolve `already_existed: true`.
- Abrir um capítulo em outra língua envia ao dublê o prompt literário versionado ativo (`literary_pt_v2` para gerações novas; ver também `specs/003-translated-titles-and-resilience/`) e o glossário. A segunda abertura não chama o dublê.
- Texto já em português não chama o dublê.
- Capítulo vazio, sem leitura anterior, responde `chapter_empty`. Com leitura anterior e falha nova, a leitura anterior volta com `warning`.
- Título vazio, novel não reconhecida e novel sem título no idioma não criam sites.
- Uma novel devolve o título original e no máximo 10 sites, sem anúncio.
- Duas novels não buscam até a seleção. A busca usa só a escolhida.
- Falha da busca mantém o título e preenche `search_error`.
- Tema `night` permanece depois de gravar e não altera a posição.
- Posição guarda capítulo e parágrafo e volta no `GET` da obra.

## Cliente

Na raiz do frontend:

```text
cd frontend
npm test
```

O esperado: menu com Descobrir novel e Capítulos; lista na ordem recebida; anterior, próximo e lista; tema noturno; nenhum pedido de HTML a um host de novel.

## Checagem manual

Não faz parte da suíte padrão. Sobe o backend e o Vite (`npm run dev`, porta 5173) com as chaves no ambiente local.

1. Em Descobrir novel, um título conhecido em inglês e coreano ou japonês mostra o título publicado, não uma tradução das palavras, e até 10 sites. Conferir a ordem com uma busca no Google para `{título} novel`, ignorando anúncios.
2. Um título que sirva a duas novels pede escolha e só então lista sites.
3. Colar um desses endereços em Capítulos lista os capítulos na ordem da página. Abrir um capítulo mostra português de prosa. Anterior, próximo e lista funcionam dentro do capítulo.
4. Recarregar continua no mesmo parágrafo e no mesmo tema.
5. Abrir o mesmo capítulo de novo não muda o texto se a página e o prompt não mudaram.

Prazo de referência: lista ou aviso em até 30 segundos quando a página de origem responde; o mesmo prazo para o título ou o aviso na descoberta, e para os sites depois que o título existe.
