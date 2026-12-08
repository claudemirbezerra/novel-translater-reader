# Quickstart: Nome original, sites e pedido de capítulo

Validação depois da implementação. O app sobe como no [README](../../../README.md). Contratos: [contracts/openapi-delta.md](contracts/openapi-delta.md). Modelo: [data-model.md](data-model.md).

## Pré-requisitos

- Backend e frontend do README.
- A suíte padrão não precisa de `SEARCH_API_KEY` nem de `LLM_*`. A checagem manual da descoberta precisa da chave de busca já usada pelo adaptador Serper.

## Suíte padrão (obrigatória)

```powershell
cd backend
uv run pytest

cd ../frontend
npm test
npm run lint
```

Esperado após a implementação:

| Área | O que conferir |
|------|----------------|
| Nome original | HTML/JSON de busca fixo com `鉄槌のロージャ ～フラレた後のファンタジー～` devolve esse nome para a consulta `Rodya the hammer original name`. A consulta gravada é essa frase. `sites` fica vazio. Título echo ou tradução das palavras digitadas não vira candidata. |
| Botão de sites | `POST /sites` é que chama a busca `{nome} novel`. Sem esse POST, o dublê de busca recebeu uma chamada só. Dois endereços iguais nos 10 primeiros contam uma vez. Falha do dublê devolve `search_error` e mantém a candidata. |
| Seleção | `ambiguous` + `POST /selection` não chama a busca de sites. `POST /sites` sem seleção responde `409`. |
| Capítulos embutidos | Fixture no formato da página real: 7 âncoras `第1話`–`第7話` e episódios JSON com ids posteriores, inclusive `第8話`. A lista traz os posteriores na ordem de `publishedAt`, sem URL fora do documento. `publicEpisodeCount` maior que a lista liga `chapters_incomplete`. Sem total declarado, o flag fica falso. |
| Pedido | `12` acha `第12話` se esse registro está na página. `999` devolve `matches` vazio e mensagem, com zero capítulos novos. `query` em branco é `400` e não relê a página. `source_url` de uma página sem capítulos não grava obra quando o pedido também não acha. |
| Reabrir | O mesmo `source_url` mantém uma obra. Capítulos novos entram; os antigos não são apagados. |
| Leitura | `GET` do capítulo achado segue o contrato atual (cache, anterior/próximo). Nenhum teste novo chama modelo ao vivo. |
| Cliente | Descobrir não oferece idioma. Digitar não dispara `POST`. O botão diz **Procurar sites com novel**. Clique de site chama a abertura da obra na vista Capítulos. Lista incompleta mostra o aviso e o campo. |

## Checagem manual (opcional, com chave de busca)

1. Em Descobrir novel, enviar `Rodya the hammer`. O nome mostrado é `鉄槌のロージャ ～フラレた後のファンタジー～`. Ainda não há sites.
2. Clicar **Procurar sites com novel**. Até 10 resultados, título e endereço em cada um.
3. Abrir `https://kakuyomu.jp/works/1177354054885391346` por um desses resultados. A lista inclui capítulos além dos 7 primeiros (há `第8話`).
4. No campo de capítulo, pedir `12` e abrir o capítulo oferecido. A leitura em português abre como nas obras já existentes.
5. Pedir um número que a página não tem. A mensagem diz que não está nesta página e a lista não ganha capítulo novo.

## Critério de pronto desta fase de plano

`plan.md`, `research.md`, `data-model.md`, `contracts/*` e `quickstart.md` presentes. `tasks.md` fica para `/speckit-tasks`.
