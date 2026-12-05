# Feature Specification: Leitor de novels em português

**Feature Branch**: `001-portuguese-novel-reader`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Leitor em português de novels em outra língua. O leitor informa o URL de uma página, o app lista os capítulos nessa ordem e, ao abrir um capítulo, traduz com o prompt literário versionado e o glossário da obra. No capítulo há anterior, próximo e volta à lista. Layout responsivo e calmo, com tema noturno. Cache da tradução e posição de leitura. Seguir a constitution."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ver os capítulos a partir do link (Priority: P1)

O leitor cola o endereço de uma página da novel e vê os capítulos dessa obra, na mesma ordem em que aparecem na página. Se a página não apresentar uma sequência de capítulos, o leitor vê uma mensagem clara e nenhuma lista inventada.

**Why this priority**: Sem a lista não há o que ler. Esta história, sozinha, já entrega o mapa da obra e impede que uma página sem capítulos vire texto solto.

**Independent Test**: Informar um endereço de uma página que lista capítulos e conferir a ordem. Informar uma página sem sequência de capítulos e conferir a mensagem explícita, com zero capítulos inventados.

**Acceptance Scenarios**:

1. **Given** uma página que apresenta os capítulos da obra em sequência, **When** o leitor informa o endereço, **Then** a lista mostra esses capítulos na ordem da página e omite links que não são capítulos da obra (navegação do site, comentários, outras obras).
2. **Given** uma página sem sequência de capítulos, **When** o leitor informa o endereço, **Then** o leitor vê uma mensagem de que não há capítulos e a lista fica vazia.
3. **Given** um endereço vazio, malformado ou inacessível, **When** o leitor tenta abrir a página, **Then** vê um erro claro e nenhuma obra com capítulos inventados é criada.
4. **Given** uma obra já aberta a partir daquele endereço, **When** o leitor informa o mesmo endereço de novo, **Then** a obra existente é reaberta, sem uma segunda cópia na prateleira.

---

### User Story 2 - Ler o capítulo em português literário (Priority: P1)

O leitor abre um capítulo e lê o texto em português como prosa de novel. A tradução privilegia voz, diálogo e contexto da cena. Nomes e termos recorrentes da obra permanecem estáveis de um capítulo para outro.

**Why this priority**: A leitura em português é o valor do produto. A lista sem esta história não cumpre o pedido; esta história, com um capítulo já identificado, já entrega uma leitura.

**Independent Test**: Abrir um capítulo já identificado de uma obra e ler o português. Conferir que a prosa não é um decalque palavra por palavra e que um nome recorrente usa uma única forma em português nos capítulos dessa obra.

**Acceptance Scenarios**:

1. **Given** um capítulo com texto legível em outra língua, **When** o leitor o abre, **Then** o texto apresentado está em português e lê-se como narração e diálogo de novel, não como tradução ao pé da letra.
2. **Given** uma entidade que reaparece na obra, **When** o leitor percorre mais de um capítulo, **Then** essa entidade usa uma única forma em português em toda a obra.
3. **Given** a primeira ocorrência de uma entidade na obra, **When** ela aparece no texto, **Then** a forma original pode ser mostrada nessa ocorrência e não volta a ser repetida nas seguintes.
4. **Given** um capítulo sem corpo legível, **When** o leitor o abre, **Then** vê uma mensagem clara e não vê um texto incompleto apresentado como tradução pronta.
5. **Given** uma página que já está em português, **When** o leitor abre o capítulo, **Then** a prosa original é a leitura, sem uma reescrita que altere o texto.

---

### User Story 3 - Seguir a leitura sem voltar à lista (Priority: P2)

No capítulo aberto, o leitor vai ao capítulo anterior, ao próximo e de volta à lista dos capítulos. Não precisa colar outro endereço nem depender de voltar no histórico do navegador.

**Why this priority**: A leitura contínua é o uso diário depois que a lista e a tradução existem. Sozinha, demonstra a navegação entre capítulos já conhecidos.

**Independent Test**: Com uma obra de pelo menos três capítulos e o do meio aberto, acionar anterior, próximo e lista, cada um numa ação, e chegar ao destino certo.

**Acceptance Scenarios**:

