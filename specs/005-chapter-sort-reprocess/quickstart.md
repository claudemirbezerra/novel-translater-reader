# Quickstart: Ordenação de capítulos e reprocessamento de tradução

Validação desta feature sobre o app já rodando (ver também [../001-portuguese-novel-reader/quickstart.md](../001-portuguese-novel-reader/quickstart.md)).

## Pré-requisitos

- Backend e frontend como no README (`uv run uvicorn`, `npm run dev`).
- `.env` com `LLM_*` só para checagem manual de reprocessar; a suíte automatizada **não** precisa de chaves.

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
| Preferências | `GET`/`PUT` devolvem `chapter_sort`; default `source`; valor inválido rejeitado; tema continua a funcionar. |
| Ordenação UI | Lista e anterior/próximo invertem juntos; preferência sobrevive a reload. |
| Refresh | `GET` sem `refresh` ainda usa cache; com `refresh=true` chama o modelo mesmo com cache válido; sucesso substitui reading; falha preserva anterior + `warning` ou 502. |
| Validação | Fixture com prosa CJK residual → `ValidationError`; fixture com PT + original entre parênteses → aceita; retries existentes ainda disparam. |
| OpenAPI | Canônico alinhado a [contracts/openapi-delta.md](contracts/openapi-delta.md). |
| Frontend | Botão reprocessar na leitura; controle de ordem na listagem. |

## Checagem manual (opcional, com chaves)

1. Abrir uma obra com muitos capítulos em **Capítulos**.
2. Alternar para “mais recentes primeiro”: o último da fonte sobe ao topo; reabrir a página mantém a escolha.
3. Abrir um capítulo do meio; **Próximo** / **Anterior** seguem a ordem invertida.
4. Abrir um capítulo já traduzido; acionar **Reprocessar**; ver estado de regeneração; ao terminar, texto atualizado (ou aviso se falhar, com texto antigo preservado).
5. (Diagnóstico) Se uma geração incompleta for simulada/forçada, confirmar nos logs do backend a rejeição; a UI não mostra stack/detalhe interno.

## Critério de pronto desta fase de plano

Artefatos `plan.md`, `research.md`, `data-model.md`, `contracts/*`, `quickstart.md` presentes. Implementação e `tasks.md` ficam para `/speckit-tasks` e `/speckit-implement`. Entrega com PR na branch `005-chapter-sort-reprocess` ao concluir a implementação.
