# Feature Specification: Nome original, sites e pedido de capítulo

**Feature Branch**: `004-original-name-chapter-request`

**Created**: 2026-12-07

**Status**: Draft

**Input**: User description: "Na tela de Descobrir novel, ao informar um título (ex.: Rodya the hammer), buscar no Google \"{título} original name\" e recuperar o nome original. Em seguida, o botão \"Procurar sites com novel\" busca \"{nome original} novel\" e traz os 10 principais sites. Clicar num site abre a lista de capítulos. Nessa lista, mostrar todos os capítulos da página, inclusive os que ficam numa seção fechada; se não der para mostrar todos, um campo para digitar o capítulo e procurá-lo nessa página. Ao selecionar o capítulo, traduzir como hoje."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Recuperar o nome original do título digitado (Priority: P1)

O leitor abre Descobrir novel, escreve um título que conhece (em inglês, português ou outra forma) e pede o nome original. O app faz uma busca no Google com esse título seguido das palavras `original name`. Quando a busca aponta o título original publicado da novel, o leitor vê esse nome — no idioma e na grafia em que a obra foi publicada — e vê o botão **Procurar sites com novel**. Uma tradução das palavras digitadas não serve. Nenhuma lista de sites aparece neste passo.

**Why this priority**: O leitor chega com um título em outra língua e precisa do nome original antes de achar onde ler. Esta história, sozinha, entrega esse nome e deixa claro o próximo passo, sem abrir capítulos.

**Independent Test**: Informar `Rodya the hammer`, pedir o nome original e conferir a busca `Rodya the hammer original name` e o nome original publicado, mais o botão, com zero sites listados. Repetir com um título que não corresponde a nenhuma novel e conferir o aviso, sem nome inventado e sem o botão de sites.

**Acceptance Scenarios**:

1. **Given** Descobrir novel aberto, **When** o leitor escreve `Rodya the hammer` e pede o nome original, **Then** a busca usada é `Rodya the hammer original name` e, quando essa busca recupera o título original publicado, o leitor vê `鉄槌のロージャ ～フラレた後のファンタジー～`, e não uma tradução das palavras digitadas.
2. **Given** um nome original já recuperado, **When** o leitor olha a tela, **Then** vê esse nome e o botão **Procurar sites com novel**, e ainda não vê lista de sites.
3. **Given** um título que corresponde a mais de uma novel, **When** o leitor pede o nome original, **Then** vê os nomes originais publicados para escolher um, e o botão de sites só vale para o nome escolhido. Nenhuma busca de sites ocorre antes da escolha.
4. **Given** um título vazio, só com espaços, ou que a busca não associa a um título original publicado, **When** o leitor pede o nome original, **Then** vê um aviso claro, nenhum nome inventado e nenhum botão de sites.
5. **Given** um nome original já mostrado, **When** o leitor muda o título e pede de novo, **Then** o nome anterior e qualquer lista de sites anterior saem da tela, e o resultado novo corresponde só ao título novo.
6. **Given** o leitor ainda está escrevendo o título, **When** acrescenta ou apaga uma letra sem pedir o nome original, **Then** nenhuma busca nova é feita.

---

### User Story 2 - Procurar sites e abrir a lista de capítulos (Priority: P1)

Com o nome original confirmado, o leitor clica em **Procurar sites com novel**. O app busca no Google esse nome seguido da palavra `novel` e mostra os 10 principais sites dessa busca, na ordem em que a busca os apresenta. Ao clicar num site, o leitor vai para a tela de lista de capítulos daquele endereço, dentro do app.

**Why this priority**: O nome original sem os sites não leva à leitura. Esta história, sozinha, leva um nome já confirmado até a lista de capítulos de um site escolhido.

**Independent Test**: Partir de um nome original já confirmado, por exemplo `鉄槌のロージャ ～フラレた後のファンタジー～`. Clicar no botão e conferir até 10 sites da busca com `novel` no fim. Clicar num endereço (por exemplo `https://kakuyomu.jp/works/1177354054885391346`) e chegar à lista de capítulos desse endereço, sem colar o endereço à mão.

