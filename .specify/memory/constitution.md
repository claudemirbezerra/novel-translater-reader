<!--
Sync Impact Report
- Version change: unratified template → 1.0.0
- Modified principles: none (initial ratification; template placeholders replaced)
- Added sections:
  - Core Principles I–VIII
  - Restrições de produto e stack
  - Fluxo de especificação em histórias
  - Governance
- Removed sections: none (placeholder headings replaced in place)
- Follow-up TODOs: none
-->

# Leitor de Novels Constitution

## Core Principles

### I. Tradução literária, não literal

O produto entrega a novel em português como prosa de ficção. A tradução MUST
privilegiar fluência narrativa, voz, diálogo e contexto da cena. Tradução ao
pé da letra é proibida como comportamento padrão.

O prompt de tradução é artefato de produto: MUST viver no repositório, ter
versão e ser o único texto enviado ao modelo para traduzir capítulo. Cada
obra MUST manter um glossário de nomes e termos recorrentes, e a mesma
entidade MUST usar uma única forma em português em todos os capítulos dessa
obra. A forma original MAY aparecer na primeira ocorrência.

Trocar de modelo MUST NOT exigir reescrever o prompt nem as histórias de
interface. O modelo fica atrás de uma porta de provedor.

### II. Do link à leitura contínua

A entrada do produto é um URL de página informado pelo leitor. O sistema MUST
descobrir nessa página os capítulos disponíveis e listá-los na ordem em que
aparecem na fonte. Abrir um capítulo MUST buscar o texto dessa página e
mostrar a tradução em português.

Dentro do capítulo, o leitor MUST poder ir ao capítulo anterior, ao próximo
e de volta à lista, sem depender de o navegador voltar a uma tela anterior.
A posição de leitura (obra, capítulo e ponto no texto) MUST persistir neste
instalador. Reler um capítulo cuja fonte e cuja versão de prompt não mudaram
MUST usar a tradução já guardada, sem nova chamada ao modelo.

Se a página não revelar uma lista de capítulos, o sistema MUST informar isso
com clareza. MUST NOT inventar capítulos a partir do HTML inteiro da página.

### III. Leitura calma e responsiva

A interface MUST funcionar em telefone e em desktop. O texto MUST ser o
elemento dominante: navegação, tema e ações ficam disponíveis sem competir
com a leitura. MUST existir tema de leitura noturna e tema claro, e a escolha
MUST persistir neste instalador.

Tipografia de leitura longa é obrigatória nos dois temas: medida de linha
confortável, entrelinha legível e contraste suficiente. A interface MUST NOT
acumular painéis, anúncios internos ou controles que não sirvam à leitura
do capítulo atual.

### IV. Página do leitor, sem espelho do site

O app MUST buscar somente o URL informado e os URLs de capítulo descobertos
a partir dessa página. MUST NOT varrer um site, seguir um catálogo inteiro
nem republicar o texto-fonte como biblioteca pública.

Texto-fonte e tradução existem para a releitura neste instalador. Pedidos
HTTP à fonte MUST ser espaçados e MUST identificar o app com um User-Agent
próprio. A extração de HTML acontece só no backend.

### V. Contrato de API antes do trabalho paralelo

Frontend e backend se encontram só por uma API HTTP descrita em OpenAPI.
Uma história que cruza os dois lados MUST nomear o contrato de que depende.
Um agente MUST poder implementar o seu lado contra esse contrato sem editar
arquivos de outra história.

O navegador MUST NOT extrair HTML de sites de terceiros. Descoberta de
capítulos, busca da página e chamada ao modelo são responsabilidade do backend.

### VI. Histórias independentes para vários agentes

Toda especificação de feature MUST ser quebrada em user stories. Cada story
MUST ter prioridade, cenário de aceite observável e uma definição de pronto
que um único agente consiga verificar sozinho.

As tarefas geradas MUST ficar agrupadas por story. Tarefa que não depende de
outra tarefa inacabada da mesma fase MUST ser marcada como paralela com o
marcador P do Spec Kit. Uma story MUST NOT depender de story inacabada, salvo
por contrato já aceito ou pela fase fundacional já concluída.

