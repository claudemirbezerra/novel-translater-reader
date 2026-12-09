# Feature Specification: Ordenação de capítulos e reprocessamento de tradução

**Feature Branch**: `005-chapter-sort-reprocess`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "Tem alguns pontos que quero melhorar nesse projeto: quero uma possibilidade de mudar a ordenação que a lista de capítulos vem, os últimos ficarem sempre no final complica pra eu ler o mais atual; vários capítulos ficaram com texto não traduzido, ainda mantendo o japonês, quero entender o por quê e uma forma de melhorarmos isso; esses capítulos que ficaram sem traduzir tudo, agora estão salvos e não consigo pedir para regerar a tradução, quero um botão para reprocessar o capítulo, pra esses casos de erro; mantenha o código limpo nessas correções, sem adicionar complexidade desnecessária; faça em uma nova branch e gere um PR no fim."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reprocessar tradução de um capítulo (Priority: P1)

O leitor abre um capítulo cuja tradução já está guardada, mas o texto em português está incompleto ou misturado com a língua de origem (por exemplo trechos ainda em japonês). Na tela de leitura, ele aciona uma ação clara de reprocessar. O sistema gera de novo a tradução desse capítulo e, se a nova geração for aceita, substitui a leitura guardada pela nova. Se a nova geração falhar, a leitura anterior permanece disponível e o leitor é informado de forma clara.

**Why this priority**: Sem reprocessar, capítulos ruins ficam permanentes e o leitor não consegue corrigir o caso mais doloroso já ocorrido. Esta história sozinha desbloqueia a recuperação.

**Independent Test**: Abrir um capítulo com leitura guardada (mesmo incompleta), acionar reprocessar, e verificar que uma nova tradução é pedida e, em sucesso, passa a ser a leitura mostrada. Não exige mudar a ordenação da lista.

**Acceptance Scenarios**:

1. **Given** um capítulo com leitura já guardada, **When** o leitor está na tela de leitura, **Then** existe uma ação visível e acionável para reprocessar a tradução daquele capítulo.
2. **Given** o leitor aciona reprocessar, **When** a nova geração é aceita, **Then** a tela mostra a nova tradução em português e essa passa a ser a leitura guardada para releituras seguintes.
3. **Given** o leitor aciona reprocessar, **When** a nova geração falha, **Then** a leitura anterior continua disponível, o leitor vê um aviso claro de falha, e o instalador registra a causa para diagnóstico.
4. **Given** um reprocessamento em andamento, **When** o leitor observa a tela, **Then** fica evidente que a regeneração está em curso (sem parecer que a leitura antiga foi apagada sem substituto).

---

### User Story 2 - Alternar a ordenação da lista de capítulos (Priority: P1)

Na listagem de capítulos de uma obra, o leitor escolhe se vê a ordem da fonte (como descoberta) ou a ordem invertida, para que os capítulos mais recentes fiquem no topo. A escolha permanece neste instalador. Abrir um capítulo a partir da lista, e a navegação para anterior/próximo dentro da leitura, respeitam a ordem que o leitor está usando naquele momento.

**Why this priority**: Chegar ao capítulo mais atual é o fluxo diário do leitor; a lista só com os últimos no fim atrasa a leitura. Independente do reprocessamento.

**Independent Test**: Abrir uma obra com vários capítulos, alternar entre ordem da fonte e ordem invertida, conferir que o primeiro e o último da lista trocam de posição, e que a preferência permanece ao reabrir a listagem. Não exige traduzir nem reprocessar capítulos.

**Acceptance Scenarios**:

1. **Given** a listagem de capítulos de uma obra, **When** o leitor ainda não escolheu outra ordem, **Then** a lista aparece na ordem em que os capítulos foram descobertos na fonte.
2. **Given** a listagem visível, **When** o leitor escolhe a ordem invertida, **Then** o capítulo que estava no fim da lista passa a aparecer no topo (e o que estava no início, no fim), sem perder capítulos nem inventar itens.
3. **Given** o leitor escolheu uma ordem, **When** ele fecha e reabre a listagem da mesma ou de outra obra neste instalador, **Then** a ordem escolhida continua a ser aplicada.
4. **Given** a lista em ordem invertida, **When** o leitor abre um capítulo e usa anterior/próximo, **Then** a navegação segue a mesma ordem invertida que a lista está usando (próximo = o seguinte nessa ordem).
5. **Given** a lista em ordem da fonte, **When** o leitor volta à ordem da fonte após ter invertido, **Then** a lista e a navegação anterior/próximo voltam ao comportamento alinhado à descoberta.

