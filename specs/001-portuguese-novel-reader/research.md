# Research: Leitor de novels em português

## Título original, sem inventar

**Decision**: A identificação do título usa um prompt versionado, separado do prompt literário dos capítulos. A resposta é JSON com `outcome` (`single`, `ambiguous`, `unrecognized`, `no_published_title`) e `candidates[].original_title` no idioma pedido (`ja` ou `ko`). O prompt proíbe traduzir as palavras digitadas e proíbe completar um título quando houver dúvida.

**Rationale**: A spec pede o título publicado da novel, não uma tradução. Um segundo prompt impede que as instruções literárias de capítulo vazem para a descoberta. JSON fixo deixa o teste padrão conferir a entrada e a falha sem chamar um modelo ao vivo.

**Alternatives considered**: Reusar o prompt literário (mistura prosa de capítulo com título). Traduzir as palavras como reserva (a spec rejeitou). Buscar o título no Google antes de identificá-lo (inverte o fluxo e não distingue novels homônimas).

## Várias novels

**Decision**: `single` segue para a busca. `ambiguous` devolve a lista e não busca até `POST /api/discoveries/{id}/selection`. A busca usa só o título escolhido mais a palavra `novel`.

**Rationale**: A spec exige a escolha do leitor antes dos sites. Buscar todas as candidatas misturaria obras.

**Alternatives considered**: Escolher a mais parecida em silêncio. Pedir confirmação mesmo quando só uma novel combina.

## Os 10 sites

**Decision**: Uma porta `WebSearch` devolve no máximo 10 resultados orgânicos para `{título original} novel`. Anúncios pagos são descartados. Se sobrarem menos de 10, a lista fica curta. A porta não abre esses sites e não cria capítulos. O teste padrão usa um dublê. A chamada real fica fora da suíte padrão.

O adaptador padrão não é a Custom Search JSON API. Ela está fechada para clientes novos e encerra em 2027-01-01. A busca de web inteira que a substitui no Google é restrita a parceiros. O adaptador configurável (`SEARCH_API_URL`, `SEARCH_API_KEY`) pede resultados orgânicos do Google a um provedor que os entregue em JSON. A referência de aceite continua sendo os 10 primeiros sites de uma busca no Google, sem anúncios.

**Rationale**: A spec compara a lista com o Google. Raspar o HTML do Google quebra com frequência e não é um contrato estável. A API oficial de web inteira não está disponível para este projeto.

**Alternatives considered**: Raspar `google.com/search`. Custom Search JSON API. Vertex AI Search / Agent Search, que cobre até um conjunto de domínios configurados, não a web inteira. Um índice próprio (Brave, Exa) não reproduz a ordem do Google que a spec usa como aceite.

## Capítulos na página informada

**Decision**: O backend baixa só o URL informado. Extrai os links na ordem do documento. Descarta `mailto`, `javascript`, âncora vazia e links de moldura (cabeçalho, rodapé, navegação do site, comentários, login, outras obras). O que restar, na ordem da página, é a lista. Zero links de capítulo produz `no_chapters` e não grava obra. A página em si não vira capítulo inventado.

**Rationale**: A constitution proíbe varrer o site e proíbe inventar capítulos a partir do HTML inteiro. A spec aceita a sequência presente naquela página, inclusive irmãos ligados a partir de uma página de capítulo.

**Alternatives considered**: Seguir "próximo" até o fim (varredura). Um seletor por site (não escala e foge da spec). Tratar todo link como capítulo.

## Texto do capítulo e português já pronto

**Decision**: Ao abrir um capítulo, o backend baixa só aquela página, extrai o texto principal e o divide em parágrafos por linha em branco. Uma porta de idioma marca o texto como português ou não. Se for português, a leitura é a prosa da página, sem modelo. Caso contrário, o prompt literário versionado recebe o texto e o glossário da obra. O resultado guardado é a leitura. A posição é o índice do parágrafo.

**Rationale**: A spec separa reescrita de prosa já em português e exige retomar o parágrafo, não um pixel. O glossário entra na entrada do prompt, que é o que a suíte padrão consegue travar.

**Alternatives considered**: Mandar o HTML inteiro ao modelo. Traduzir também o que já está em português. Guardar a posição em pixels.

## Cache da leitura

**Decision**: A leitura guardada vale quando o hash do texto-fonte e a versão do prompt literário são os mesmos. Mudou a fonte ou a versão do prompt, a próxima abertura gera de novo. Falha ao gerar, com leitura já guardada, devolve a leitura guardada e um aviso. Sem leitura guardada, devolve erro e não mostra texto pela metade.

**Rationale**: É o critério da spec e o teste sem modelo: a segunda abertura não chama o dublê.

**Alternatives considered**: Cache só por URL. Cache eterno ignorando mudança de prompt.

## Tema, prateleira e segredos

**Decision**: Tema (`light` ou `night`) e posição ficam no SQLite e saem pela API. O frontend não guarda isso como fonte da verdade. Chaves de modelo e de busca ficam em variáveis de ambiente e não entram no repositório. CORS libera só `FRONTEND_ORIGINS` (padrão `http://localhost:5173`, a porta padrão do Vite).

**Rationale**: A constitution manda persistir tema e posição neste instalador e restringe a origem do frontend. A porta 5173 é o padrão atual do Vite; se estiver ocupada, o Vite tenta a seguinte, e essa origem precisa estar em `FRONTEND_ORIGINS`.

**Alternatives considered**: `localStorage` como única cópia do tema (foge do SQLite da constitution). Proxy do Vite no lugar do CORS (a constitution exige a lista de origens).
