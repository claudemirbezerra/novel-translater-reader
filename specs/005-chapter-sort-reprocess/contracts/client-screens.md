# Telas do cliente — delta desta feature

Complementa [../../001-portuguese-novel-reader/contracts/client-screens.md](../../001-portuguese-novel-reader/contracts/client-screens.md) e o delta de títulos em `003`. O cliente continua falando só com a API.

## Preferências

- No boot (junto do tema), `GET /api/preferences` carrega `chapter_sort`.
- Alterar a ordenação na listagem faz `PUT /api/preferences` com `{ theme, chapter_sort }` (mesmo padrão do tema: UI otimista + reverter se falhar).

## Capítulos (listagem)

- Controle simples para alternar entre ordem da fonte e ordem invertida (rótulos claros para o leitor, ex. “Mais antigos primeiro” / “Mais recentes primeiro”, ou equivalente curto).
- Lista exibida: `chapters` ordenados por `order_index` crescente; se `chapter_sort === 'reversed'`, inverter essa sequência.
- Não alterar `order_index` nem pedir sort ao backend.
- Demais regras de títulos (`title_pt ?? title`) inalteradas.

## Leitor

- **Reprocessar**: botão/ação visível na tela de leitura (fora do fluxo principal de leitura, mas alcançável sem scroll obscuro). Ao acionar:
  1. Indicar regeneração em curso **sem** apagar da tela a leitura atual.
  2. Chamar `GET .../chapters/{id}?refresh=true` (AbortController como no open normal).
  3. Sucesso → substituir parágrafos pelo novo resultado (`served_from_cache` falso).
  4. Falha com corpo ainda útil (`warning` / leitura anterior) → manter/atualizar conforme resposta e mostrar o aviso.
  5. Falha dura (ex. 502) → manter texto anterior na UI se ainda houver; mostrar mensagem amigável.
- Desabilitar novo clique de reprocessar enquanto o pedido estiver em voo (evita gerações concorrentes do mesmo capítulo).

## Navegação anterior / próximo

- `ChapterNav` (e qualquer cálculo de vizinhos) MUST usar a **mesma** ordem de exibição da listagem (`chapter_sort`), não só `order_index` crescente fixo.
- “Voltar à lista” inalterado.

## Erros

- Sem painel técnico de “por que ficou japonês”.
- Mensagens de falha de geração/reprocessamento permanecem amigáveis; detalhe só nos logs do backend.