---

### User Story 3 - Detectar e reduzir traduções incompletas (Priority: P2)

Quando o modelo devolve um texto que ainda contém trechos substanciais na língua de origem (em vez de português fluente), o sistema não trata isso como tradução bem-sucedida pronta para guardar como leitura definitiva. O leitor consegue perceber o problema (mensagem ou estado claro) e tem caminho para tentar de novo via reprocessamento. Em gerações novas, o sistema tenta novamente de forma limitada antes de desistir, e registra a causa quando a tradução for rejeitada por incompleta.

**Why this priority**: Ataca a causa dos capítulos “salvos com japonês”; depende da existência do reprocessamento (P1) para recuperação, mas melhora o fluxo de geração em si.

**Independent Test**: Fornecer uma resposta de modelo com trechos claros na língua de origem misturados ao português e verificar que essa resposta não é aceita como leitura definitiva bem-sucedida; após esgotar tentativas, o leitor vê falha clara (ou mantém leitura anterior, se existir) e a causa fica registrada. Não exige mudar a ordenação da lista.

**Acceptance Scenarios**:

1. **Given** o modelo devolve uma tradução com trechos substanciais ainda na língua de origem, **When** o sistema avalia o resultado, **Then** essa resposta não é guardada como leitura definitiva bem-sucedida.
2. **Given** uma geração rejeitada por tradução incompleta e ainda há tentativas restantes, **When** o fluxo de preparação do capítulo continua, **Then** o sistema tenta gerar de novo antes de desistir.
3. **Given** todas as tentativas esgotadas sem tradução aceitável e não há leitura anterior, **When** o leitor tenta abrir o capítulo, **Then** recebe uma falha clara (sem detalhes internos na tela) e o instalador registra que a causa foi tradução incompleta / rejeitada.
4. **Given** existe leitura anterior e a nova geração é rejeitada por incompleta, **When** o fluxo termina, **Then** a leitura anterior permanece e o leitor é avisado de que a nova geração falhou.
5. **Given** uma tradução completa em português aceitável, **When** o sistema a avalia, **Then** ela é aceita e guardada normalmente (sem falso positivo por nomes próprios, termos do glossário ou formas originais entre parênteses na primeira ocorrência).

---

### Edge Cases

- Obra com um único capítulo: alternar ordenação não quebra a lista; o único item permanece abrível.
- Preferência de ordem invertida com obra cuja fonte já lista do mais recente ao mais antigo: inverter ainda inverte a ordem descoberta (o leitor controla a visão, não a fonte).
- Reprocessar enquanto outra geração do mesmo capítulo já está em andamento: não dispara gerações concorrentes confusas; a ação fica indisponível ou reutiliza o pedido em curso até concluir.
- Reprocessar com modelo indisponível: leitura anterior preservada; aviso claro de falha.
- Texto de origem que legitima caracteres da língua de origem (nome próprio, citação breve já prevista pelo glossário/primeira ocorrência): não deve ser rejeitado só por isso.
- Capítulo muito curto ou quase vazio na fonte: regras de “incompleto” não inventam falha quando a fonte também é curta.
- Leitor reprocessa um capítulo já bom: permitido; em sucesso a nova versão substitui a anterior.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A tela de leitura de um capítulo MUST oferecer uma ação explícita para o leitor solicitar o reprocessamento da tradução daquele capítulo.
- **FR-002**: Ao reprocessar, o sistema MUST gerar uma nova tradução mesmo quando já existe leitura guardada cuja fonte e versão de prompt não mudaram (exceção explícita ao reuso automático de cache, iniciada só pelo leitor).
- **FR-003**: Se o reprocessamento for aceito, a nova tradução MUST substituir a leitura guardada daquele capítulo para releituras futuras.
- **FR-004**: Se o reprocessamento falhar, o sistema MUST preservar a leitura anterior (quando existir) e MUST informar o leitor de forma clara, sem expor detalhes internos na tela.
- **FR-005**: A listagem de capítulos MUST permitir ao leitor alternar entre a ordem da fonte (descoberta) e a ordem invertida.
- **FR-006**: A ordem padrão MUST ser a ordem em que os capítulos aparecem na fonte.
- **FR-007**: A preferência de ordenação MUST persistir neste instalador e aplicar-se às listagens de obras neste instalador.
- **FR-008**: A navegação anterior/próximo na leitura MUST seguir a mesma ordenação ativa na listagem.
- **FR-009**: Alternar a ordenação MUST NOT alterar a descoberta dos capítulos na fonte, MUST NOT inventar capítulos e MUST NOT remover itens da lista.
- **FR-010**: O sistema MUST avaliar se uma tradução candidata ainda contém trechos substanciais na língua de origem e MUST rejeitar como leitura definitiva bem-sucedida as respostas incompletas.
- **FR-011**: Diante de tradução rejeitada por incompleta, o sistema MUST tentar novamente de forma limitada antes de desistir, e MUST registrar a causa no instalador para diagnóstico.
- **FR-012**: Critérios de rejeição MUST NOT tratar como falha a presença legítima de formas originais previstas pelo produto (glossário / primeira ocorrência) nem nomes próprios aceitos.
- **FR-013**: As melhorias desta feature MUST permanecer simples: sem novos serviços, filas, contas de usuário ou fluxos paralelos além do necessário para ordenação, validação de completude e reprocessamento explícito.