1. **Given** um capítulo que não é o primeiro nem o último, **When** o leitor pede o próximo, **Then** abre o capítulo seguinte na ordem da lista.
2. **Given** o mesmo capítulo, **When** o leitor pede o anterior, **Then** abre o capítulo anterior na ordem da lista.
3. **Given** qualquer capítulo aberto, **When** o leitor pede a lista, **Then** volta à lista de capítulos dessa obra.
4. **Given** o primeiro capítulo, **When** o leitor olha a navegação, **Then** não há destino anterior, e a lista e o próximo continuam disponíveis.
5. **Given** o último capítulo, **When** o leitor olha a navegação, **Then** não há destino seguinte, e a lista e o anterior continuam disponíveis.

---

### User Story 4 - Ler com calma, de dia ou de noite (Priority: P2)

A tela de leitura é limpa no telefone e no desktop. O texto domina a página. O leitor escolhe leitura noturna ou tema claro, e a escolha continua valendo na próxima visita.

**Why this priority**: O conforto de leitura é parte do pedido e pode ser julgado num capítulo já aberto, sem depender da qualidade da tradução nem de retomar uma leitura já feita.

**Independent Test**: Abrir um capítulo num telefone e num desktop, alternar o tema, sair e voltar, e conferir que o texto cabe na tela e que o tema escolhido permanece.

**Acceptance Scenarios**:

1. **Given** um capítulo aberto numa tela estreita de telefone, **When** o leitor lê, **Then** o texto cabe sem rolagem horizontal e as ações de anterior, próximo e lista continuam alcançáveis.
2. **Given** o mesmo capítulo numa tela de desktop, **When** o leitor lê, **Then** a medida da linha permanece confortável para leitura longa e a página não enche de painéis alheios ao capítulo.
3. **Given** o tema claro ativo, **When** o leitor escolhe leitura noturna, **Then** o capítulo passa ao tema noturno sem perder o ponto da leitura.
4. **Given** a leitura noturna escolhida, **When** o leitor sai e volta depois, **Then** o tema noturno continua ativo. O mesmo vale para o tema claro.

---

### User Story 5 - Retomar a leitura já feita (Priority: P3)

O leitor fecha o capítulo no meio e, ao voltar, continua do mesmo ponto. Reler um capítulo cujo texto de origem não mudou mostra a mesma tradução. Obras já abertas permanecem na prateleira deste leitor.

**Why this priority**: Evita retrabalho e perda de lugar. Depende de já existir uma tradução e uma posição, então vem depois das histórias de ler e de navegar, mas o aceite dela se demonstra só com uma obra já lida.

**Independent Test**: Ler um capítulo até um parágrafo intermediário, sair e voltar à obra: o mesmo capítulo, o mesmo ponto e o mesmo texto em português. Repetir a abertura sem mudança da origem e conferir que o texto não foi reescrito.

**Acceptance Scenarios**:

1. **Given** um capítulo traduzido e lido até um parágrafo intermediário, **When** o leitor sai e volta a essa obra, **Then** o mesmo capítulo reabre nesse parágrafo.
2. **Given** um capítulo já traduzido, origem e versão das instruções literárias inalteradas, **When** o leitor abre o capítulo de novo, **Then** o português apresentado é o mesmo texto da leitura anterior.
3. **Given** o texto de origem de um capítulo alterado desde a última leitura, **When** o leitor abre esse capítulo, **Then** a leitura passa a refletir a origem nova.
4. **Given** uma nova versão das instruções literárias da obra, **When** o leitor abre um capítulo já guardado, **Then** a leitura segue a versão nova, não a redação antiga.
5. **Given** duas obras já abertas, **When** o leitor volta à prateleira, **Then** as duas continuam disponíveis, cada uma com a própria posição de leitura.

---

### Edge Cases

