# Feature Specification: Títulos traduzidos e resiliência do modelo

**Feature Branch**: `003-translated-titles-and-resilience`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "Melhorias: nomes dos capítulos traduzidos na listagem e no título ao entrar no capítulo (tradução literal ok); nome da obra em português na tela de listagem; retry para 429 e 5xx no adaptador do modelo; registrar a causa quando a API devolve 502; nova versão do prompt que mostre o nome original só na primeira ocorrência. Nova branch a partir da main e PR no fim."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ver capítulos e obra em português na listagem (Priority: P1)

O leitor abre uma obra e, na tela de listagem de capítulos, identifica a obra pelo nome em português. Cada capítulo da lista aparece com o título traduzido para o português (tradução literal basta). Ao entrar no capítulo, o título mostrado no topo da leitura é o mesmo título traduzido da lista.

**Why this priority**: Sem o nome da obra e sem títulos legíveis, o leitor não reconhece o que está abrindo. Esta história, sozinha, resolve a identificação da obra e dos capítulos na navegação.

**Independent Test**: Abrir uma obra cujo título e cujos capítulos estão em outra língua. Conferir o nome da obra em português na listagem, os títulos traduzidos na lista e o mesmo título traduzido ao abrir um capítulo. Não exige ler o corpo traduzido nem o novo prompt literário.

**Acceptance Scenarios**:

1. **Given** uma obra aberta a partir de uma página com título identificável em outra língua, **When** o leitor vê a listagem de capítulos, **Then** o nome da obra em português aparece de forma visível nessa tela (além do endereço, se este continuar presente).
2. **Given** a listagem de capítulos de uma obra, **When** os títulos de origem não estão em português, **Then** cada item da lista mostra um título em português, e não só a forma original.
3. **Given** um capítulo cujo título já foi traduzido na lista, **When** o leitor o abre, **Then** o título no topo da leitura é o título traduzido, coerente com o da lista.
4. **Given** um título de capítulo ou da obra que já estava em português, **When** a listagem ou a leitura o mostra, **Then** a forma em português é mantida sem alteração desnecessária.
5. **Given** a tradução de um título ainda em andamento ou indisponível, **When** o leitor vê a lista, **Then** o título original permanece legível até a forma em português estar pronta; a lista não fica vazia nem inventa títulos.

---

### User Story 2 - Nome original só na primeira ocorrência (Priority: P1)

O leitor abre um capítulo traduzido com a nova versão do prompt literário. Na primeira vez em que um nome ou termo do glossário aparece na obra, a leitura mostra a forma em português seguida da forma original entre parênteses. Nas ocorrências seguintes, naquele capítulo e nos próximos da mesma obra, só a forma em português aparece.

**Why this priority**: Estabiliza a leitura e cumpre a regra de produto sobre a primeira ocorrência. Independente dos títulos da listagem e do retry do modelo.

**Independent Test**: Abrir um capítulo gerado com a nova versão do prompt, com pelo menos um nome no glossário ainda sem original mostrado. Conferir a forma original só na primeira ocorrência. Abrir outro capítulo da mesma obra e conferir que o original não reaparece.

**Acceptance Scenarios**:

1. **Given** uma entidade do glossário com original ainda não mostrado, **When** o capítulo é traduzido com a nova versão do prompt, **Then** a primeira ocorrência no texto em português traz a forma original entre parênteses logo após a forma em português.
2. **Given** essa mesma entidade já marcada como original mostrado, **When** o leitor continua no mesmo capítulo ou em outro da obra, **Then** só a forma em português aparece, sem repetir o original.
3. **Given** uma leitura já guardada com a versão anterior do prompt, **When** o leitor reabre o mesmo capítulo sem mudança na fonte, **Then** a leitura anterior continua a ser servida; a nova versão do prompt só entra em gerações novas (fonte ou prompt diferentes).

---

### User Story 3 - Retry e causa registrada nas falhas do modelo (Priority: P2)

Quando o provedor do modelo responde com limite de uso (429) ou erro temporário do servidor (5xx), o sistema tenta de novo de forma limitada antes de desistir. Se, mesmo assim, a leitura não puder ser preparada e o leitor receber falha ao abrir o capítulo (resposta 502), a causa técnica fica registrada nos logs do instalador para diagnóstico, sem expor detalhes internos na mensagem amigável da tela.

