# Quickstart: Títulos traduzidos e resiliência do modelo

Validação desta feature sobre o app já rodando (ver também [../001-portuguese-novel-reader/quickstart.md](../001-portuguese-novel-reader/quickstart.md)).

## Pré-requisitos

- Backend e frontend como no README (`uv run uvicorn`, `npm run dev`).
- `.env` com `LLM_*` para checagem manual de títulos e prompt v2; a suíte automatizada **não** precisa de chaves.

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
| LLM adapter | 429 depois 200 → sucesso com >1 request; 500×3 → `LlmError`; 400 → 1 request só. |
| Capítulos API | `GenerationFailed` → 502 + log com causa (`caplog`); mensagem amigável no body. |
| Títulos | Fake LLM preenche `title_pt`; falha do fake deixa null e a obra/lista ainda 200. |
| Prompt | `LITERARY` = `literary_pt_v2`; cache com v1 não regenera sem mudança de fonte; leitura nova grava `literary_pt_v2`. |
| OpenAPI | Rotas/schemas alinhados ao contrato canônico atualizado ([contracts/openapi-delta.md](contracts/openapi-delta.md)). |
| Frontend | Capítulos mostra nome da obra e `title_pt ?? title`; Reader usa o mesmo display. |

## Checagem manual (opcional, com chaves)

1. Abrir uma obra japonesa/coreana conhecida (ex. Kakuyomu) em **Capítulos**.
2. Ver o **nome da obra em português** na listagem e capítulos com títulos traduzidos (ou origem se o modelo falhar).
3. Abrir um capítulo novo (sem cache): prosa literária; na 1ª ocorrência de um nome do glossário, forma PT + original entre parênteses; nas seguintes, só PT.
4. Reabrir o mesmo capítulo: cache (`served_from_cache`), sem nova chamada.
5. (Diagnóstico) Forçar falha do provedor e confirmar nos logs do backend a causa; a tela só mostra a mensagem amigável ou o aviso de leitura anterior.

## Critério de pronto desta fase de plano

Artefatos `plan.md`, `research.md`, `data-model.md`, `contracts/*`, `quickstart.md` presentes. Implementação e `tasks.md` ficam para `/speckit-tasks` e `/speckit-implement`.