- Endereço vazio, sem destino válido ou inacessível: erro claro, sem capítulos inventados e sem obra fantasma na prateleira.
- Página só com navegação do site, comentários ou outras obras: mensagem de que não há capítulos e lista vazia.
- Página de um capítulo que também aponta para outros capítulos da mesma obra: a lista contém apenas esses capítulos, na ordem em que aparecem nessa página, sem buscar o restante do site.
- Primeiro capítulo sem anterior e último sem próximo: a ação inexistente não leva a outro capítulo; a volta à lista permanece.
- Capítulo sem texto legível, ou falha ao preparar a leitura: mensagem clara. Se já existir uma leitura pronta desse capítulo, ela permanece disponível. Um texto pela metade não é apresentado como capítulo concluído.
- O mesmo endereço informado outra vez: reabre a obra, sem duplicar a prateleira.
- Origem do capítulo mudou: a próxima abertura acompanha a origem nova. Origem e versão das instruções iguais: a redação em português permanece.
- Versão nova das instruções literárias: a próxima abertura usa a versão nova.
- Nome com pequenas diferenças de grafia na origem: uma única forma em português na obra.
- Leitura noturna numa tela estreita: o texto continua dentro da largura da tela, com anterior, próximo e lista alcançáveis.
- Trocar o tema no meio do capítulo: o ponto da leitura não volta ao início.
- Obra já em português: a prosa da página é a leitura, sem reescrita.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O leitor MUST poder informar o endereço de uma página para abrir uma obra.
- **FR-002**: O sistema MUST listar os capítulos dessa obra na ordem em que aparecem na página informada.
- **FR-003**: A lista MUST omitir links que não são capítulos da obra, como navegação do site, comentários e outras obras.
- **FR-004**: Quando a página não apresentar uma sequência de capítulos, o sistema MUST mostrar uma mensagem explícita e uma lista vazia, e MUST NOT inventar capítulos a partir do restante da página.
- **FR-005**: Endereço vazio, malformado ou inacessível MUST produzir um erro claro e MUST NOT criar uma obra com capítulos inventados.
- **FR-006**: Informar de novo o endereço de uma obra já aberta MUST reabrir essa obra e MUST NOT criar uma segunda cópia.
- **FR-007**: Abrir um capítulo MUST mostrar a leitura em português.
- **FR-008**: A leitura de um capítulo em outra língua MUST ser prosa de novel, privilegiando voz, diálogo e contexto. Tradução ao pé da letra MUST NOT ser o texto entregue.
- **FR-009**: Cada entidade recorrente de uma obra MUST usar uma única forma em português em todos os capítulos dessa obra.
- **FR-010**: A forma original de uma entidade MAY aparecer só na primeira ocorrência na obra e MUST NOT reaparecer depois.
- **FR-011**: As instruções de tradução literária MUST ter versão. Uma versão nova MUST fazer a próxima abertura de um capítulo já guardado seguir essa versão.
- **FR-012**: Um capítulo sem corpo legível, ou cuja leitura não pôde ser preparada, MUST mostrar uma mensagem clara e MUST NOT apresentar um texto incompleto como capítulo pronto. Uma leitura já pronta desse capítulo MUST continuar disponível.
- **FR-013**: Um capítulo que já está em português MUST ser lido na prosa da página, sem reescrita.
- **FR-014**: No capítulo aberto, o leitor MUST poder ir ao capítulo anterior, ao próximo e de volta à lista da obra, cada um por uma ação própria, sem informar outro endereço.
- **FR-015**: No primeiro capítulo, a ida ao anterior MUST NOT existir como destino. No último, a ida ao próximo MUST NOT existir como destino. A volta à lista MUST permanecer nos dois casos.
- **FR-016**: A leitura MUST ser utilizável em tela estreita de telefone e em tela de desktop, com o texto do capítulo como elemento dominante e sem rolagem horizontal do texto.
- **FR-017**: O leitor MUST poder escolher leitura noturna ou tema claro. A escolha MUST permanecer neste leitor entre visitas e MUST NOT deslocar o ponto da leitura ao ser trocada.
- **FR-018**: A posição de leitura de cada obra MUST guardar o capítulo e o parágrafo em que o leitor parou, e MUST ser restaurada quando o leitor volta a essa obra.
- **FR-019**: Reabrir um capítulo cuja origem e cuja versão das instruções literárias não mudaram MUST mostrar o mesmo texto em português da leitura anterior.
- **FR-020**: Se o texto de origem de um capítulo mudou, a próxima abertura MUST refletir a origem nova.
- **FR-021**: O sistema MUST buscar apenas a página informada pelo leitor e as páginas dos capítulos descobertos nela. MUST NOT percorrer o restante do site nem reunir um catálogo que o leitor não pediu.
- **FR-022**: Obras, leituras e posições deste leitor MUST permanecer disponíveis para ele entre visitas e MUST NOT ser oferecidas como biblioteca pública para outras pessoas.
- **FR-023**: A prateleira MUST mostrar as obras já abertas, cada uma com a própria posição de leitura.

### Key Entities *(include if feature involves data)*