**Acceptance Scenarios**:

1. **Given** o nome original `鉄槌のロージャ ～フラレた後のファンタジー～` confirmado, **When** o leitor clica em **Procurar sites com novel**, **Then** a busca usada é `鉄槌のロージャ ～フラレた後のファンタジー～ novel` e a tela mostra os 10 primeiros sites dessa busca, na ordem da busca, sem anúncios pagos. Cada site mostra o título do resultado e o endereço.
2. **Given** a busca devolve menos de 10 sites, **When** os resultados aparecem, **Then** a lista tem só esses sites, sem completar com sites inventados.
3. **Given** os sites visíveis, **When** o leitor clica num deles, **Then** abre a tela de lista de capítulos daquele endereço, no app, e não uma visita solta fora do fluxo de leitura.
4. **Given** esse endereço já era uma obra aberta, **When** o leitor clica nele de novo, **Then** a obra existente reabre, sem uma segunda cópia.
5. **Given** a busca de sites falha, **When** o leitor tinha um nome original confirmado, **Then** esse nome continua visível, a lista de sites mostra um erro claro e nenhum site inventado aparece.
6. **Given** o leitor ainda não clicou no botão, **When** o nome original acaba de ser recuperado, **Then** nenhuma busca de sites é disparada.

---

### User Story 3 - Ver os capítulos que a página escondia (Priority: P1)

O leitor chega à lista de capítulos de uma página — pelo site escolhido ou informando o endereço direto. A lista mostra os capítulos da obra que essa página contém, na ordem da página, inclusive os que ficam numa seção fechada ou fora do primeiro trecho visível. O caso que hoje só mostra os 7 primeiros, com o restante numa seção fechada da mesma página, passa a tratar esses capítulos seguintes como parte da obra. Links que não são capítulos da obra continuam de fora. Se nem todos os capítulos dessa página puderem entrar na lista, o leitor percebe que a lista pode estar incompleta, em vez de tomar os 7 primeiros pela obra inteira.

**Why this priority**: A lista curta impede o leitor de escolher um capítulo que a página tem, mas não mostra de imediato. Esta história, sozinha, corrige essa lista para quem já tem o endereço, sem depender da descoberta pelo título.

**Independent Test**: Abrir uma página que mostra de início só os primeiros capítulos (por exemplo 7) e guarda os demais numa seção fechada da mesma página. Conferir que os capítulos dessa seção entram na lista, na ordem da página, e que navegação do site, comentários e outras obras ficam de fora. Abrir um capítulo listado e conferir que a leitura em português segue o fluxo já existente.

**Acceptance Scenarios**:

1. **Given** uma página da obra que mostra de início só um trecho (por exemplo os 7 primeiros) e guarda mais capítulos numa seção fechada da mesma página, **When** o leitor abre a lista de capítulos, **Then** a lista inclui os capítulos dessa seção fechada, na ordem em que a página os apresenta, e não só o trecho inicial.
2. **Given** essa lista, **When** o leitor a percorre, **Then** links de navegação do site, comentários e outras obras não aparecem como capítulos.
3. **Given** a página não permite reunir todos os capítulos que ela ainda contém, **When** a lista é mostrada, **Then** o leitor vê que a lista pode estar incompleta, e os itens mostrados são só capítulos de fato encontrados nessa página.
4. **Given** um capítulo dessa lista, **When** o leitor o abre, **Then** a leitura em português, a ida ao anterior, ao próximo e a volta à lista funcionam como já funcionam hoje.
5. **Given** o leitor informa o endereço direto na tela de capítulos, sem passar por Descobrir novel, **When** a página tem capítulos em seção fechada, **Then** a mesma lista completa (ou o aviso de lista incompleta) vale para esse caminho.

---

### User Story 4 - Pedir o capítulo que quero abrir (Priority: P1)

Na lista de capítulos, o leitor pode digitar o capítulo que quer abrir. O app procura esse capítulo na página já aberta, inclusive numa seção que não estava no primeiro trecho visível. Se achar, o leitor seleciona e a leitura traduzida segue como hoje. Se a página não tiver esse capítulo, o leitor é avisado e nenhum capítulo é inventado.

