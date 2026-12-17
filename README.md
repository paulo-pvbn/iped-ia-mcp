# iped-ia-mcp

Conversar com um caso do **IPED** usando uma IA que roda **no seu computador**. O programa liga o IPED a um chat
([Open WebUI](https://github.com/open-webui/open-webui)) e a um motor de IA local, o **[Strata](https://github.com/Niko1221/Strata)** (prioritário) ou o **Ollama**.
Por baixo há um servidor **MCP** (FastMCP) com **38 ferramentas** que consultam os dados indexados pelo IPED.

> **Quer só usar a IA?** Leia o **[Guia da IA para leigos](docs/GUIA-IA.md)**: escolher entre Strata e Ollama, modelo recomendado,
> quanta memória o computador precisa e ajustes de contexto.

> **Versão experimental.** O chat foi validado apenas com um modelo (Qwen4-35B-A3B no Strata) e um computador; as opções de indexação não foram testadas contra o IPED real, e a instalação automática do Ollama e os links de download não foram testados em um Windows real. Use com dados fictícios ou de treinamento até que seja validado para o seu caso.

> **O que é novo aqui.** O IPED já tem recursos próprios de IA, como transcrição de áudio e reconhecimento facial. Este projeto não leva IA ao IPED: ele permite **conversar com o caso já indexado**. O servidor MCP e as ferramentas sobre a Web API do IPED são de **Caio** ([`caiocfcs/iped-mcp`](https://github.com/caiocfcs/iped-mcp)); este repositório é um fork que acrescenta o chat, o motor de IA local e a segurança descritos abaixo.

Tudo roda localmente (`127.0.0.1`): casos, perguntas e respostas não saem do computador.

## Sumário

1. [Como funciona](#como-funciona)
2. [O IPED e seus recursos](#o-iped-e-seus-recursos)
3. [Começando](#começando)
4. [Passo a passo com o Strata](#passo-a-passo-com-o-strata)
5. [Motor de IA: Strata e Ollama](#motor-de-ia-strata-e-ollama)
6. [Chat no Open WebUI](#chat-no-open-webui)
7. [Ferramentas do IPED (comandos)](#ferramentas-do-iped-comandos)
8. [A janela do programa](#a-janela-do-programa)
9. [Segurança e auditoria](#segurança-e-auditoria)
10. [Servidores IPED: multi-endpoint e launcher](#servidores-iped-multi-endpoint-e-launcher)
11. [Outros clientes MCP (opencode e Open WebUI manual)](#outros-clientes-mcp)
12. [Desenvolvimento](#desenvolvimento)
13. [Origem e histórico do fork](#origem-e-histórico-do-fork)
14. [Colabore: testadores e colaboradores](#colabore-testadores-colaboradores-e-quem-quer-melhorar-a-ferramenta)
15. [Licença](#licença)

## Como funciona

```
 IPED Web API  ──►  Servidor MCP  ──►  Guarda de contexto  ──►  Open WebUI (chat "Analista IPED")
 (só 127.0.0.1)     (ferramentas)      (127.0.0.1:11435)              │
                                                                       ▼
                                                        Strata (127.0.0.1:8080 ou :47831)
                                                        ou Ollama (127.0.0.1:11434)
```

- O **IPED** indexa o caso; sua **Web API** responde às buscas.
- O **servidor MCP** (`http://127.0.0.1:8000/mcp`) traduz as ferramentas (buscar, ler, WhatsApp, marcadores…) em chamadas à Web API. **Ele não chama nenhuma IA**: quem conversa com o modelo é o Open WebUI.
- A **guarda de contexto** fica entre o Open WebUI e o motor de IA e evita que a conversa estoure a janela do modelo.
- O **Open WebUI** é a tela de conversa. O programa o configura sozinho, com o modelo **Analista IPED** e as ferramentas já ligadas.

## O IPED e seus recursos

O **IPED** é o software livre (GPL-3.0) de processamento e análise de evidências digitais desenvolvido por peritos da Polícia Federal desde 2012. Este projeto **não substitui nem altera o IPED**: usa a Web API que ele já oferece para consultar o que ele indexou.

- **Código e downloads:** [github.com/sepinf-inc/IPED](https://github.com/sepinf-inc/IPED)
- **Manual e documentação:** [wiki do IPED](https://github.com/sepinf-inc/IPED/wiki), em especial o [Manual do Usuário](https://github.com/sepinf-inc/IPED/wiki/User-Manual) e a página da [Web API](https://github.com/sepinf-inc/IPED/wiki/Web-API)

O que o IPED já faz sozinho, e que aparece nas buscas e nos metadados que as ferramentas deste projeto leem (o que existe em cada caso depende das opções ligadas no processamento):

| Recurso do IPED | O que entrega ao caso |
|---|---|
| **Indexação e busca** (Lucene) | Busca por nome e conteúdo, com campos, faixas e curingas |
| **Categorias** | Árvore de categorias (documentos, imagens, áudios, conversas, e-mails…) para filtrar |
| **Marcadores** | Agrupar itens e acompanhar o que já foi analisado, também visíveis na interface do IPED |
| **Hashes** | md5, sha-1 e sha-256, para localizar arquivos idênticos |
| **Expressões regulares** | Extração de e-mails, URLs, IPs, telefones, carteiras de criptomoedas, entre outros (`Regex:*`) |
| **OCR** | Texto de imagens e PDFs digitalizados |
| **Transcrição de áudio** | Local ou por serviço de nuvem (Vosk, Whisper e outros); **vem desligada por padrão**; o texto fica em `audio:transcription` |
| **Reconhecimento facial e estimativa de idade** | Detecção de rostos no processamento; **desligados por padrão** |
| **Conversas** | WhatsApp, Telegram e relatórios UFED, com remetente, destinatário, data e mensagem |

Por isso, este projeto não apresenta "IA no IPED": a novidade é **conversar com o caso já indexado**, com a IA decidindo quais buscas fazer. Para ligar ou ajustar qualquer recurso acima, use o IPED (veja a wiki dele); o iped-ia-mcp só lê o resultado.

## Começando

1. Baixe o `iped-ia-mcp.exe` na aba **Releases** (Windows; não é assinado, confira o `.sha256`). O IPED (Java) e o Open WebUI não vão dentro dele.
2. Dê dois cliques. A janela pergunta a tarefa (indexar um caso, abrir um já indexado ou conversar com a IA) e mostra só as etapas necessárias. Cada pessoa informa as suas pastas; nada vem preenchido.
3. Na etapa de IA, deixe o **Motor de IA** em **Automático**: usa o Strata se estiver aberto com um modelo carregado, senão o Ollama. O Strata você instala (passo a passo no [guia](docs/GUIA-IA.md#instalar-o-strata-e-o-ollama-passo-a-passo)); o Ollama o programa **tenta** instalar sozinho, mas isso nem sempre funciona e pode exigir instalação manual (o guia explica).
4. Na etapa **Executar**, clique em **Chat com IA**. O programa sobe as Web APIs do IPED, o MCP, a guarda e o Open WebUI e abre o navegador.

```bash
iped-ia-mcp.exe                                   # abre a janela
iped-ia-mcp.exe --root "C:\IPED\iped-4.3.1" --cases-dir "D:\casos"   # modo console
iped-ia-mcp.exe --modo verificar                  # confere a cadeia de hash da auditoria
python scripts/entry.py --root "C:\IPED\iped-4.3.1" --sources multicases.json   # a partir do código
```

## Passo a passo com o Strata

O caminho que recomendamos, na ordem em que você vai usá-lo. Cada passo aponta para a explicação detalhada no [guia](docs/GUIA-IA.md).

**1. Instale o Strata** ([github.com/Niko1221/Strata](https://github.com/Niko1221/Strata)). É o motor de IA prioritário, para todos os tamanhos de placa. O programa não o instala; o [passo a passo está no guia](docs/GUIA-IA.md#instalar-o-strata-e-o-ollama-passo-a-passo). Se a sua placa não for aceita pelo Strata, use o Ollama (mesma seção do guia). O chat é o [Open WebUI](https://github.com/open-webui/open-webui), que o programa configura sozinho.

**2. Escolha e carregue o modelo.** Na tela **Modelos** do Strata, escolha o `Qwen4-35B-A3B`, versão **Compact**, contexto de **128K** (64K é o mínimo para investigar), e clique em **Carregar modelo**. A tela mostra quanta memória a versão pede, somando placa e RAM; compare com o quadro "Este computador". Campos explicados no [guia](docs/GUIA-IA.md#3-usando-o-strata).

![Tela Modelos do Strata: modelo Qwen4-35B-A3B, versão Compact, contexto 64K](docs/img/strata-modelos.png)

**3. Veja o que esperar da sua placa de vídeo (simulação, não medição).**

**O que esperar por tamanho de placa (simulação, não medição):**

| Placa | Strata (recomendado) | Ollama (alternativa, estimativa) |
|---|---|---|
| 4 GB | Modelos pequenos como `Inkling 2 Mini`; velocidade não medida | `qwen3:4b`: 15 a 30 tok/s, análise ≈ 2 a 5 min |
| 8 GB | `Qwen4-35B-A3B` (começa em 6 GB, somando placa + RAM); velocidade não medida | `qwen3:8b`: 25 a 45 tok/s, ≈ 1 a 2,5 min |
| 16 GB | O mesmo, mais rápido com mais memória; não medido | `qwen3:14b`: 20 a 40 tok/s, ≈ 1 a 2,5 min |
| 16 GB + 64 GB RAM | `Qwen4-35B-A3B` Compact, 64K a 128K: **≈ 24 tok/s (medido)** | (não aplicável) |

\* Análise típica: a IA lê cerca de 40 mil tokens e escreve cerca de 1.500. Os números do Ollama são **estimativas por faixa**; o único valor medido é o do Strata, numa máquina (16 GB de VRAM e 64 GB de RAM). Não medimos o Strata em 4 e 8 GB nem comparamos a velocidade dele com a do Ollama. Detalhes e explicação no [guia](docs/GUIA-IA.md#simulação-rápida-o-que-esperar-por-tamanho-de-placa).

**4. Abra o iped-ia-mcp e siga as etapas.** O programa acha o Strata sozinho. Na etapa **Executar** o chat sobe em cinco passos (IPED, MCP, Guarda, Open WebUI, Pronto). Telas da versão 1.4.3, com o Strata em uso:

![Etapa Executar: o chat sobe em cinco passos (IPED, MCP, Guarda, Open WebUI, Pronto)](docs/img/janela-executar.png)

*A pilha subindo: o log técnico mostra o servidor MCP e a guarda de contexto no ar.*

![Tela Pronto: o chat abriu no navegador e o log mostra o uso da janela de contexto](docs/img/janela-pronto.png)

*Pronto: o chat abriu no navegador. A guarda registra, a cada mensagem, quantos tokens cabem na janela do motor. A barra lateral mostra CPU, GPU e memória.*

**5. Converse com o caso** no Open WebUI, com o modelo **Analista IPED** já configurado: veja [Chat no Open WebUI](#chat-no-open-webui) e as [ferramentas do IPED](#ferramentas-do-iped-comandos).

**6. Se algo não sair como esperado**, consulte no guia: [Se o Strata estiver lento](docs/GUIA-IA.md#se-o-strata-estiver-lento) (fechar o Ollama, configuração do Windows e da placa, SSD), os [parâmetros do modelo](docs/GUIA-IA.md#7-parâmetros-do-modelo-temperatura-top-k-e-top-p), o [contexto](docs/GUIA-IA.md#6-contexto-quanto-configurar) [Se algo der errado](docs/GUIA-IA.md#8-se-algo-der-errado) e as [perguntas frequentes](docs/GUIA-IA.md#perguntas-frequentes) (IA em loop, pensando sem fim, resposta rasa, contexto estourado).

> **Fase de testes.** Cada placa de vídeo se comporta de um jeito: o tamanho do contexto, a versão do modelo e a eficiência da GPU mudam o resultado. Podem ser necessários testes e ajustes de parâmetros na sua placa. Ajude contando o que funcionou na seção [Colabore](#colabore-testadores-colaboradores-e-quem-quer-melhorar-a-ferramenta).

## Motor de IA: Strata e Ollama

Ao iniciar o chat, o programa procura o Strata em `http://127.0.0.1:8080` (terminal, `strata launch`) e `http://127.0.0.1:47831` (aplicativo de janela), listando `/v1/models` (3 s cada). O campo **Motor de IA** da etapa **IA** tem três opções:

| Opção | O que acontece |
|---|---|
| **Automático** (padrão) | Strata se responder com pelo menos um modelo; senão Ollama |
| **Somente Strata** | Se o Strata não responder, o chat não inicia e a mensagem diz o que abrir |
| **Somente Ollama** | Ignora o Strata, mesmo aberto |

- **Strata** (prioritário): você instala e carrega o modelo; **o programa não instala o Strata**. O Open WebUI recebe uma conexão compatível com OpenAI, passando pela guarda de contexto. A janela de contexto vem do que o Strata informar (sem isso, 131072 tokens). O Strata **recusa** pedidos maiores que o contexto escolhido; a guarda percebe a recusa e refaz o pedido com menos texto antigo.
- **Ollama** (alternativa, para quando o Strata não roda na sua placa ou não instalou): o programa **tenta** instalar (winget, ou o instalador oficial), **o que nem sempre funciona e pode exigir instalação manual**; depois baixa um dos modelos prontos (`qwen3:4b`, `8b`, `14b`, `30b`) conforme a memória da placa e o seleciona.
- A escolha fica em `%APPDATA%\iped-ia-mcp\config.json` (`motor_ia`) ou em `--motor auto|strata|ollama`. O modelo do Strata fica em `modelo_strata`.
- Menus: **IA → Motores de IA (Strata e Ollama)** (estado e escolha), **IA → Desempenho e contexto** (memória, o que cabe, ajustes do Ollama) e **IA → Dependências**.
- Validado com o Strata e o modelo `Qwen4-35B-A3B` (versão Compact, 128K de contexto): executou as ferramentas do IPED pelo Open WebUI. Outros modelos e máquinas não foram testados. Trocar de motor no meio da conversa não é automático.

Detalhes, modelo recomendado, tabela de memória e solução de problemas: **[docs/GUIA-IA.md](docs/GUIA-IA.md)**.

## Chat no Open WebUI

O **Chat com IA** sobe o Open WebUI **sem tela de login, só em `127.0.0.1`** (porta **3737**; dados em `%APPDATA%\iped-ia-mcp\openwebui\data-local`), cadastra o servidor MCP do IPED (URL e token da execução), cria o modelo **Analista IPED** e abre o navegador. Validado contra o Open WebUI 0.13; versões muito diferentes podem exigir cadastro manual (o programa avisa). Se o Open WebUI faltar, o botão oferece instalar um ambiente próprio em `%APPDATA%\iped-ia-mcp\openwebui` (Python 3.11 e internet).

### O modelo "Analista IPED"

- Parâmetros já configurados para análise forense: **temperatura 0,6, top P 0,95, top K 20** (perfil recomendado pelo Qwen3; temperatura baixa demais não melhora o acerto em estudos e aumenta o risco de repetição em loop; veja as [referências e a simulação](docs/GUIA-IA.md#7-parâmetros-do-modelo-temperatura-top-k-e-top-p)), janela de **131072 tokens** (com o Strata vale a janela informada por ele) e, no Ollama, `keep_alive` de 30 min. Títulos, etiquetas e sugestões automáticas ficam desligados para não gastar tempo de GPU. As ferramentas internas do Open WebUI ficam desligadas.

**Por que esses parâmetros?** Perfil de amostragem moderado (temperatura 0,6): estudos publicados não mostram perda de acerto entre 0 e 1, e valores muito baixos aumentam o risco de a IA repetir o mesmo trecho em loop. O top K 20 e o top P 0,95 cortam as opções improváveis sem engessar a investigação. Os valores vêm do perfil do fabricante do Qwen3 e ainda não foram comparados em testes reais. **Para mudar:** no Open WebUI, **Workspace → Models → Analista IPED → Advanced Params** (para todos os chats), **Settings → General → Advanced Parameters** (sua conta) ou os controles do próprio chat; o [guia mostra cada caminho](docs/GUIA-IA.md#onde-mudar-a-temperatura-o-top-p-o-top-k-e-os-outros). Se a IA ficar repetitiva ou dispersa, ajuste por lá (veja a [explicação com referências](docs/GUIA-IA.md#7-parâmetros-do-modelo-temperatura-top-k-e-top-p)).

- **Instruções** (`prompts/analista.md`, também exposto como prompt MCP `analista_forense`): relatam só o que foi executado, separam busca sem resultado de busca com falha, tentam outros grupos de conceitos antes de descartar uma hipótese e avaliam em dois eixos (cobertura do exame e sustentação no material examinado). Os argumentos das ferramentas devem ser JSON válido. Para usar o seu texto, salve-o como `prompt.md` em `%APPDATA%\iped-ia-mcp`: esse arquivo tem prioridade e fica só no seu computador.

### Ferramentas que o modelo enxerga

Cada ferramenta ocupa contexto (a lista inteira passa de 9 mil tokens). O menu **IA → Ferramentas da IA…** lista todas, agrupadas (Geral, Regex, UFED, WhatsApp, Marcadores), mostra o total de tokens e deixa ligar e desligar cada uma; vale no próximo chat. O padrão são as **12 essenciais**: `list_sources`, `search`, `topic_search`, `doc_info`, `doc_text`, `whatsapp_overview`, `whatsapp_account`, `whatsapp_conversation`, `whatsapp_text_search`, `bookmarks_list`, `bookmarks_create`, `bookmarks_add`. Regex e UFED ficam desligadas. Pela linha de comando: `--ferramentas busca,doc_info,...`. O servidor MCP em si continua expondo todas as ferramentas a outros clientes.

### Guarda de contexto

Entre o Open WebUI e o motor de IA o programa sobe um pequeno intermediário local (`127.0.0.1:11435`, só biblioteca padrão). Toda chamada de chat passa por ele:

- Se a conversa (prompt + ferramentas + resultados) passa da janela do modelo, ele **encurta os resultados de ferramentas mais antigos** (depois descarta turnos antigos), mantendo sempre o prompt e a pergunta.
- A conta de tokens é uma estimativa. Ele se **autocorrige**: com o Ollama, refaz a chamada com mais margem se vier "No user query found" (até 3 vezes) e aprende quantos tokens o modelo leu; com o Strata, aprende o fator pela recusa de contexto. O fator só sobe, nunca afrouxa.
- **Conserta argumentos de ferramenta cortados** (JSON incompleto), comum em modelos locais.
- Cada chamada vira uma linha no log, por exemplo `[contexto] chat #7 (modelo): ~13200 de 116986 tokens úteis (janela 131072): cabe.` Com o chat no ar, uma barra mostra o uso do contexto (verde, âmbar, vermelho) e a velocidade (tok/s); acima de 80 % aparece o aviso para começar uma nova conversa.
- O cálculo é guardado por mensagem (cada mensagem é contada uma vez), então a guarda gasta cerca de 1 a 2 ms mesmo em conversas longas, e o conserto de argumentos pula os eventos de texto comum.
- Se o motor estiver em outra máquina, `--ollama-url` continua valendo.

### Como o modelo busca melhor

- **`search` já explica os resultados**: para os primeiros (`preview`, padrão 8) devolve nome, caminho, data e o **trecho onde o termo aparece**, sem uma chamada `doc_info` por item.
- **`topic_search`**: a busca livre do IPED casa a palavra **exata** (`comprar` não casa `comprou`). Esta ferramenta roda cada termo **escolhido pelo próprio modelo** como consulta separada, com a contagem por termo e a união. **Não há lista de temas nem de sinônimos embutida**: quem decide o que procurar é o modelo.
- **Campos com `:` no nome** (`audio:transcription`, `ufed:...`, `Communication:From`) precisam de barra (`audio\:transcription`) ou o IPED responde HTTP 500. O programa coloca a barra sozinho nas buscas.

### GPU de 8 GB

Modelos acima de ~9B parâmetros não cabem na placa e rodam em parte na CPU, muito lentos. Com 8 GB use um modelo de 4B a 8B (ex.: `qwen3:8b`) e deixe só as ferramentas de que precisa. A janela avisa quando o modelo escolhido é grande. Com Ollama, `OLLAMA_FLASH_ATTENTION=1` e `OLLAMA_KV_CACHE_TYPE=q8_0` ajudam; o botão **Aplicar ajustes no Ollama** grava essas variáveis.

## Ferramentas do IPED (comandos)

Nomes como o agente os vê no Open WebUI e no opencode (prefixo `iped_` = nome do servidor; no código, as funções não levam o prefixo). **34 ficam ativas por padrão**; as 4 de remoção de marcadores só ligam com `IPED_MCP_ALLOW_DESTRUCTIVE=1` (veja [Segurança](#segurança-e-auditoria)). Toda busca exige `source_id` (use `iped_list_sources`). Os parâmetros vêm do código; `*` marca os obrigatórios.

#### Descobrir e buscar

| Ferramenta | O que faz | Parâmetros (`*` = obrigatório) |
|---|---|---|
| `iped_list_sources` | Lista os sources registrados no IPED (`GET /sources/`) | — |
| `iped_search` | Busca Lucene livre: contagem total + amostra de doc IDs | `query`*, `source_id`*, `limit`, `extra_filters`, `preview` |
| `iped_topic_search` | Roda vários termos escolhidos pelo modelo, cada um como busca separada (radical automático em palavras longas), com contagem por termo e união | `source_id`*, `terms`*, `expand`, `limit_per_term`, `extra_filters` |

#### Ler documentos

| Ferramenta | O que faz | Parâmetros (`*` = obrigatório) |
|---|---|---|
| `iped_doc_info` | Propriedades de um documento (conjunto curado, `fields` ou `all`) | `source_id`*, `doc_id`*, `fields`, `all` |
| `iped_doc_text` | Texto extraído de um documento (truncado, paginado) | `source_id`*, `doc_id`*, `max_chars`, `offset` |
| `iped_get_document` | Retorna as `properties` completas de um documento | `source_id`*, `doc_id`* |
| `iped_doc_export` | Baixa o arquivo bruto de um documento para o disco | `source_id`*, `doc_id`*, `dest_dir`* |
| `iped_thumb_export` | Baixa a thumbnail de um documento para o disco | `source_id`*, `doc_id`*, `dest_dir`* |

#### Regex (CPF, CNPJ, URL…)

| Ferramenta | O que faz | Parâmetros (`*` = obrigatório) |
|---|---|---|
| `iped_regex_list_types` | Tipos `Regex:*` disponíveis no source (CNPJ, CPF, URL, etc.) | `source_id`*, `sample_size` |
| `iped_regex_stats` | Matches e valores distintos de um tipo `Regex:*` | `source_id`*, `attribute`* |
| `iped_regex_top_values` | Top valores mais frequentes de um tipo `Regex:*` | `source_id`*, `attribute`*, `top` |
| `iped_regex_value_docs` | Docs onde um valor específico de um tipo `Regex:*` aparece | `source_id`*, `attribute`*, `value`*, `limit` |
| `iped_regex_export_csv` | Exporta a tabela de frequência de um tipo `Regex:*` como CSV | `source_id`*, `attribute`*, `output_dir` |

#### UFED (extração de celular)

| Ferramenta | O que faz | Parâmetros (`*` = obrigatório) |
|---|---|---|
| `iped_ufed_device_info` | Device Information do source: tabela nome/valor (IMEI, ICCID, IMSI, MSISDN, Serial, modelo, SO, Apple ID, operadora, etc.) | `source_id`* |
| `iped_ufed_list_fields` | Referência dos campos `ufed:`: indexados (buscáveis) e não indexados (retornam HTTP 500) | — |
| `iped_ufed_search` | Busca documentos por atributo `ufed:` (escape `ufed\:` tratado internamente); retorna `id`, `name` e o campo buscado (+ `ufed:EntryValue` quando `attribute` é `EntryName`) | `source_id`*, `attribute`*, `value`, `values`, `extra_filters`, `limit` |

#### WhatsApp

| Ferramenta | O que faz | Parâmetros (`*` = obrigatório) |
|---|---|---|
| `iped_whatsapp_overview` | Triagem do WhatsApp no source: totais, período, série mensal, conversas distintas e top interlocutores | `source_id`*, `top` |
| `iped_whatsapp_account` | Conta do dono do WhatsApp: JID, número, nome de exibição e status | `source_id`* |
| `iped_whatsapp_conversation` | Analisa uma conversa privada: volume total, período, intensidade e divisão enviado/recebido | `source_id`*, `number`*, `granularity` |
| `iped_whatsapp_conversation_window` | Analisa uma conversa privada numa janela de tempo, segmentada por tipo (texto, áudio, imagem, vídeo, PDF) | `source_id`*, `number`*, `start`*, `end`* |
| `iped_whatsapp_text_search` | Busca um termo em todas as conversas privadas (corpo da mensagem, transcrição de áudio e texto de PDF) | `source_id`*, `term`*, `top` |
| `iped_whatsapp_export_conversation` | Exporta as mensagens de uma conversa privada para um JSON local (texto, transcrição de áudio, texto de PDF) | `source_id`*, `number`*, `start`, `end`, `limit`, `output_dir` |
| `iped_whatsapp_profile_photo` | Baixa a foto de perfil cacheada de um número (dono ou interlocutor) | `source_id`*, `number`*, `dest_dir`* |
| `iped_whatsapp_reference` | Referência validada de campos, padrões de name, marcadores de tipo e queries canônicas do WhatsApp | — |

#### Marcadores (bookmarks)

| Ferramenta | O que faz | Parâmetros (`*` = obrigatório) |
|---|---|---|
| `iped_bookmarks_list` | Lista os nomes dos bookmarks | `source_id`* |
| `iped_bookmarks_docs` | Docs de um bookmark (IDs por source, paginado) | `bookmark`*, `source_id`*, `limit`, `offset` |
| `iped_bookmarks_create` | Cria um bookmark vazio | `name`*, `source_id`* |
| `iped_bookmarks_add` | Adiciona documentos a um bookmark | `bookmark`*, `docs`*, `source_id`* |
| `iped_bookmarks_save_search` | Executa uma busca Lucene e salva os resultados num bookmark | `bookmark`*, `query`*, `source_id`*, `limit` |
| `iped_bookmarks_report` | Amostra de documentos de um bookmark com propriedades-chave | `bookmark`*, `source_id`*, `limit` |
| `iped_bookmarks_download` | Baixa todos os arquivos de um bookmark para uma pasta local | `bookmark`*, `dest_dir`*, `source_id`* |
| `iped_bookmarks_download_info` | Exporta todas as informações textuais estruturadas de um bookmark para um arquivo JSON | `bookmark`*, `dest_dir`*, `source_id`* |
| `iped_bookmarks_create_from_file` | Cria um bookmark a partir de um txt (1 doc ID ou MD5 por linha) | `name`*, `path`*, `source`* |
| `iped_bookmarks_add_from_file` | Adiciona a um bookmark os docs de um txt | `bookmark`*, `path`*, `source`* |

#### Marcadores: remoção (desligadas por padrão)

| Ferramenta | O que faz | Parâmetros (`*` = obrigatório) |
|---|---|---|
| `iped_bookmarks_remove` | Remove documentos de um bookmark | `bookmark`*, `docs`*, `source_id`* |
| `iped_bookmarks_rename` | Renomeia um bookmark | `old_name`*, `new_name`*, `source_id`* |
| `iped_bookmarks_delete` | Exclui um bookmark (não os documentos indexados) | `bookmark`*, `source_id`* |
| `iped_bookmarks_remove_from_file` | Remove de um bookmark os docs de um txt | `bookmark`*, `path`*, `source`* |

Campos `ufed:` indexados: `EntryName`, `EntryValue`, `EntryCategory`, `Source`, `extractionName`, `Name`, `URL`, `ChangeTime`, `decoding_confidence`, `isrelated`, `fs`, `MD5`, `SHA256`. Não indexados (a busca devolve HTTP 500): `local_path`, `labels`.

## A janela do programa

Assistente em etapas, tema escuro e menus suspensos (duplo clique no `.exe`, sem argumentos; com `--root`, `--cases-dir`… usa o modo console). A primeira etapa pergunta a **tarefa**:

| Tarefa | Etapas |
|---|---|
| Indexar um novo caso | Tarefa, IPED, Evidências, Pasta do caso, Processamento, Assistente de IA, Revisar, Executar |
| Abrir um caso já indexado | Tarefa, Pasta do caso, Revisar, Executar |
| Conversar com a IA (um caso ou vários) | Tarefa, IPED, Pasta do caso, Assistente de IA, Revisar, Executar |

- Cada etapa valida o que foi informado antes de avançar. **Processamento** lê os perfis do IPED (subpastas de `profiles`) e aceita argumentos extras. **Revisar** mostra o comando exato (`java -jar iped.jar -d ORIGEM -o DESTINO [-profile PERFIL] [extras]`); essas opções do IPED **não foram validadas aqui contra o IPED real**.
- **Executar**: andamento, botões *Abrir no IPED* e *Conversar com a IA* e os detalhes técnicos (log recolhido). Nenhum terminal aparece; os processos rodam escondidos. O chat sobe em cinco passos (IPED → MCP → Guarda → Open WebUI → Pronto).
- **Barra lateral**: mostra se IPED, motor de IA e Open WebUI estão prontos e o uso de CPU, GPU (via `nvidia-smi`) e memória, atualizado a cada 2 s. Tudo é lido localmente.
- **Menu IPED → Dependências**: lista o que o IPED e a IA precisam, o que foi encontrado e o que falta, com instalação direta quando existe: Java, Visual C++, Ollama, modelo de IA, Open WebUI e módulos Python opcionais (JEP, numpy, faster-whisper, face_recognition). Com o Strata em uso, o item do modelo mostra o modelo dele e o Ollama aparece só como alternativa. Itens sem instalador automático (CoreNLP, plugin JPEG2000, MPlayer, dicionários do Tesseract, cuDNN/cuBLAS) mostram onde obter. Java e Ollama tentam o winget e, se falhar, o instalador oficial; cada passo fica em `%APPDATA%\iped-ia-mcp\instalacao.log`. **Os comandos de instalação dos módulos Python e do Java estão marcados "a validar"** e os endereços de download **não foram testados em um Windows real**.
- **Menu IA**: Ferramentas da IA, Motores de IA, Desempenho e contexto, Dependências.

As telas de exemplo estão no [passo a passo com o Strata](#passo-a-passo-com-o-strata).

## Segurança e auditoria

- **Token** (`IPED_MCP_TOKEN`) e escuta só em `127.0.0.1` por padrão; fora dele o servidor não sobe sem token.
- **Ferramentas destrutivas desligadas por padrão**: `bookmarks_remove`, `bookmarks_rename`, `bookmarks_delete` e `bookmarks_remove_from_file`. Criar e acrescentar continuam. O servidor (`python main.py`) só as liga com `IPED_MCP_ALLOW_DESTRUCTIVE=1`; **o launcher e a janela do programa as mantêm sempre desligadas** (remover marcadores se faz no próprio IPED).
- **Auditoria em cadeia de hash** (`audit/iped-mcp-audit.jsonl`): uma linha por chamada (ferramenta, argumentos, ok/erro, duração), **sem o conteúdo devolvido**. Confira com `python -m iped_mcp.security` ou `iped-ia-mcp.exe --modo verificar`.
- Use sempre modelo **local**: o servidor dá acesso a dados de casos.

### Vários servidores IPED (multi-endpoint)

O MCP aceita **N endpoints IPED** e age como proxy/roteador transparente: para
o agente continua parecendo um único IPED com um conjunto unificado de
sources (o endpoint nunca é exposto; erros são centrados em source).

```
# múltiplos endpoints (ids únicos):
IPED_ENDPOINTS=ep1=http://host:1234,ep2=http://host:1235

# ou um único (id `default`):
IPED_URL=http://host:1234
```

- `IPED_ENDPOINTS` e `IPED_URL` juntas → erro explícito no startup.
- No startup o MCP sonda `GET /sources/` em paralelo em cada endpoint
  (timeout ~5 s). **Source id duplicado entre endpoints → o MCP não sobe**
  (source id é globalmente único).
- Endpoint offline no startup → aviso no log; o MCP sobe e os sources dele
  simplesmente não aparecem. Todos offline → aviso em destaque; o MCP sobe.
- Toda busca exige `source_id` → 1 request (roteada por registry em memória,
  custo zero extra).
- **Bookmarks são por servidor** (restrição da API do IPED): toda tool
  `bookmarks_*` recebe `source_id` obrigatório e age apenas no servidor
  correspondente. Docs de outro servidor → erro.


### Subir as Web APIs do IPED (launcher)

O launcher (`web-api-launcher.py`) sobe uma instância da IPED Web API para cada
source de um `multicases.json`, alocando uma porta livre a partir de `1234` e
encerrando todos os servidores no Ctrl+C. É **recomendado no Windows** (gerencia
os processos Java via Job Object).

```bash
python web-api-launcher.py --root "C:\caminho\para\iped" --sources "C:\caminho\multicases.json"
```

Sem argumentos, usa `./` como root e `./multicases.json`. Detalhes em
`WEB-API-LAUNCHER.md`.


## Outros clientes MCP

O servidor MCP também serve outros clientes. Suba-o manualmente com `uv run main.py` (`http://127.0.0.1:8000/mcp`).

**Open WebUI manual** (v0.6.31+): Admin Settings → External Tools → **+** → **MCP (Streamable HTTP)** → URL `http://127.0.0.1:8000/mcp` e o token. No modelo: contexto de 16k ou mais e raciocínio ligado. Não validado contra o Open WebUI e o IPED reais nesse caminho manual (os testes usam clientes MCP em memória).

**opencode**:

Adicione ao `opencode.json` (raiz do projeto ou `~/.config/opencode/opencode.json`),
apontando para a porta do servidor:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "iped": {
      "type": "remote",
      "url": "http://localhost:8000/mcp",
      "enabled": true
    }
  }
}
```

Suba o servidor com `uv run main.py` antes de usar o opencode.
As tools acima ficarão disponíveis para o agente.


É recomendável executar o MCP no mesmo ambiente do opencode, preferencialmente WSL2 (foi testado assim).

## Desenvolvimento

### Estrutura do código

- `main.py` — servidor MCP (cria o FastMCP, registra as tools, roda)
- `src/iped_mcp/client.py` — `IPEDClient` (API REST do IPED, 1 endpoint)
- `src/iped_mcp/router.py` — `Router` (proxy multi-endpoint: sonda, registry
  source→endpoint, roteamento, bookmarks por servidor)
- `src/iped_mcp/core/` — tools de acesso genérico (`tool.py`)
- `src/iped_mcp/ufed/` — tools de atributos `ufed:` (`tool.py`, `queries.py`)
- `src/iped_mcp/regex/` — tools de atributos `Regex:*` (`tool.py`, `queries.py`, `scan.py`)
- `src/iped_mcp/bookmarks/` — tools de bookmarks (`tool.py`, `download.py`, `idsfile.py`)
- `src/iped_mcp/whatsapp/` — tools de WhatsApp (`tool.py`, `queries.py`, `collect.py`)
- `tests/` — testes unitários e de integração (integração pula se o IPED estiver fora)


### Setup

```bash
uv sync
```

### Uso

Subir o servidor manualmente (HTTP):

```bash
uv run main.py
```

O servidor fica disponível em `http://127.0.0.1:8000/mcp`.

### Testes

```bash
uv run pytest
```


Os testes usam clientes MCP em memória; a GUI exige `tkinter` (`tests/test_theme.py` é pulado sem ele).

## Origem e histórico do fork

- **Original**: [`caiocfcs/iped-mcp`](https://github.com/caiocfcs/iped-mcp), de Caio: o servidor MCP, as ~37 ferramentas sobre a Web API do IPED, o roteamento multi-endpoint e o `web-api-launcher.py`. **As ferramentas originais não foram alteradas.**
- **Acrescentado neste fork** (para usar com o Open WebUI e distribuir como programa): token e escuta local, auditoria em cadeia de hash, remoção de marcadores sob controle, prompt do analista, `topic_search`, resultados com trecho, guarda de contexto, janela em assistente, executável `iped-ia-mcp` para Windows e o suporte ao Strata.
- **Versões**: a janela da 0.6.x continua na release `v0.6.0` e na branch `estavel-v0.6`. Em 1.0 veio o assistente em etapas; em 1.1 o programa passou a rodar sem janela de terminal; em 1.3 o motor ficou só no Ollama com instalação automática; em **1.4** o **Strata** virou o motor prioritário, com o Ollama como alternativa. Cada versão tem notas na aba Releases.

## Colabore: testadores, colaboradores e quem quer melhorar a ferramenta

Este projeto é feito para quem trabalha com perícia e análise de dados no IPED, e melhora com o uso real. Se você quer ajudar, qualquer contribuição vale:

- **Testar** em outros computadores e placas (4, 8, 12, 16 GB ou mais) e contar quanto de velocidade, memória e contexto funcionou. Os números medidos por vocês substituem as simulações dos guias.
- **Comparar** Strata e Ollama, e os modelos recomendados, com **dados fictícios ou de treinamento**. Não use a ferramenta em investigações reais: ela é experimental e ainda não foi validada para esse uso.
- **Relatar problemas** e sugerir melhorias abrindo uma [issue](../../issues), dizendo a versão do programa, o motor usado e o que aconteceu.
- **Contribuir com código ou documentação** por pull request; o [guia para leigos](docs/GUIA-IA.md) e a seção Desenvolvimento acima mostram como rodar os testes.

Nunca publique dados de casos, nomes de investigados nem trechos de provas em issues ou pull requests.

## Licença

As contribuições deste fork estão sob a [licença MIT](LICENSE). O código derivado de [`caiocfcs/iped-mcp`](https://github.com/caiocfcs/iped-mcp), de Caio, pertence ao autor original, que não declara licença; os arquivos derivados trazem um aviso no início e o [NOTICE](NOTICE) explica o que é cada parte.
