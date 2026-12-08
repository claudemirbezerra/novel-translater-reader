# Research: Nome original, sites e pedido de capítulo

## 1. Nome original vem da busca, não do modelo

**Decision**: `POST /api/discoveries` recebe só `{title}`. A confirmação dispara uma busca no adaptador atual com a consulta exata `{título normalizado} original name` (espaços internos colapsados). O nome mostrado é um trecho contíguo do título ou do snippet de um único resultado orgânico. Não há chamada ao modelo nem seletor japonês/coreano.

Extração, por resultado, sem juntar pedaços de resultados diferentes:

- Sequência contígua de hiragana, katakana, kanji ou hangul, podendo incluir espaço e `～〜~ー・`. Mínimo de 2 caracteres dessa escrita. A superfície guardada é a mais longa que aparece verbatim.
- Ou o trecho depois de um marcador no mesmo título/snippet: `original name`, `original title`, `原題`, `原作名`, até `|`, quebra ou fim. Serve para um original em escrita latina.
- Descartar o título digitado (mesma comparação já usada em `title_verify._squash`) e a própria frase `original name`.
- Se um candidato é prefixo de outro, fica o mais longo.
- Um candidato que não é prefixo de outro: `single` se só há um, `ambiguous` se há dois ou mais. Zero: `outcome=no_published_title`, sem botão de sites.
- Falha do provedor: `search_error` com a mensagem já usada nas buscas, `candidates` vazio, `outcome=unrecognized`. O cliente mostra o erro e não o texto de “novel não reconhecida”.

**Rationale**: A spec pede a busca `{título} original name` e proíbe nome inventado. O fluxo atual (`title_identify_v1` + confirmação) faz o modelo propor o título e só depois consulta `{título} novel`, e exige `ja` ou `ko`. Isso não é a consulta pedida. Exigir o trecho dentro de um único resultado impede montar um título que ninguém listou.

**Alternatives considered**: Manter o modelo e só mudar a frase da busca — ainda inventa um título antes da busca e mantém o idioma. Pedir ao modelo para “ler” os snippets — chama o modelo à toa e a spec pede verificação sem tradução nova. Mostrar os 10 links dessa primeira busca — a spec reserva os 10 sites para o botão.

## 2. Sites só no botão

**Decision**: Criar e selecionar uma candidata não dispara busca de sites. `POST /api/discoveries/{id}/selection` só grava a escolha quando `outcome=ambiguous`. `POST /api/discoveries/{id}/sites` busca `{nome original confirmado} novel` para a candidata única ou para a já escolhida. Sem candidata confirmada, `409`. Os sites são os 10 primeiros orgânicos, na ordem da busca, sem anúncios (o adaptador já descarta) e sem repetir endereço (a primeira ocorrência fica; não se completa a lista com o 11º). Menos de 10 permanece curto. Falha dessa busca deixa o nome visível e preenche `search_error`.

**Rationale**: FR-006 e SC-002: a lista de sites não aparece ao recuperar o nome. O código atual busca sites dentro de `create_discovery` e de `select_candidate`.

**Alternatives considered**: Reusar `POST /selection` também para o caso `single` — o botão da novel única não é uma “escolha entre várias”. Disparar a busca no cliente com a chave Serper — a chave ficaria no navegador.

## 3. Capítulos que o HTML traz fora das âncoras visíveis

**Decision**: Continuar a eleger o grupo de âncoras que já parece a lista (`extract_chapter_links`). Além disso, no mesmo HTML, ler registros de episódio embutidos (`application/json`, inclusive `__NEXT_DATA__`): objeto com `id` e `title` cujo `id` casa com o último segmento de uma âncora já eleita. O endereço do episódio extra é essa âncora com o segmento trocado pelo `id` — a forma vem da página, não de uma tabela de sites. Ordenar os extras por `publishedAt` e depois por `id`, e fundir com as âncoras sem duplicar URL. A ordem das âncoras visíveis prevalece quando coincide com essa ordenação.

Evidência (7 de dezembro de 2026, página `https://kakuyomu.jp/works/1177354054885391346`, um GET): 7 `href` de episódio (第1話–第7話); acordeões “第1章　人生は続く / 28話” até “最終章 / 15話”; `publicEpisodeCount` 160; 160 objetos `Episode` no Apollo state do mesmo documento, com `id`, `title` e `publishedAt`. Os 7 primeiros, ordenados por `publishedAt`, são exatamente as 7 âncoras. O 8º é `第8話　魔導の講義`. Nenhum segundo URL foi pedido.