**Why this priority**: Mesmo quando a lista não mostra tudo, o leitor precisa chegar a um capítulo que a página contém. Esta história, sozinha, entrega esse pedido numa página já aberta.

**Independent Test**: Numa página cuja lista visível não inclui um capítulo que a própria página contém, digitar o número ou o nome desse capítulo, ver o capítulo encontrado e abri-lo. Digitar um capítulo que não está na página e conferir o aviso, com zero capítulos inventados. Confirmar que abrir o capítulo encontrado usa a mesma leitura em português de hoje.

**Acceptance Scenarios**:

1. **Given** a tela de lista de capítulos de uma página, **When** o leitor olha a tela, **Then** há um campo para digitar o capítulo que quer abrir, esteja a lista completa ou não.
2. **Given** um capítulo que está nessa página mas não no trecho inicial (por exemplo além dos 7 primeiros, dentro da seção fechada), **When** o leitor digita o número ou o rótulo desse capítulo e pede a busca, **Then** o app encontra esse capítulo na mesma página e o oferece para abrir.
3. **Given** um único capítulo encontrado, **When** o leitor o seleciona, **Then** abre a leitura desse capítulo, com a mesma tradução em português e a mesma navegação (anterior, próximo e volta à lista) já usadas hoje.
4. **Given** mais de um capítulo da página combina com o que foi digitado, **When** o resultado aparece, **Then** o leitor escolhe qual abrir, e nenhum deles é aberto sozinho no lugar do outro.
5. **Given** o texto digitado não corresponde a nenhum capítulo dessa página, **When** o leitor pede a busca, **Then** vê um aviso de que esse capítulo não está nesta página, e nenhum capítulo inventado é criado.
6. **Given** o campo vazio ou só com espaços, **When** o leitor pede a busca, **Then** nada é procurado e a lista já mostrada permanece como estava.
7. **Given** o capítulo pedido só existiria em outra página do site, **When** o leitor pede a busca na página atual, **Then** o app não percorre o restante do site e responde que não encontrou o capítulo nesta página.

---

### Edge Cases

