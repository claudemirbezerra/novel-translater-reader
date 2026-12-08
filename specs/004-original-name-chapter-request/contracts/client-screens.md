# Telas do cliente — delta desta feature

Complementa [../../001-portuguese-novel-reader/contracts/client-screens.md](../../001-portuguese-novel-reader/contracts/client-screens.md). O navegador só fala com a API.

## Descobrir novel

- Some o seletor japonês/coreano.
- Um campo de título. Digitar ou apagar uma letra não chama a API. Enviar o formulário chama `POST /api/discoveries` uma vez.
- Enquanto a resposta não chega, o controle mostra espera (`aria-busy`) e uma lista vazia não significa “nada encontrado”.
- `empty_title`: aviso para digitar um título. Sem botão de sites.
- `no_published_title`: aviso de que não há nome original publicado. Sem nome inventado e sem botão.
- `search_error` com zero candidatas: o alerta é essa mensagem, no lugar do texto de novel não reconhecida.
- `single`: mostrar `original_title` e o botão **Procurar sites com novel**. Não renderizar sites nesse momento.
- `ambiguous`: listar os nomes. Escolher chama `POST /selection` e não mostra sites. O botão **Procurar sites com novel** só fica ativo com uma candidata selecionada.
- O botão chama `POST /sites`. Cada item mostra o título do resultado e o endereço, em lista ordenada. `search_error` nessa etapa deixa o nome no lugar e alerta a falha.
- Clicar um site (http/https) pede ao shell para ir a Capítulos e abrir esse endereço com `POST /api/works`. Não abre aba externa.
- Mudar o título e enviar de novo zera nome e sites da tela antes da resposta nova.

## Capítulos

- Abrir pelo formulário de endereço continua válido.
- Obra vinda de um site da descoberta usa o mesmo estado de obra aberta.
- Se `chapters_incomplete` é `true`, um texto visível diz que a lista pode estar incompleta. Os itens mostrados são só os capítulos devolvidos.
- Há um campo “capítulo” com a obra aberta e também depois de `no_chapters` para o endereço que o leitor acabou de informar. Vazio não chama a API; a lista permanece.
- Com obra aberta, o pedido manda `work_id`. Depois de `no_chapters`, manda `source_url`. Um match vira um botão para abrir; vários viram uma escolha; zero mostra `message`. Se o pedido por `source_url` devolver `work`, a prateleira passa a ter essa obra. Sem match, a prateleira não ganha linha.
- Abrir um capítulo da lista ou do pedido usa a leitura já existente (anterior, próximo, volta à lista).

## Leitor

Sem mudança de layout, tema ou posição.