`chapters_incomplete=true` só quando a própria página declara um total maior que os capítulos distintos obtidos (neste caso, `publicEpisodeCount` no objeto da obra). Sem total declarado, a lista encontrada é a lista, e o flag fica falso. Obra já aberta com flag nulo (linhas anteriores a esta feature) ou `true`: um novo GET da mesma `source_url` funde capítulos novos, sem segunda obra e sem apagar capítulo já guardado. `order_index` é reescrito para a ordem da página (índices temporários negativos por causa do UNIQUE). `title_pt` já gravado permanece; capítulo novo passa pelo preenchimento de título que a abertura já faz.

**Rationale**: A spec pede os capítulos da seção fechada da mesma página e proíbe ir a outra página. No exemplo real a seção fechada não está nas âncoras, mas os episódios estão no JSON da mesma resposta. Tratar isso como “inventar a partir do HTML inteiro” seria errado: só entram ids que usam a forma de endereço que as âncoras da lista já mostram. Um total declarado maior que a lista é o aviso de FR-016, em vez de apresentar os 7 como a obra inteira.

**Alternatives considered**: Browser para abrir o acordeão — novo runtime, JS de terceiros, fora do fetch único. Seguir `/works/{id}/episodes` ou a API do acordeão — outra página, vedado por FR-020, e desnecessário porque os 160 já estão no documento. Deixar os 7 links — reproduz a falha que a spec descreve.

## 4. Pedido de capítulo

**Decision**: `POST /api/chapter-requests` com `{query}` e exatamente um de `work_id` ou `source_url`. Consulta vazia ou só espaços: `400 invalid_request`, sem busca. Com obra, a procura usa a lista já guardada e, se `chapters_incomplete` não for falso, relê a mesma `source_url` e funde como acima. Sem obra (`no_chapters`), lê esse `source_url` uma vez; só grava a obra se achar capítulo de verdade.

- Número: capítulo cujo título traz esse número como número de episódio (`第12話`, `Episode 12`, `12화`, token inteiro). Se a página não numera títulos, o número é a posição 1-based na ordem da página.
- Texto: título que contém o texto, sem exigir a mesma capitalização; espaços a mais não impedem. Não casa navegação, comentário ou outra obra — a procura só anda na lista de capítulos desta obra.
- Número e posição apontam capítulos diferentes: os dois voltam, para o leitor escolher.
- Um resultado: a API devolve esse capítulo (gravando-o se ainda não estava) e o cliente oferece o botão de abrir. Não abre sozinho.
- Vários: a lista para escolha. Nenhum: `200` com `matches: []` e a mensagem de que o capítulo não está nesta página. Nenhum URL é fabricado.

Abrir o capítulo escolhido usa `GET /api/works/{id}/chapters/{chapter_id}` como hoje.

**Rationale**: O campo é o caminho quando a lista não mostrou o capítulo, e também um atalho quando mostrou (FR-017). A spec manda selecionar e então traduzir; a tradução não muda.

**Alternatives considered**: Abrir direto o único resultado — a spec diz que o leitor seleciona. Adivinhar `/episodes/{n}` — inventa endereço. Procurar no HTML bruto por qualquer `<a>` — volta a misturar moldura do site.

## 5. Clique no site abre a lista no app

**Decision**: Cada site mostra título e endereço. O clique não usa `target=_blank`. O shell troca para Capítulos e chama o `POST /api/works` já existente com esse endereço. Obra existente reabre (`already_existed`), sem segunda cópia. Endereço inválido ou página inacessível seguem `422` / `502` e não criam obra. `no_chapters` continua sem gravar obra: a tela mostra a mensagem e o campo de pedido com o endereço já informado. O pedido nessa situação usa `POST /api/chapter-requests` com `source_url`. Se achar um capítulo que a página identifica, aí sim grava a obra só com capítulos reais e devolve a obra. Se não achar, não grava nada. Com obra já aberta, o mesmo pedido segue por `work_id`.

**Rationale**: FR-010. O cliente já abre obra por endereço; falta ligar o resultado da descoberta a essa ação.

**Alternatives considered**: Link externo — sai do fluxo de leitura. Criar um endpoint novo que recebe o site e a descoberta — o open de obra já é o contrato.

## 6. Migração

**Decision**: `CREATE TABLE IF NOT EXISTS` não altera o `CHECK (target_language IN ('ja','ko'))`. Na subida, se `sqlite_master` ainda tiver esse `NOT NULL`, recriar só as tabelas `discovery`, `discovery_candidate`, `discovery_selection` e `discovery_site` com `target_language` nulo permitido. Consultas antigas somem; a spec limita a descoberta à visita atual. `work` e `chapter` não são recriados. `chapters_incomplete` entra por `ADD COLUMN` nulo (nulo = ainda não avaliado por este extrator).

**Rationale**: SQLite não remove CHECK no lugar. Descoberta não é a prateleira. Apagar obras para trocar um CHECK seria perda de leitura.

**Alternatives considered**: Gravar `ja` em toda consulta nova — mente no contrato. Deixar o idioma obrigatório e escondido — a tela deixou de perguntar o idioma.