- Título vazio ou só com espaços: nenhuma busca, nenhum nome inventado, nenhum site.
- A busca do nome original devolve só o título digitado de novo, ou só uma tradução das palavras digitadas: isso não conta como nome original recuperado. O leitor vê o aviso e não segue para sites a partir de um nome inventado.
- Várias novels para o mesmo título: o leitor escolhe o nome original. A busca de sites usa só o escolhido e não mistura sites de outra novel.
- O nome recuperado traz pontuação, til ou escrita no idioma original: a busca de sites usa esse nome como foi confirmado, seguido de espaço e da palavra `novel`.
- O que a busca traz é uma manchete de site, um capítulo ou a palavra novel, e não o título da obra: o nome mostrado é o título original da novel, sem o nome do site e sem o título de um capítulo.
- A busca de sites devolve endereços repetidos: cada endereço aparece uma vez, na ordem da primeira ocorrência.
- Anúncio pago não entra nos 10 sites.
- Menos de 10 sites: a lista fica curta, sem itens inventados.
- Falha na busca do nome original ou na busca de sites: aviso claro, nome já confirmado permanece quando a falha é só a dos sites, e nada é inventado para preencher a tela.
- Site inacessível ou endereço sem destino válido: erro claro na lista de capítulos, sem obra com capítulos inventados.
- Página sem nenhum capítulo da obra: mensagem explícita de que não há capítulos, lista vazia, e o campo de pedir capítulo continua disponível para uma tentativa naquela página. Se o pedido também não achar, o aviso de “não está nesta página” aparece, sem capítulo inventado.
- Seção fechada mistura capítulos da obra com navegação, comentários ou outras obras: só os capítulos desta obra entram na lista.
- A lista não consegue incluir todos os capítulos que a página ainda contém: o leitor vê que a lista pode estar incompleta. Os 7 primeiros não são apresentados como se fossem a obra inteira.
- Número digitado: corresponde ao número com que a página apresenta o capítulo. Se a página não numera e só ordena, o número é a posição na ordem dos capítulos dessa obra na página (1 é o primeiro).
- Texto digitado: corresponde a um capítulo cujo título, nessa página, contém esse texto. Espaços a mais e diferença de maiúsculas e minúsculas não impedem o encontro. O texto não casa com navegação do site, comentários ou outras obras.
- Número e texto apontam capítulos diferentes: o leitor escolhe. Se apontam o mesmo capítulo, há um único resultado.
- Capítulo pedido fora desta página: aviso, sem seguir para outras páginas do site e sem inventar o capítulo.
- O mesmo site aberto outra vez: reabre a obra, sem duplicar a prateleira.
- Abrir o capítulo pela lista completa ou pelo pedido: a leitura em português, o glossário, anterior, próximo, volta à lista, tema e retomada da leitura permanecem os de hoje.
- Trocar o título em Descobrir novel no meio do fluxo: nome e sites anteriores não permanecem misturados com a busca nova.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Em Descobrir novel, o leitor MUST poder escrever um título e pedir o nome original. Digitar cada letra MUST NOT disparar uma busca nova; a busca ocorre quando o leitor conclui o título e pede o nome original.
- **FR-002**: Essa busca MUST ser no Google e MUST usar o título digitado, um espaço e as palavras `original name`. Para o título `Rodya the hammer`, a busca MUST ser `Rodya the hammer original name`.
- **FR-003**: O nome mostrado MUST ser o título original publicado da novel, na grafia publicada. MUST NOT ser uma tradução das palavras que o leitor digitou. MUST NOT ser o nome de um site, o título de um capítulo ou a palavra `novel` no lugar do título da obra.
- **FR-004**: Título vazio, título só com espaços, ou busca que não recupera um título original publicado MUST avisar o leitor, MUST NOT inventar um nome e MUST NOT oferecer a busca de sites.
- **FR-005**: Quando mais de uma novel corresponder ao título, o leitor MUST escolher um nome original publicado. A busca de sites MUST NOT ocorrer antes dessa escolha e MUST usar só o nome escolhido.
- **FR-006**: Com um único nome original confirmado, a tela MUST mostrar esse nome e o botão **Procurar sites com novel**. A busca de sites MUST NOT começar antes do clique nesse botão.
- **FR-007**: Ao clicar no botão, a busca MUST ser no Google e MUST usar o nome original confirmado, um espaço e a palavra `novel`. Para o nome `鉄槌のロージャ ～フラレた後のファンタジー～`, a busca MUST ser `鉄槌のロージャ ～フラレた後のファンタジー～ novel`.
- **FR-008**: A tela MUST mostrar os 10 primeiros sites dessa busca, na ordem em que a busca os apresenta. Anúncios pagos MUST NOT entrar na contagem. Endereço repetido MUST aparecer uma vez. Se houver menos de 10, MUST mostrar só os existentes. MUST NOT inventar sites.
- **FR-009**: Cada site MUST mostrar o título do resultado e o endereço, para o leitor reconhecer onde vai entrar.
- **FR-010**: Clicar num site MUST abrir, no app, a tela de lista de capítulos daquele endereço. MUST NOT exigir que o leitor cole o endereço de novo.
- **FR-011**: Abrir de novo um endereço já usado MUST reabrir a obra existente e MUST NOT criar uma segunda cópia.
- **FR-012**: Se a busca de sites falhar, o nome original confirmado MUST continuar visível, a área de sites MUST mostrar um erro claro e MUST NOT mostrar sites inventados.
- **FR-013**: Mudar o título e pedir o nome original de novo MUST descartar o nome e os sites da busca anterior.
- **FR-014**: A lista de capítulos MUST incluir os capítulos da obra presentes na página informada, na ordem dessa página, inclusive os que a página guarda numa seção fechada ou fora do primeiro trecho visível. No caso em que só os 7 primeiros aparecem de início e o restante está numa seção fechada da mesma página, esses capítulos seguintes MUST entrar na lista quando a página os contém.
- **FR-015**: A lista MUST omitir links que não são capítulos desta obra, como navegação do site, comentários e outras obras, mesmo quando aparecem misturados numa seção fechada.
- **FR-016**: Quando a lista não reúne todos os capítulos que a página ainda contém, o leitor MUST ser informado de que a lista pode estar incompleta. O trecho inicial MUST NOT ser apresentado como se fosse a obra inteira.
- **FR-017**: A tela de lista de capítulos MUST ter um campo para o leitor digitar o capítulo que quer abrir, tanto quando a lista está completa quanto quando está parcial ou vazia. O campo vale para quem chegou por um site e para quem informou o endereço direto.
- **FR-018**: Ao pedir o capítulo digitado, o app MUST procurar só na página já aberta, inclusive em seção fechada dessa página. Um número MUST casar com o número do capítulo na página ou, se a página não numera, com a posição na ordem dos capítulos da obra nessa página. Um texto MUST casar com o título de um capítulo dessa página que contenha esse texto, sem exigir a mesma capitalização.
- **FR-019**: Um único capítulo encontrado MUST ser oferecido para o leitor abrir. Vários MUST ser oferecidos para escolha. Nenhum encontrado MUST avisar que o capítulo não está nesta página. Campo vazio ou só com espaços MUST NOT disparar a procura.
- **FR-020**: O app MUST NOT percorrer outras páginas do site, um catálogo ou o restante do site para completar a lista ou para achar o capítulo pedido. Capítulo ausente desta página MUST NOT ser inventado.
- **FR-021**: Endereço vazio, malformado ou inacessível MUST produzir um erro claro e MUST NOT criar uma obra com capítulos inventados.
- **FR-022**: Página sem sequência de capítulos da obra MUST mostrar uma mensagem explícita e uma lista vazia, e o campo de pedir capítulo MUST continuar disponível nessa página.
- **FR-023**: Selecionar um capítulo, pela lista ou pelo pedido, MUST abrir a leitura em português já especificada, com anterior, próximo e volta à lista. Esta feature MUST NOT alterar a tradução literária, o glossário, o tema, a retomada da posição nem a releitura já guardada.
- **FR-024**: Nome original recuperado, lista de sites, inclusão dos capítulos de seção fechada, aviso de lista incompleta e pedido de capítulo encontrado ou recusado MUST ser verificáveis sem gerar uma tradução nova ao vivo.