### Key Entities

- **Preferência de ordenação de capítulos**: escolha do leitor entre ordem da fonte e ordem invertida; persistida no instalador.
- **Leitura de capítulo**: texto traduzido guardado para um capítulo; pode ser substituída por reprocessamento bem-sucedido.
- **Tradução incompleta**: resultado de geração rejeitado porque ainda contém trechos substanciais na língua de origem; não se torna leitura definitiva bem-sucedida.
- **Pedido de reprocessamento**: ação explícita do leitor que força nova geração apesar do cache de leitura existente.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em uma obra com 20+ capítulos, o leitor consegue colocar o capítulo mais recente no topo da lista em no máximo 2 ações a partir da listagem.
- **SC-002**: Em 100% dos capítulos com leitura incompleta já guardada usados nos testes de aceite, o leitor consegue iniciar reprocessamento a partir da tela de leitura sem colar o URL de novo.
- **SC-003**: Em pelo menos 90% dos casos de teste em que a resposta do modelo contém blocos claros ainda na língua de origem, essa resposta é rejeitada e não fica como leitura definitiva bem-sucedida.
- **SC-004**: Quando o reprocessamento falha, 100% dos casos de teste com leitura anterior preservam o texto anterior e mostram aviso compreensível ao leitor.
- **SC-005**: Após escolher a ordem invertida, reabrir a listagem no mesmo instalador aplica a mesma ordem sem o leitor precisar escolher de novo.
- **SC-006**: Um avaliador não técnico consegue explicar, após usar o fluxo, que capítulos “com japonês no meio” podem ser regenerados e que a lista pode mostrar os mais novos primeiro.

## Assumptions

- O público é o mesmo leitor local do instalador (um utilizador, sem contas).
- “Mais atual” significa o extremo oposto da ordem de descoberta da fonte (ordem invertida); não exige data de publicação parseada da página.
- A preferência de ordenação é global neste instalador (não por obra), por simplicidade.
- Reprocessar está disponível para qualquer capítulo com leitura aberta, não só os detectados como incompletos — o caso de erro é o motivo principal, mas a ação é geral e explícita.
- “Trechos substanciais na língua de origem” cobre blocos de prosa não traduzidos; não cobre cada caractere isolado nem a forma original entre parênteses na primeira ocorrência.
- Diagnóstico do “por quê” para o leitor se traduz em: (1) não aceitar mais traduções incompletas como sucesso silencioso, (2) registrar a causa no instalador, (3) oferecer reprocessamento — sem painel técnico na UI.
- Constitucionais: descoberta continua na ordem da fonte; o cache de releitura permanece o padrão, exceto quando o leitor pede reprocessar.
- Branch `005-chapter-sort-reprocess` e abertura de PR ao concluir a implementação fazem parte do fluxo de entrega desta feature (fora do aceite funcional da UI).
)