O agente que implementa uma story MUST NOT ampliar o escopo, MUST NOT alterar
princípios desta constitution e MUST NOT redesenhar o contrato para acomodar
a sua story.

### VII. Comportamento verificável sem modelo ao vivo

Descoberta e ordem dos capítulos, navegação anterior/próximo/lista, aplicação
do glossário, versão do prompt, cache de tradução, tema e posição de leitura
MUST ter teste automatizado antes de a story ser dada como pronta.

A suíte padrão MUST NOT chamar um modelo ao vivo. Testes do pipeline MUST
fixar a entrada do prompt, o uso do glossário e o tratamento de falha. Uma
checagem com provedor real MAY existir, e MUST ficar fora da suíte padrão.

### VIII. Simplicidade e segredos fora do repositório

A stack desta constitution é fechada. Fila, banco extra, autenticação de
usuários ou outro serviço só entram com emenda desta constitution ou com
exceção escrita no Complexity Tracking do plano.

Chaves de API e segredos de provedor MUST ficar em variáveis de ambiente.
MUST NOT ser commitados. Conta de usuário, pagamento e modo multiusuário estão
fora de escopo até emenda.

## Restrições de produto e stack

Backend: Python com FastAPI. Frontend: React com TypeScript, montado pelo Vite.
Persistência local: SQLite, no mesmo instalador, para obras, capítulos,
texto-fonte, tradução, glossário, posição de leitura e preferência de tema.

FastAPI e React permanecem separados de propósito. A descoberta de capítulos
e a tradução são trabalho longo e de borda no servidor. A tela de leitura é
um cliente. Esse corte deixa um agente no contrato HTTP, outro na extração e
outro na interface, sem um único app que precise ser editado por todos ao
mesmo tempo. Um framework fullstack único MUST NOT substituir esse corte sem
emenda.

Idioma de destino padrão: português. O idioma de origem é o da página, não um
valor fixo. O cliente fala com o backend neste instalador. CORS MUST permitir
apenas a origem do frontend de desenvolvimento e a origem de produção
configurada.

## Fluxo de especificação em histórias

A ordem do Spec Kit é obrigatória: constituição, especificação, plano, tarefas,
implementação. Cada feature tem uma spec. A spec não é um épico único: ela
lista stories que agentes diferentes podem pegar depois da fase fundacional.

A fase fundacional, compartilhada e concluída antes das stories de produto,
MUST entregar o esqueleto da API, o OpenAPI, a persistência SQLite, a porta
do provedor de modelo e o prompt versionado. Sem isso, stories de produto
não começam em paralelo.

A primeira spec do leitor MUST conter, no mínimo, estas stories, cada uma
aceitavel sozinha:

1. Informar um URL e ver a lista ordenada de capítulos, ou a falha explícita
   quando não houver lista.
2. Abrir um capítulo e ler a tradução literária em português, com glossário
   da obra aplicado.
3. No capítulo aberto, ir ao anterior, ao próximo e de volta à lista.
4. Ler em layout responsivo e calmo, com tema noturno persistido.
5. Reler sem nova chamada ao modelo e retomar a posição de leitura.

Story nova só entra na spec se o aceite dela puder ser demonstrado sem
terminar outra story de produto. Detalhe de implementação que não altere
estas regras fica na spec e no plano, não nesta constitution.

## Governance

Esta constitution prevalece sobre hábito local, template e conveniência de
implementação. Um plano MUST passar no Constitution Check ou registrar exceção
no Complexity Tracking antes da implementação.

Emenda: editar apenas `.specify/memory/constitution.md`, atualizar o Sync
Impact Report, a versão e a data. Versionamento:

- MAJOR: princípio removido ou redefinido de forma incompatível.
- MINOR: princípio ou seção nova, ou orientação ampliada de forma material.
- PATCH: esclarecimento, redação ou correção sem mudança de regra.

Ratificação e emenda exigem data ISO. Agente ou revisor MUST recusar trabalho
que junte stories, pule o contrato, traduza ao pé da letra como padrão, varra
site além dos capítulos da página informada, ou commite segredo.

**Version**: 1.0.0 | **Ratified**: 2026-12-05 | **Last Amended**: 2026-12-05
