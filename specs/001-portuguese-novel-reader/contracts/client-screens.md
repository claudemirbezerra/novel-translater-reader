# Telas do cliente

O menu tem dois destinos e aparece nas duas áreas. O cliente fala só com a API de [openapi.yaml](openapi.yaml). Não baixa HTML de terceiros e não chama o modelo.

## Descobrir novel

`POST /api/discoveries` com o título digitado e `ja` ou `ko`.

| `outcome` | O que a tela mostra |
|-----------|---------------------|
| `empty_title` | Aviso. Sem título inventado e sem sites. |
| `unrecognized` | Aviso de novel não reconhecida. Sem sites. |
| `no_published_title` | Aviso de que não há título publicado no idioma escolhido. Sem sites. |
| `single` | O título original e até 10 sites. Se `search_error` vier preenchido, o título continua e os sites mostram o erro. |
| `ambiguous` | Os títulos originais, sem sites. A escolha chama `POST /api/discoveries/{id}/selection`. |

`502` com `unreachable` (o modelo falhou) mostra a mensagem de erro, sem título e sem sites.

Um site é um link. Abrir o link não cria obra. O endereço entra em Capítulos.

## Capítulos

`GET /api/works` é a prateleira. `POST /api/works` informa o endereço.

`422` com `invalid_url` ou `no_chapters`, e `502` com `unreachable`, não acrescentam obra. `already_existed: true` reabre a obra existente.

A lista usa `chapters` na ordem de `order_index`. O capítulo aberto é `GET /api/works/{work_id}/chapters/{chapter_id}`. Anterior e próximo são o vizinho nessa ordem. No primeiro não há anterior. No último não há próximo. A lista volta para a obra.

`PUT /api/works/{work_id}/position` grava o parágrafo visível. Ao reabrir, a tela usa `position`.

`422` com `chapter_empty` é a mensagem de capítulo sem texto. `warning` na leitura mantém os parágrafos já guardados.

## Tema

`GET /api/preferences` na entrada. `PUT /api/preferences` ao trocar `light` e `night`. A troca não chama o endpoint de posição.

Telefone e desktop mostram o texto do capítulo sem rolagem horizontal. Anterior, próximo e lista permanecem alcançáveis. A medida da linha no desktop cabe em leitura longa.