**Why this priority**: Reduz falhas passageiras e torna diagnosticável o 502 opaco de hoje. Não altera a listagem nem o texto literário em si.

**Independent Test**: Simular respostas 429 e 5xx do modelo e conferir novas tentativas até o limite. Simular falha definitiva que vira 502 para o leitor e conferir que a causa foi registrada nos logs, enquanto a mensagem na tela permanece clara e sem detalhes internos.

**Acceptance Scenarios**:

1. **Given** o modelo responde 429 ou 5xx numa tentativa, **When** ainda há tentativas restantes, **Then** o sistema tenta de novo antes de tratar a chamada como falha definitiva.
2. **Given** o modelo responde com sucesso numa das tentativas seguintes, **When** a leitura é preparada, **Then** o leitor recebe o capítulo normalmente, sem aviso de falha.
3. **Given** todas as tentativas esgotadas ou outra falha que impede a leitura, e não há leitura anterior, **When** o leitor recebe 502 ao abrir o capítulo, **Then** a tela mostra a mensagem amigável já conhecida e o instalador registra a causa (por exemplo o código ou o erro do provedor) nos logs.
4. **Given** existe leitura anterior do capítulo, **When** a nova geração falha mesmo após novas tentativas, **Then** o leitor continua a ver a leitura anterior com o aviso de que a nova geração falhou (comportamento já existente), e a causa da falha também fica registrada nos logs.

---

### Edge Cases

- Página da obra sem título identificável: a listagem ainda funciona; o nome em português pode ficar ausente ou usar um rótulo neutro derivado do endereço, sem inventar um título de novel.
- Tradução de títulos falha (modelo indisponível): a lista e a leitura mostram os títulos originais; a obra não some da prateleira.
- Capítulo sem título na fonte: o item permanece abrível; um rótulo neutro (por exemplo o número de ordem) pode aparecer até haver título.
- Provedor responde 4xx que não é 429 (por exemplo 401 ou 400): não há retry; a falha é imediata e registrada.
- Resposta 502/503/504 intercalada com sucesso: só a tentativa bem-sucedida conta; o leitor não vê as falhas intermediárias.
- Obra já aberta antes desta feature: ao reabrir a listagem, títulos e nome da obra passam a ser traduzidos na primeira oportunidade, sem exigir colar o endereço de novo.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A tela de listagem de capítulos de uma obra MUST exibir o nome da obra em português de forma visível para o leitor identificar o que está lendo.
- **FR-002**: O sistema MUST obter um nome de obra a partir da página de origem (título ou cabeçalho identificável) e MUST traduzir esse nome para português quando não estiver em português. A tradução do nome da obra MAY ser literal.
- **FR-003**: Cada capítulo na listagem MUST exibir um título em português. Quando o título de origem não está em português, o sistema MUST traduzi-lo (tradução literal é aceitável para títulos).
- **FR-004**: Ao abrir um capítulo, o título mostrado na leitura MUST ser o título em português correspondente ao da listagem.
- **FR-005**: Títulos já em português MUST ser reutilizados sem nova tradução desnecessária.
- **FR-006**: Títulos traduzidos da obra e dos capítulos MUST persistir neste instalador e ser reutilizados nas próximas aberturas da mesma obra, enquanto a fonte dos títulos não mudar.
- **FR-007**: Se a tradução de um título ainda não estiver disponível, o sistema MUST mostrar o título original (ou um rótulo neutro se não houver título) e MUST NOT bloquear a listagem nem a abertura do capítulo.
- **FR-008**: MUST existir uma nova versão do prompt literário de capítulo. Gerações novas MUST usar essa versão; leituras em cache com a versão anterior MUST permanecer válidas até a fonte ou a versão do prompt relevante mudar.
- **FR-009**: Com a nova versão do prompt, na primeira ocorrência de cada entidade do glossário na obra o texto em português MUST incluir a forma original entre parênteses logo após a forma em português; nas ocorrências seguintes MUST NOT repetir a forma original.
- **FR-010**: O estado “original já mostrado” do glossário MUST continuar a ser respeitado entre capítulos da mesma obra.
- **FR-011**: O sistema MUST repetir automaticamente chamadas ao modelo que falharem com 429 ou com erro 5xx, até um número limitado de tentativas, com espera entre tentativas.
- **FR-012**: Respostas de erro do modelo que não forem 429 nem 5xx MUST NOT ser retentadas.
- **FR-013**: Quando o leitor receber 502 porque a leitura não pôde ser preparada, o instalador MUST registrar nos logs a causa técnica da falha (origem/erro do provedor ou da validação), sem incluir essa causa na mensagem amigável da tela.
- **FR-014**: A mensagem amigável ao leitor em caso de falha de preparação do capítulo MUST permanecer clara e sem detalhes internos do provedor.
- **FR-015**: O comportamento desta feature MUST ser verificável sem modelo ao vivo: nome da obra e títulos traduzidos; regra da primeira ocorrência na nova versão do prompt; novas tentativas em 429 e 5xx; registro da causa quando a falha resulta em 502.