### Key Entities

- **Consulta de nome original**: O título digitado, a busca `{título} original name` e o nome original publicado recuperado, ou a lista de nomes para o leitor escolher quando há mais de uma novel. Sem nome confirmado, não há busca de sites.
- **Consulta de sites**: O nome original confirmado, a busca `{nome original} novel` e até 10 sites, cada um com o título do resultado e o endereço, na ordem da busca.
- **Obra**: A novel aberta a partir do endereço escolhido. O mesmo endereço continua sendo uma única obra na prateleira.
- **Capítulo da página**: Um capítulo desta obra encontrado na página aberta, com a ordem em que a página o apresenta, esteja no trecho inicial ou numa seção fechada. Não inclui navegação, comentários nem outras obras.
- **Pedido de capítulo**: O número ou o texto que o leitor digitou, e o capítulo desta página que combinou — ou a ausência explícita, quando a página não tem esse capítulo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para o título `Rodya the hammer`, uma confirmação mostra o nome original publicado `鉄槌のロージャ ～フラレた後のファンタジー～` em até 30 segundos. O texto mostrado não é uma tradução das palavras digitadas. Um título que não corresponde a nenhuma novel produz 0 nomes inventados e 0 buscas de sites.
- **SC-002**: Em 100% das vezes, a busca de sites só começa no clique em **Procurar sites com novel**. Ao terminar só a busca do nome original, a tela mostra 0 sites.
- **SC-003**: A lista de sites tem os 10 primeiros resultados da busca `{nome original} novel`, na ordem dessa busca, sem anúncios pagos, ou menos resultados se a busca trouxer menos. Sites inventados: 0. Endereços repetidos na lista: 0.
- **SC-004**: Um clique num site abre a lista de capítulos daquele endereço, no app, sem colar o endereço. Em 100% desses cliques, a lista é a daquele endereço e de nenhum outro.
- **SC-005**: Numa página que mostra de início só os primeiros capítulos (por exemplo 7) e guarda os demais numa seção fechada da mesma página, os capítulos dessa seção entram na lista, na ordem da página. Na avaliação dessa página, todo capítulo da obra que está na seção fechada aparece na lista. Capítulos trazidos de outras páginas do site: 0. Links de navegação, comentários ou outras obras na lista: 0.
- **SC-006**: Quando a lista não reúne todos os capítulos que a página ainda contém, o leitor reconhece que ela pode estar incompleta em 100% desses casos, e não confunde o trecho inicial com a obra inteira.
- **SC-007**: Digitar um capítulo que está na página, inclusive um que não estava entre os primeiros visíveis, oferece esse capítulo para abrir em até 30 segundos. Digitar um capítulo que não está na página produz um aviso e 0 capítulos inventados, no mesmo prazo.
- **SC-008**: Depois de selecionar o capítulo, o leitor lê o português e alcança anterior, próximo e a lista com as mesmas ações de hoje, sem informar outro endereço, em 100% dos capítulos abertos por este fluxo.
- **SC-009**: Um leitor que começa em `Rodya the hammer` chega à lista de capítulos de um site escolhido sem sair do app para pesquisar à mão: título, nome original, botão, site, lista.

