# iped-ia-mcp

Conversar com um caso do **IPED** usando uma IA que roda **no seu computador**. O programa liga o IPED a um chat
([Open WebUI](https://github.com/open-webui/open-webui)) e a um motor de IA local, o **[Strata](https://github.com/Niko1221/Strata)** (prioritário) ou o **Ollama**.
Por baixo há um servidor **MCP** (FastMCP) com **24 ferramentas** que consultam os dados indexados pelo IPED.

> **Quer só usar a IA?** Leia o **[Guia da IA para leigos](docs/GUIA-IA.md)**: escolher entre Strata e Ollama, modelo recomendado,
> quanta memória o computador precisa e ajustes de contexto.

> **Versão experimental.** O chat foi validado apenas com um modelo (Qwen4-35B-A3B no Strata) e um computador; as opções de indexação não foram testadas contra o IPED real, e a instalação automática do Ollama e os links de download não foram testados em um Windows real. Use com dados fictícios ou de treinamento até que seja validado para o seu caso.

> **O que é novo aqui.** O IPED já tem recursos próprios de IA (transcrição de áudio, reconhecimento facial, resumo e classificação de conversas), há propostas públicas de assistentes dentro do próprio IPED e existem outros servidores MCP para ele. Este projeto não se apresenta como o primeiro nem como substituto: é uma opção **local e pronta para usar** para **conversar com o caso já indexado**, com motor de IA local, segurança e auditoria. A ideia de ligar o IPED a um modelo por MCP veio do projeto de **Caio** ([`caiocfcs/iped-mcp`](https://github.com/caiocfcs/iped-mcp)). A versão 2.0.0 é uma nova geração do programa, reescrita e redesenhada por dentro (veja o [histórico de mudanças](CHANGELOG.md)).

> **Uso local e privacidade.** Motor de IA local: Strata (prioritário) ou Ollama. No uso padrão, casos, perguntas e respostas **não saem do computador** (`127.0.0.1`). Como o MCP é um protocolo aberto, **quem ligar o servidor a um modelo em nuvem envia o conteúdo ao provedor**. Este projeto foi pensado para uso local e **não recomenda isso com dados sensíveis**.

## Sumário

**Primeiros passos**
1. [Como funciona](#como-funciona)
2. [O IPED e seus recursos](#o-iped-e-seus-recursos)
3. [Começando](#começando)
4. [Passo a passo com o Strata](#passo-a-passo-com-o-strata)

**Tutoriais e guias** (no [Guia da IA para leigos](docs/GUIA-IA.md))
- [Qual motor usar: Strata ou Ollama](docs/GUIA-IA.md#2-qual-motor-usar)
- [Instalar o Strata e o Ollama, passo a passo](docs/GUIA-IA.md#instalar-o-strata-e-o-ollama-passo-a-passo)
- [Usar o Strata: escolher e carregar o modelo](docs/GUIA-IA.md#3-usando-o-strata) · [usar o Ollama](docs/GUIA-IA.md#4-usando-o-ollama)
- [Quanta memória preciso (e o que esperar por placa)](docs/GUIA-IA.md#5-quanto-de-memória-eu-preciso) · [contexto](docs/GUIA-IA.md#6-contexto-quanto-configurar)
- [Parâmetros do modelo e onde mudar a temperatura, top P e top K](docs/GUIA-IA.md#7-parâmetros-do-modelo-temperatura-top-k-e-top-p)
- [Subagentes (opcional)](docs/GUIA-IA.md#subagentes-opcional-experimental) · [Se algo der errado](docs/GUIA-IA.md#8-se-algo-der-errado) · [Se o Strata estiver lento](docs/GUIA-IA.md#se-o-strata-estiver-lento) · [Perguntas frequentes](docs/GUIA-IA.md#perguntas-frequentes)
- [Privacidade](docs/GUIA-IA.md#9-privacidade) · [O que ainda não foi validado](docs/GUIA-IA.md#10-o-que-ainda-não-foi-validado) · [Quero ajudar a testar](docs/GUIA-IA.md#11-quero-ajudar-a-testar-e-melhorar)

**Referência**
5. [Motor de IA: Strata e Ollama](#motor-de-ia-strata-e-ollama)
6. [Chat no Open WebUI](#chat-no-open-webui)
7. [Ferramentas do IPED (comandos)](#ferramentas-do-iped-comandos)
8. [A janela do programa](#a-janela-do-programa)
9. [Segurança e auditoria](#segurança-e-auditoria) · [vários servidores IPED (multi-endpoint)](#vários-servidores-iped-multi-endpoint)
10. [Outros clientes MCP (opencode e Open WebUI manual)](#outros-clientes-mcp)
11. [Desenvolvimento](#desenvolvimento)

**Projeto**
12. [Origem e histórico do fork](#origem-e-histórico-do-fork) · [Histórico de mudanças (CHANGELOG)](CHANGELOG.md)
13. [Colabore: testadores e colaboradores](#colabore-testadores-colaboradores-e-quem-quer-melhorar-a-ferramenta)
14. [Licença](#licença) · [Baixar o programa (Releases)](../../releases)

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

Por isso, este projeto não apresenta "IA no IPED": ele oferece uma forma local de **conversar com o caso já indexado**, com a IA decidindo quais buscas fazer. Outras iniciativas públicas seguem o mesmo caminho e podem ser mais adequadas ao seu caso; acompanhe também o [repositório do IPED](https://github.com/sepinf-inc/IPED). Para ligar ou ajustar qualquer recurso acima, use o IPED (veja a wiki dele); o iped-ia-mcp só lê o resultado.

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

Cada ferramenta ocupa contexto (a lista inteira tem cerca de 4.500 tokens, metade do que tinha antes da reescrita). O menu **IA → Ferramentas da IA…** lista todas, agrupadas (Geral, Regex, UFED, Mensagens, Marcadores), mostra o total de tokens e deixa ligar e desligar cada uma; vale no próximo chat. O padrão são as **12 essenciais**: `list_sources`, `search`, `search_terms`, `item_info`, `item_text`, `chat_overview`, `chat_conversation`, `chat_search`, `bookmarks_list`, `bookmark_items`, `bookmark_create`, `bookmark_add`. Regex e UFED ficam desligadas. Pela linha de comando: `--ferramentas search,item_info,...` (nomes da versão anterior, como `doc_info`, são traduzidos sozinhos). O servidor MCP em si continua expondo todas as ferramentas a outros clientes.

### Guarda de contexto

Entre o Open WebUI e o motor de IA o programa sobe um pequeno intermediário local (`127.0.0.1:11435`, só biblioteca padrão). Toda chamada de chat passa por ele:

- Se a conversa (prompt + ferramentas + resultados) passa da janela do modelo, ele **encurta os resultados de ferramentas mais antigos** (depois descarta turnos antigos), mantendo sempre o prompt e a pergunta.
- A conta de tokens é uma estimativa. Ele se **autocorrige**: com o Ollama, refaz a chamada com mais margem se vier "No user query found" (até 3 vezes) e aprende quantos tokens o modelo leu; com o Strata, aprende o fator pela recusa de contexto. O fator só sobe, nunca afrouxa.
- **Conserta argumentos de ferramenta cortados** (JSON incompleto), comum em modelos locais.
- Cada chamada vira uma linha no log, por exemplo `[contexto] chat #7 (modelo): ~13200 de 116986 tokens úteis (janela 131072): cabe.` Com o chat no ar, uma barra mostra o uso do contexto (verde, âmbar, vermelho) e a velocidade (tok/s); acima de 80 % aparece o aviso para começar uma nova conversa.
- O cálculo é guardado por mensagem (cada mensagem é contada uma vez), então a guarda gasta cerca de 1 a 2 ms mesmo em conversas longas, e o conserto de argumentos pula os eventos de texto comum.
- Se o motor estiver em outra máquina, `--ollama-url` continua valendo.

### Como o modelo busca melhor

- **`search` já explica os resultados**: para os primeiros (`preview`, padrão 8) devolve nome, caminho, data e o **trecho onde o termo aparece**, sem uma chamada `item_info` por item. As propriedades dos itens vêm em lote quando o IPED oferece a rota `docs/batch`; nas versões que não têm, em chamadas paralelas.
- **`search_terms`**: a busca livre do IPED casa a palavra **exata** (`comprar` não casa `comprou`). Esta ferramenta roda cada termo **escolhido pelo próprio modelo** como consulta separada (sem acento e, em palavras longas, com radical: `relatório` vira `relatori*`), com a contagem por termo e a união. **Não há lista de temas nem de sinônimos embutida**: quem decide o que procurar é o modelo.
- **Campos com `:` no nome** (`audio:transcription`, `ufed:...`, `Communication:From`) precisam de barra (`audio\:transcription`) ou o IPED responde HTTP 500. O programa coloca a barra sozinho nas buscas.

### Subagentes (opcional, experimental)

O Open WebUI tem a ferramenta `delegate_task`: o Analista IPED entrega uma parte do trabalho (por exemplo, "revise estes 30 itens") a um subagente e recebe só o resumo, o que poupa a conversa principal em perguntas grandes. Vem **desligado**. Para ligar, use `--subagentes` na linha de comando (ou `"subagentes": true` na configuração).

- Roda **1 subagente por vez** por padrão; `--subagentes-simultaneos 2` permite mais, para comparar tempos. Numa placa só, simultâneos tendem a ser mais lentos (estimativa por cálculo, não medição).
- Só subagentes em primeiro plano enxergam as ferramentas do IPED; os de segundo plano ficam desligados.
- As conversas dos subagentes ficam no Open WebUI, fora do registro de auditoria deste programa.
- Ainda **não foi validado** numa instalação real com o Strata. Detalhes no [guia](docs/GUIA-IA.md#subagentes-opcional-experimental).

### GPU de 8 GB

Modelos acima de ~9B parâmetros não cabem na placa e rodam em parte na CPU, muito lentos. Com 8 GB use um modelo de 4B a 8B (ex.: `qwen3:8b`) e deixe só as ferramentas de que precisa. A janela avisa quando o modelo escolhido é grande. Com Ollama, `OLLAMA_FLASH_ATTENTION=1` e `OLLAMA_KV_CACHE_TYPE=q8_0` ajudam; o botão **Aplicar ajustes no Ollama** grava essas variáveis.

## Ferramentas do IPED (comandos)

Nomes como o agente os vê no Open WebUI e no opencode (prefixo `iped_` = nome do servidor; no código, as funções não levam o prefixo). **21 ficam ativas por padrão**; as 3 que tiram itens, renomeiam ou apagam marcadores só ligam com `IPED_MCP_ALLOW_DESTRUCTIVE=1` (veja [Segurança](#segurança-e-auditoria)). Toda ferramenta de caso exige `source_id` (use `iped_list_sources`). `*` marca os parâmetros obrigatórios. Toda ferramenta declara ao cliente se só lê (`readOnlyHint`) ou se altera algo (`destructiveHint`).

Arquivos gravados pelas ferramentas (itens, CSV, conversas, fotos, exportação de marcadores) vão sempre para a pasta de exportação (`IPED_MCP_EXPORT_DIR`, padrão `~/iped-ia-mcp/exportacoes`), separada por fonte; o modelo não escolhe caminhos. Toda gravação devolve o **SHA-256** do que foi salvo.

#### Descobrir e buscar

| Ferramenta | O que faz | Parâmetros |
|---|---|---|
| `iped_list_sources` | Fontes do caso (celular, computador, nuvem) de todos os servidores IPED, com avisos de servidor fora do ar | — |
| `iped_search` | Busca Lucene: total, ids e, para os primeiros, nome, caminho, data e trecho onde o termo aparece | `query*`, `source_id*`, `limit`, `filters`, `preview` |
| `iped_search_terms` | Vários termos de uma vez, cada um como busca própria (sem acento, com radical), com contagem por termo e união | `source_id*`, `terms*`, `expand`, `per_term`, `filters` |

#### Ler e exportar itens

| Ferramenta | O que faz | Parâmetros |
|---|---|---|
| `iped_item_info` | Propriedades de um item: conjunto curto e útil, campos escolhidos (`fields`) ou todos (`all`) | `source_id*`, `doc_id*`, `fields`, `all` |
| `iped_item_text` | Texto extraído, em fatias (`next_offset` para continuar) | `source_id*`, `doc_id*`, `offset`, `max_chars` |
| `iped_item_export` | Salva o arquivo original (`kind=file`) ou a miniatura (`kind=thumb`) com SHA-256 | `source_id*`, `doc_id*`, `kind` |

#### Regex (CPF, CNPJ, e-mail, URL…)

| Ferramenta | O que faz | Parâmetros |
|---|---|---|
| `iped_regex_types` | Tipos `Regex:*` com resultados na fonte, lidos da configuração do próprio caso quando ela está acessível | `source_id*` |
| `iped_regex_values` | Valores mais frequentes de um tipo, totais e valores distintos; `csv=true` grava a tabela completa | `source_id*`, `attribute*`, `top`, `csv` |
| `iped_regex_items` | Itens onde um valor aparece | `source_id*`, `attribute*`, `value*`, `limit` |

#### UFED (extração de celular)

| Ferramenta | O que faz | Parâmetros |
|---|---|---|
| `iped_device_info` | Dados do aparelho lidos da tabela "Device Info" (IMEI, ICCID, IMSI, MSISDN, modelo, sistema, contas) | `source_id*` |
| `iped_ufed_search` | Busca por atributo `ufed:` com um ou vários valores; sem atributo, lista os campos buscáveis | `source_id*`, `attribute`, `value`, `values`, `filters`, `limit` |

Campos `ufed:` indexados: `EntryName`, `EntryValue`, `EntryCategory`, `Source`, `extractionName`, `Name`, `URL`, `ChangeTime`, `decoding_confidence`, `isrelated`, `fs`, `MD5`, `SHA256`. Não indexados (a busca daria HTTP 500, então a ferramenta recusa antes): `local_path`, `labels`.

#### Mensagens (WhatsApp e outros mensageiros)

Funcionam com as mensagens lidas pelo próprio IPED e com as vindas de relatórios UFED, pelos campos comuns `Communication:*`. Números são comparados só pelos dígitos (`+55 (11) 99999-0000` casa `5511999990000@s.whatsapp.net`).

| Ferramenta | O que faz | Parâmetros |
|---|---|---|
| `iped_chat_overview` | Triagem: conta do dono, totais, período, série por mês e principais conversas | `source_id*`, `top` |
| `iped_chat_conversation` | Uma conversa: volume, período, enviadas e recebidas; com `start`/`end`, a janela separada por tipo | `source_id*`, `number*`, `granularity`, `start`, `end` |
| `iped_chat_search` | Um termo no texto das mensagens, nas transcrições de áudio e no texto dos anexos, agrupado por conversa | `source_id*`, `term*`, `top`, `per_chat` |
| `iped_chat_export` | Grava a conversa em JSON (data, direção, autor, texto, transcrição, anexos) | `source_id*`, `number*`, `start`, `end`, `limit` |
| `iped_chat_photo` | Salva a foto de perfil de um número, se o caso tiver | `source_id*`, `number*` |

A referência dos campos de mensagem fica no recurso MCP `iped://referencia/mensagens` (não ocupa contexto até ser lida).

#### Marcadores (bookmarks)

Com o prefixo da IA configurado (por exemplo `[IA]`), todo marcador criado ganha o prefixo e **só os marcadores da IA aceitam escrita**; os do perito ficam só para leitura.

| Ferramenta | O que faz | Parâmetros |
|---|---|---|
| `iped_bookmarks_list` | Marcadores com a quantidade de itens e se são da IA | `source_id*` |
| `iped_bookmark_items` | Itens de um marcador, paginado; `details=true` traz nome, caminho, tipo e data | `source_id*`, `name*`, `limit`, `offset`, `details` |
| `iped_bookmark_create` | Cria um marcador da IA, já com itens por ids, por busca (`query`) ou por arquivo txt (id ou MD5 por linha) | `source_id*`, `name*`, `doc_ids`, `query`, `limit`, `ids_file` |
| `iped_bookmark_add` | Acrescenta itens a um marcador da IA (ids, busca ou arquivo) | `source_id*`, `name*`, `doc_ids`, `query`, `limit`, `ids_file` |
| `iped_bookmark_export` | Salva os arquivos (`kind=files`) ou as propriedades em JSON (`kind=info`), com manifesto SHA-256 | `source_id*`, `name*`, `kind` |

#### Marcadores: alteração (desligadas por padrão)

| Ferramenta | O que faz | Parâmetros |
|---|---|---|
| `iped_bookmark_remove` | Tira itens de um marcador da IA (ids ou arquivo) | `source_id*`, `name*`, `doc_ids`, `ids_file` |
| `iped_bookmark_rename` | Renomeia um marcador da IA | `source_id*`, `name*`, `new_name*` |
| `iped_bookmark_delete` | Apaga um marcador da IA (não os itens indexados) | `source_id*`, `name*` |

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
- **Ferramentas destrutivas desligadas por padrão**: `bookmark_remove`, `bookmark_rename` e `bookmark_delete`. Criar e acrescentar continuam. O servidor (`python main.py`) só as liga com `IPED_MCP_ALLOW_DESTRUCTIVE=1`; **o launcher e a janela do programa as mantêm sempre desligadas** (remover marcadores se faz no próprio IPED).
- **Auditoria em cadeia de hash** (`audit/iped-mcp-audit.jsonl`): uma linha por chamada (ferramenta, argumentos, ok/erro, duração), **sem o conteúdo devolvido**. Confira com `python -m iped_mcp.security` ou `iped-ia-mcp.exe --modo verificar`.
- **Use modelo local.** O MCP é um protocolo aberto: quem ligar este servidor a um modelo em nuvem (por exemplo, por outro cliente MCP) **envia o conteúdo dos itens ao provedor**. O projeto foi pensado para uso local e **não recomenda isso com dados sensíveis**.

### Vários servidores IPED (multi-endpoint)

O MCP junta **N Web APIs do IPED** e as mostra ao modelo como um único conjunto de fontes: o modelo só vê `source_id`, nunca o servidor.

```
# vários servidores (nomes únicos):
IPED_ENDPOINTS=ep1=http://127.0.0.1:1234,ep2=http://127.0.0.1:1235

# ou um único:
IPED_URL=http://127.0.0.1:1234
```

- `IPED_ENDPOINTS` e `IPED_URL` juntas → erro ao iniciar. Sem nenhuma, usa `http://127.0.0.1:1234`.
- Ao iniciar e em `list_sources`, o MCP consulta `/sources` de todos os servidores em paralelo. **Id de fonte repetido entre servidores → erro** (o id precisa ser único).
- Servidor fora do ar → aviso, e as fontes dele somem até ele voltar. Uma fonte que aparece depois (o caso subiu mais tarde) é achada sozinha na primeira vez que for pedida.
- **Marcadores são por servidor** (é assim na Web API do IPED): toda ferramenta de marcador recebe `source_id` e age só no servidor daquela fonte.
- Falha de rede e respostas 502/503/504 são repetidas até 3 vezes; consulta recusada (HTTP 500 na busca) volta na hora com uma mensagem que diz o que corrigir.

### Subir as Web APIs do IPED (launcher)

A janela do programa já faz isto. Para usar à mão:

```bash
python -m iped_mcp.launch_webapi --root "C:\IPED" --sources multicases.json
```

- `multicases.json` é uma lista `[{"id": "caso1", "path": "C:\\Casos\\caso1"}]` (veja `multicases.json.exemplo`).
- Para cada caso o lançador sobe um `java -jar lib/iped-webapi.jar` em uma porta livre a partir de `--start-port` (1234), **escutando só em 127.0.0.1** (a Web API do IPED não tem senha; `--host` muda isso) e **espera a rota `/sources` responder** antes de dizer que está pronto.
- Quando todas respondem, imprime uma linha `IPED-WEBAPI {"source": ..., "url": ..., "pid": ...}` por caso e `IPED-WEBAPI-PRONTO`. Se uma Web API cai depois, aparece `IPED-WEBAPI-CAIU`.
- Ctrl+C, fechar a janela ou sinal de término encerram todas. No Windows os processos Java ficam num Job Object e morrem junto com o lançador, mesmo numa queda abrupta.
- Opções: `--ready-timeout` (segundos de espera, padrão 240) e `--java-opt` (repita para passar opções ao Java, ex.: `--java-opt=-Xmx8g`).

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

- `main.py` — atalho para `iped_mcp.server` (`uv run main.py`)
- `src/iped_mcp/server.py` — monta o servidor MCP: ferramentas, prompt `analista_forense`, token, auditoria e política das ferramentas destrutivas
- `src/iped_mcp/webapi/` — acesso às Web APIs do IPED: cliente assíncrono (`http.py`), registro de fontes de vários servidores (`registry.py`), cache de texto e erros com mensagem pronta
- `src/iped_mcp/tools/` — ferramentas por assunto: `general.py`, `patterns.py` (Regex), `ufed.py`, `messages.py`, `bookmarks.py`; `context.py` tem o que elas compartilham
- `src/iped_mcp/launch_webapi.py` — sobe uma Web API do IPED por caso
- `src/iped_mcp/textmatch.py` e `terms.py` — trechos em volta dos termos e consultas tolerantes a acento
- `tests/` — testes sem Java nem IPED: `tests/fake_iped.py` imita a Web API em memória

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

- **Origem**: o projeto começou como fork de [`caiocfcs/iped-mcp`](https://github.com/caiocfcs/iped-mcp), de Caio, que teve a ideia de expor a Web API do IPED a modelos de linguagem por MCP. As versões até a 1.4.3 usavam o servidor e as ferramentas dele, com o chat, o motor de IA local, a segurança e a janela acrescentados aqui.
- **2.0.0, nova geração**: o programa foi completamente reescrito e redesenhado, ainda em Python: servidor e ferramentas novos, acesso assíncrono à Web API, contexto com cache e um lançador novo das Web APIs. A partir da 2.0.0 todo o código foi escrito do zero: nenhum arquivo de código do projeto original permanece. Detalhes no [CHANGELOG](CHANGELOG.md).
- **Versões**: a janela da 0.6.x continua na release `v0.6.0` e na branch `estavel-v0.6`. Em 1.0 veio o assistente em etapas; em 1.1 o programa passou a rodar sem janela de terminal; em 1.3 o motor ficou só no Ollama com instalação automática; em **1.4** o **Strata** virou o motor prioritário, com o Ollama como alternativa. Cada versão tem notas na aba Releases.

## Colabore: testadores, colaboradores e quem quer melhorar a ferramenta

Este projeto é feito para quem trabalha com perícia e análise de dados no IPED, e melhora com o uso real. Se você quer ajudar, qualquer contribuição vale:

- **Testar** em outros computadores e placas (4, 8, 12, 16 GB ou mais) e contar quanto de velocidade, memória e contexto funcionou. Os números medidos por vocês substituem as simulações dos guias.
- **Comparar** Strata e Ollama, e os modelos recomendados, com **dados fictícios ou de treinamento**. Não use a ferramenta em investigações reais: ela é experimental e ainda não foi validada para esse uso.
- **Relatar problemas** e sugerir melhorias abrindo uma [issue](../../issues), dizendo a versão do programa, o motor usado e o que aconteceu.
- **Contribuir com código ou documentação** por pull request; o [guia para leigos](docs/GUIA-IA.md) e a seção Desenvolvimento acima mostram como rodar os testes.

Nunca publique dados de casos, nomes de investigados nem trechos de provas em issues ou pull requests.

## Licença

Copyright (C) 2026 paulo-pvbn.

O projeto está sob a [GNU General Public License versão 3](LICENSE) (GPL-3.0), a mesma licença do IPED. Você pode usar, estudar, modificar e redistribuir o programa; quem distribuir uma versão modificada precisa mantê-la aberta sob a mesma licença. O programa é oferecido sem garantia. As versões até a 1.4.3 seguem com o aviso de licença com que foram publicadas.