### Key Entities

- **Work**: ganha um nome em português (e, se útil, o nome original de origem) além do endereço da página; o nome em português é o que a listagem destaca.
- **Chapter**: mantém o título de origem e passa a ter um título em português exibido na lista e na leitura.
- **GlossaryEntry**: continua a guardar a forma original, a forma em português e se o original já foi mostrado; a nova versão do prompt depende desse estado.
- **Literary prompt (nova versão)**: artefato versionado que obriga a forma original só na primeira ocorrência de cada entidade do glossário.
- **Tentativa de chamada ao modelo**: tentativa individual junto ao provedor, com resultado (sucesso, 429, 5xx, outro erro) usada para decidir nova tentativa e para o registro de causa.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em 100% das obras com título identificável na página, um leitor de português identifica a obra na listagem sem depender só do endereço.
- **SC-002**: Em 100% dos capítulos com título de origem, a listagem e a tela de leitura mostram um título em português quando a tradução está disponível; quando não está, o título original permanece visível em menos de 1 segundo após a lista carregar.
- **SC-003**: Em amostragem de capítulos gerados com a nova versão do prompt, 100% das entidades do glossário com original ainda não mostrado exibem o original só na primeira ocorrência da obra, e 0% o repetem depois.
- **SC-004**: Diante de uma falha única 429 ou 5xx seguida de sucesso, o leitor recebe o capítulo sem mensagem de erro em pelo menos 95% desses casos simulados (dentro do limite de tentativas).
- **SC-005**: Em 100% das respostas 502 por falha de preparação sem leitura anterior, existe registro de causa nos logs do instalador, e a mensagem na tela permanece amigável (sem código bruto do provedor).
- **SC-006**: Um leitor consegue reconhecer obra e capítulo em português e abrir a leitura sem passos extras em relação ao fluxo atual (colar endereço → lista → capítulo).

## Assumptions

- A branch de trabalho é `003-translated-titles-and-resilience`, criada a partir de `main`, e o entregável desta especificação inclui um pull request dessa branch.
- O nome da obra em português vem do título ou cabeçalho identificável da página informada pelo leitor, traduzido literalmente quando necessário — não depende de o leitor ter passado por Descobrir novel.
- Tradução de títulos (obra e capítulos) é literal e pode usar o mesmo provedor de modelo já existente com um prompt curto versionado de títulos; não exige um serviço de tradução separado nesta versão. Se no futuro houver ferramenta dedicada de tradução, as telas não mudam.
- Títulos traduzidos são guardados por obra/capítulo neste instalador; mudança detectável do título de origem justifica nova tradução.
- Enquanto títulos são traduzidos, a listagem pode mostrar primeiro o original e depois atualizar para o português, sem bloquear a navegação.
- A nova versão do prompt literário substitui a anterior apenas para gerações novas; leituras já guardadas com a versão anterior continuam válidas.
- Novas tentativas ao modelo: poucas (na ordem de 2 a 3 no total) com espera crescente; valores exatos ficam no plano. 429 e 5xx entram; outros 4xx não.
- “Registrar a causa” significa registro nos logs do instalador, não um novo painel na interface.
- Escopo fora desta feature: mudar o fluxo de Descobrir novel; traduzir snippets de busca; multi-idioma de interface; republicar títulos numa biblioteca pública.
