# Telas do cliente — delta desta feature

Complementa [../../001-portuguese-novel-reader/contracts/client-screens.md](../../001-portuguese-novel-reader/contracts/client-screens.md). O cliente continua falando só com a API; não traduz no navegador.

## Capítulos

### Prateleira e obra aberta

- Na área da obra atual (lista de capítulos), mostrar de forma destacada o **nome em português** da obra: `title_pt`, senão `source_title`, senão o `source_url` (como hoje).
- Na prateleira, MAY mostrar `title_pt`/`source_title` no botão no lugar ou acima do URL quando existir; o URL pode permanecer como texto secundário.

### Lista de capítulos

- Cada item usa `title_pt ?? title` como rótulo do botão.
- “Continuar leitura” usa o mesmo display do capítulo retomado.
- Se `title_pt` vier null, o título de origem aparece na hora; um novo `GET /api/works/{id}` MAY atualizar os rótulos se o backend preencher `title_pt` depois (opcional; não bloqueia a navegação).

## Leitor

- O `h2` / `aria-label` do capítulo usa o `title` devolvido por `GET .../chapters/{id}` (já coalescido no backend) ou, se a listagem passar o summary, o mesmo `title_pt ?? title` usado na lista — os dois MUST coincidir.
- Sem mudança em anterior/próximo/lista, tema ou posição.

## Erros

- `502` ao abrir capítulo: mesma mensagem amigável; nenhum detalhe de provedor na tela.
- Falha só da tradução de títulos: sem alerta bloqueante; origem permanece visível.