## Assumptions

- Há um único leitor neste app. Conta, login e uso por várias pessoas ficam fora desta feature.
- A interface com o leitor permanece em português. As mensagens de aviso são claras nesse idioma.
- Descobrir novel deixa de pedir japonês ou coreano e deixa de buscar sites automaticamente depois do título. O caminho desta tela é: título, busca `{título} original name`, nome original, clique em **Procurar sites com novel**, busca `{nome original} novel`, clique no site.
- O nome original é o título publicado da novel indicado por essa busca, não uma tradução das palavras digitadas e não a manchete inteira de um site. Se a busca não separar um título original publicado, o app avisa e não inventa.
- Quando há mais de uma novel, o leitor escolhe, no mesmo espírito da descoberta já existente. Não há campo livre para reescrever o nome: se o nome não servir, o leitor pede de novo com outro título.
- “10 principais sites” são os 10 primeiros resultados dessa busca, na ordem em que ela os mostra, sem anúncios pagos e sem uma lista prévia de sites permitidos. Um resultado que não hospeda a novel pode aparecer; ao abri-lo, a lista de capítulos vale as regras desta feature (lista vazia ou pedido sem resultado, sem capítulos inventados).
- Clicar num site abre a lista de capítulos daquele endereço. Isso substitui o comportamento em que ver os sites não abria capítulos. Informar um endereço direto na tela de capítulos continua possível, e a lista e o pedido de capítulo valem nos dois caminhos.
- “Mostrar todos” significa todos os capítulos desta obra que estão na página aberta, inclusive os de uma seção fechada ou fora do primeiro trecho visível. Não significa percorrer outras páginas, o catálogo do site ou a web.
- O pedido de capítulo procura só nessa página. Número segue a numeração da página ou, na falta dela, a posição na ordem dos capítulos da obra na página. Texto segue o título do capítulo nessa página.
- O campo de pedir capítulo fica na tela de lista mesmo quando a lista já mostra todos, para o leitor pedir um capítulo direto.
- Selecionar o capítulo não muda a leitura: prosa em português, glossário, anterior, próximo, volta à lista, tema, releitura já guardada e posição de leitura seguem as specs já aceitas.
- A busca do nome original não reutiliza as instruções de tradução literária dos capítulos.
- O resultado da descoberta vale na visita atual. Guardar um histórico de buscas fica fora desta feature.
- Enquanto uma busca ou a montagem da lista está em andamento, o leitor percebe que ainda não terminou, e uma lista vazia não é apresentada como “nada encontrado” antes do fim.