- **Obra**: Uma novel aberta a partir de um endereço. Reúne a lista ordenada de capítulos, o glossário e a posição de leitura. O mesmo endereço corresponde a uma única obra na prateleira.
- **Capítulo**: Uma parte da obra, com título, ordem na lista e página de origem. Pode estar sem texto legível.
- **Leitura**: O texto em português de um capítulo, associado à versão das instruções literárias e ao texto de origem usados para produzi-la.
- **Glossário da obra**: O conjunto de entidades recorrentes e a forma em português estável de cada uma. Vale para todos os capítulos da obra.
- **Instruções de tradução literária**: O critério versionado que define como a prosa em português deve soar. Trocar a versão pede nova leitura dos capítulos já guardados.
- **Posição de leitura**: O capítulo e o parágrafo em que o leitor parou naquela obra.
- **Preferência de tema**: Leitura noturna ou tema claro, única para este leitor.
- **Prateleira**: O conjunto das obras que este leitor já abriu, com a posição de cada uma.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Numa página que responde e que lista capítulos, o leitor vê a lista ordenada em até 30 segundos depois de informar o endereço. Numa página sem sequência de capítulos, vê a mensagem explícita e zero capítulos inventados no mesmo prazo.
- **SC-002**: Em cada obra aceita na avaliação, 100% dos capítulos listados estão na ordem da página de origem, e 0 links de navegação do site, comentários ou outras obras entram na lista.
- **SC-003**: A partir de um capítulo do meio, o leitor chega ao anterior, ao próximo e à lista, cada um com uma única ação, sem informar outro endereço.
- **SC-004**: Numa amostra de 3 capítulos da mesma obra, cada personagem ou lugar recorrente aparece numa única forma em português. A forma original, se mostrada, aparece no máximo na primeira ocorrência da obra.
- **SC-005**: Num capítulo em outra língua aceito na avaliação, a leitura em português segue como prosa contínua de novel. Uma amostra que apenas copie a ordem das palavras da origem não passa.
- **SC-006**: Reabrir um capítulo sem mudança da origem e sem mudança da versão das instruções reproduz o mesmo texto em português, sem uma segunda redação.
- **SC-007**: Depois de sair no meio de um capítulo, o leitor, ao voltar, encontra o mesmo capítulo e o mesmo parágrafo.
- **SC-008**: Depois de escolher leitura noturna, uma visita posterior ainda abre nesse tema. O mesmo vale para o tema claro. Trocar o tema não devolve a leitura ao início do capítulo.
- **SC-009**: Em largura de telefone e em largura de desktop, o texto do capítulo cabe sem rolagem horizontal, e anterior, próximo e lista permanecem alcançáveis.
- **SC-010**: Um leitor que começa com um endereço chega ao capítulo seguinte da mesma obra sem colar outro endereço. Esse caminho está disponível em 100% das obras com pelo menos dois capítulos.
- **SC-011**: Um endereço inacessível ou uma página sem capítulos deixa uma mensagem clara e adiciona 0 capítulos inventados à prateleira.

## Assumptions

- Há um único leitor neste app. Conta, login, pagamento e uso por várias pessoas ficam fora desta feature.
- O idioma de leitura é português. O idioma da página é o da própria página, não um valor fixo escolhido antes.
- O endereço informado é uma página que contém a sequência de capítulos da obra, ou uma página de capítulo que também aponta para outros capítulos da mesma obra. O sistema não percorre o site além dessa página e dos capítulos encontrados nela.
- O que entra na lista é a sequência de capítulos da obra presente nessa página. Links de moldura do site não entram. Se essa sequência não existir, o resultado é a falha explícita, não uma lista de todos os links.
- O glossário é mantido com a obra. Esta feature não inclui uma tela para o leitor editar nomes à mão.
- As instruções de tradução literária são um critério versionado do produto. Esta feature não inclui uma tela para o leitor reescrever esse critério.
- A leitura mostra o português do capítulo. O texto integral da origem, lado a lado, fica fora desta feature. A forma original de um nome só pode aparecer na primeira ocorrência.
- A posição restaurada é o parágrafo, não um pixel da tela.
- Uma obra já escrita em português não passa por uma segunda redação.
- A prateleira, as leituras e as posições valem para este leitor e não são publicadas para outras pessoas.
- Preferências de fonte além do tema claro e da leitura noturna, marcadores manuais e anotações ficam fora desta feature.
