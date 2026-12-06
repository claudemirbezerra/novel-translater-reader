# Data model: Leitor de novels em português

Persistência: um arquivo SQLite neste instalador. Sem conta de usuário. A descoberta não cria obra.

## ReaderPreference

Uma linha só.

| Campo | Regra |
|-------|--------|
| theme | `light` ou `night`. Padrão `light`. |

## Work

Uma novel aberta a partir de um endereço. O mesmo `source_url` é uma única obra.

| Campo | Regra |
|-------|--------|
| id | Identificador estável. |
| source_url | URL absoluto já validado. Único. |
| created_at | Momento da primeira abertura. |

Não existe obra para URL inválido, página inacessível ou página sem capítulos.

## Chapter

Parte da obra, na ordem da página de origem.

| Campo | Regra |
|-------|--------|
| id | Identificador estável. |
| work_id | Obra dona. |
| source_url | Página daquele capítulo. |
| title | Texto do link na página de origem. |
| order_index | Inteiro a partir de 0, na ordem em que o link apareceu. Único dentro da obra. |

O primeiro capítulo não tem anterior. O último não tem próximo. A lista existe nos dois.

## ChapterSource

Texto extraído da página do capítulo.

| Campo | Regra |
|-------|--------|
| chapter_id | Um por capítulo. |
| text | Texto principal, já sem moldura. Vazio não gera leitura. |
| content_hash | Hash do `text`. |
| is_portuguese | Verdadeiro quando a porta de idioma marca o texto como português. |
| fetched_at | Última busca bem-sucedida. |

## Reading

Texto em português mostrado ao leitor.

| Campo | Regra |
|-------|--------|
| chapter_id | Uma leitura corrente por capítulo. |
| paragraphs | Lista ordenada. Separação por linha em branco; sem linha em branco, um parágrafo só. |
| prompt_version | Versão do prompt literário. Nula quando `is_portuguese` e o modelo não rodou. |
| source_hash | `content_hash` que produziu esta leitura. |
| created_at | Momento em que esta leitura passou a valer. |

Reabrir não chama o modelo quando `source_hash` e `prompt_version` continuam iguais. Fonte ou versão novas substituem a leitura na próxima abertura. Falha na geração não apaga a leitura anterior.

## GlossaryEntry

Nome estável dentro de uma obra. Sem tela de edição.

| Campo | Regra |
|-------|--------|
| work_id | Obra. |
| source_form | Forma na origem. |
| portuguese_form | Uma forma em português para essa entidade na obra. |
| original_shown | Verdadeiro depois que a forma original apareceu na primeira ocorrência. |

A mesma entidade não ganha uma segunda forma em português. A forma original não volta depois de `original_shown`.

## ReadingPosition

Uma por obra.

| Campo | Regra |
|-------|--------|
| work_id | Obra. |
| chapter_id | Capítulo aberto. |
| paragraph_index | Índice em `Reading.paragraphs`, limitado ao último parágrafo existente. |

Trocar o tema não altera esta linha.

## Discovery

Vale para a visita atual. Não aparece como histórico e não cria `Work`.

| Campo | Regra |
|-------|--------|
| id | Identificador da consulta. |
| typed_title | Título digitado, em inglês ou português. Vazio não cria candidatos nem busca. |
| target_language | `ja` ou `ko`. |
| outcome | `single`, `ambiguous`, `unrecognized`, `no_published_title` ou `empty_title`. |
| prompt_version | Versão do prompt de título. |

### DiscoveryCandidate

| Campo | Regra |
|-------|--------|
| id | Identificador da candidata. |
| discovery_id | Consulta. |
| original_title | Título publicado no `target_language`. Não é tradução das palavras digitadas. |

`single` tem uma candidata e pode buscar. `ambiguous` tem duas ou mais e não busca até uma ser escolhida. Os outros outcomes têm zero candidatas e não buscam.

### DiscoverySelection

| Campo | Regra |
|-------|--------|
| discovery_id | Uma escolha por consulta. |
| candidate_id | Candidata desta consulta. |
| searched_at | Momento em que a busca desta escolha terminou com o título confirmado nos resultados orgânicos. Nulo se a busca falhou, ainda não rodou, ou o título não foi confirmado. Só uma busca nula é refeita ao repetir a mesma escolha. |

### DiscoverySite

Até 10 linhas, só da candidata escolhida (ou da única, no caso `single`).

| Campo | Regra |
|-------|--------|
| discovery_id | Consulta. |
| rank | 1 a 10, na ordem orgânica recebida. |
| title | Título do resultado. |
| url | Endereço do site. Não é buscado. |
| snippet | Trecho curto, se o provedor enviar. |

Anúncio pago não vira linha. Menos de 10 resultados orgânicos não são completados. Falha da busca não apaga o título já devolvido e não cria sites.

## Transições

```text
URL válido + capítulos  -> Work + Chapters
URL inválido, inacessível ou sem capítulos -> nenhum Work

texto extraído vazio -> sem Reading nova; Reading antiga permanece
texto em português -> Reading sem modelo
texto em outra língua + cache válido -> Reading guardada
texto em outra língua + cache inválido -> nova Reading

título vazio -> empty_title, sem busca
uma novel -> single -> sites
várias novels -> ambiguous -> seleção -> sites
não reconhecida / sem título no idioma -> sem sites
```
