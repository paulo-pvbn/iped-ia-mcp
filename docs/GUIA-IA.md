# Guia da IA: Strata ou Ollama, modelo, memória e ajustes

Este guia é para quem **não é da área de informática**. Em poucas páginas você escolhe o motor de IA, o modelo e confere se o seu computador aguenta. Tudo roda **neste computador**: nenhum caso, pergunta ou resposta sai dele.

*Fase de testes: cada placa de vídeo se comporta de um jeito (contexto, memória, eficiência da GPU), então ajustes de parâmetros podem ser necessários na sua. Veja "Se o Strata estiver lento" e "Parâmetros do modelo".*

## Neste guia

[1. O que é cada coisa](#1-o-que-é-cada-coisa) · [2. Qual motor usar](#2-qual-motor-usar) · [Instalar Strata e Ollama](#instalar-o-strata-e-o-ollama-passo-a-passo) · [3. Usando o Strata](#3-usando-o-strata) · [4. Usando o Ollama](#4-usando-o-ollama) · [5. Memória](#5-quanto-de-memória-eu-preciso) · [6. Contexto](#6-contexto-quanto-configurar) · [7. Parâmetros](#7-parâmetros-do-modelo-temperatura-top-k-e-top-p) · [8. Se algo der errado](#8-se-algo-der-errado) ([Strata lento](#se-o-strata-estiver-lento), [Perguntas frequentes](#perguntas-frequentes)) · [9. Privacidade](#9-privacidade) · [10. Não validado](#10-o-que-ainda-não-foi-validado) · [11. Ajudar](#11-quero-ajudar-a-testar-e-melhorar) · [Voltar ao README](../README.md)

## 1. O que é cada coisa

- **IPED**: o programa que processa e indexa o caso ([código](https://github.com/sepinf-inc/IPED) e [manual](https://github.com/sepinf-inc/IPED/wiki)). Este projeto só conversa com o que o IPED já indexou; transcrição de áudio, reconhecimento facial, categorias e marcadores são recursos do próprio IPED (veja a seção "O IPED e seus recursos" do README).
- **Motor de IA**: o programa que "roda" o modelo. Aqui há dois: **Strata** (prioritário) e **Ollama** (alternativa).
- **Modelo**: o "cérebro" que responde. Modelos maiores raciocinam melhor, mas pedem mais memória e demoram mais.
- **Contexto (em tokens)**: o tamanho da "memória de curto prazo" da conversa. Um token é um pedaço de palavra; 1.000 tokens são cerca de 700 palavras. Pergunta, instruções, resultados das buscas no IPED e resposta ocupam esse espaço. **Se o contexto for pequeno, a IA esquece o começo da conversa** ou o motor recusa o pedido.
- **VRAM**: a memória da placa de vídeo. **RAM**: a memória do computador. Quanto mais memória, maior o modelo que cabe.

## 2. Qual motor usar

| | **Strata** (prioritário) | **Ollama** (alternativa) |
|---|---|---|
| Para quem | **Todos os tamanhos de computador, inclusive os de pouca memória.** Segundo a página do Strata, os pacotes do `Qwen4-35B-A3B` começam numa placa de 6 GB e o `Inkling 2 Mini` começa numa de 4 GB; quanto mais memória, mais rápido | Quando o Strata não roda no seu computador (veja "Placas aceitas" abaixo) ou não instalou, e quem quer um caminho que o programa tenta fazer sozinho |
| Instalação | Você instala o Strata ([github.com/Niko1221/Strata](https://github.com/Niko1221/Strata)). **Este programa não instala o Strata.** Passo a passo [abaixo](#instalar-o-strata-e-o-ollama-passo-a-passo) | O programa **tenta** instalar sozinho o Ollama e baixar o modelo, **mas isso nem sempre funciona** e pode exigir instalação manual (passo a passo abaixo) |
| Modelo | Você escolhe e carrega no Strata; a tela dele mostra quanta memória cada versão pede | Quatro modelos prontos; o programa sugere o que cabe na sua placa |
| Quando falta memória | Recusa o pedido grande demais (o programa refaz com menos texto) | Divide o modelo entre placa e RAM, e fica mais lento |

**Placas aceitas pelo Strata** (segundo a página dele): NVIDIA RTX 20, 30, 40 e 50; AMD RX 6800/6900 (experimental), RX 7700 a 7900, RX 9060/9070 e AI PRO R9700. Se a sua placa não está na lista (por exemplo, uma GTX antiga, ou só processador), use o Ollama.

**Na dúvida, deixe em "Automático"** (já vem assim): se o Strata estiver aberto com um modelo carregado, ele é usado; se não, o programa usa o Ollama.

Você escolhe o motor na etapa **IA** do programa, no campo **Motor de IA**:

- **Automático**: Strata se ele responder, senão Ollama.
- **Somente Strata**: se o Strata não responder, o chat não abre e a mensagem diz o que fazer.
- **Somente Ollama**: ignora o Strata, mesmo aberto.

O programa também tem a janela **IA → Motores de IA (Strata e Ollama)**, com um cartão para cada motor mostrando o estado dele (se está respondendo e qual modelo), o botão **Verificar de novo** e a escolha de qual usar.

## Instalar o Strata e o Ollama (passo a passo)

Você precisa de **um** dos dois; se quiser os dois, instale ambos. Precisa de internet só para baixar.

### Strata (recomendado)

Site e instalador: [github.com/Niko1221/Strata](https://github.com/Niko1221/Strata). O chat é o [Open WebUI](https://github.com/open-webui/open-webui), que o programa configura sozinho.

1. Abra [github.com/Niko1221/Strata](https://github.com/Niko1221/Strata) e baixe o instalador do Windows (link "Download Strata for Windows, Linux or Mac"; o arquivo se chama `Strata-<versão>-windows-x64-setup.exe`).
2. Dê dois cliques no instalador. Na primeira vez que o Strata abre, ele **baixa o motor para a sua placa de vídeo** (leva alguns minutos).
3. Na tela **Modelos**, escolha o modelo (recomendado: `Qwen4-35B-A3B`), a versão e o **Contexto da conversa** (64K no mínimo; 128K se couber). A tela mostra quanta memória a versão pede e quanto o seu computador tem livre.
4. Clique em **Carregar modelo** e espere ficar pronto (o modelo é baixado na primeira vez; são vários GB).
5. Abra este programa e use **Automático** (ou **Somente Strata**): ele acha o Strata sozinho.

Se o Windows ou o antivírus bloquear o Strata (o programa não é assinado digitalmente), libere-o. Se ele não abrir, rode `strata doctor --live` no terminal para ver o motivo. Há também instalação e uso pelo terminal (`strata launch`); veja a página do Strata.

### Ollama (alternativa)

**O programa tenta instalar o Ollama sozinho** (primeiro pelo winget, depois pelo instalador oficial) e baixar o modelo. **Isso nem sempre funciona**: rede com proxy (erro 407), antivírus, winget ausente ou falta de permissão podem impedir. Nesse caso, faça à mão (uns 3 minutos):

1. Abra [ollama.com/download/windows](https://ollama.com/download/windows) e baixe o `OllamaSetup.exe` (em rede com proxy, baixe pelo navegador, que já está autenticado).
2. Dê dois cliques e clique em **Install** (não precisa mudar nada).
3. Abra o Ollama pelo menu Iniciar. Um ícone de lhama aparece perto do relógio.
4. Baixe um modelo: abra o **Prompt de Comando** e digite `ollama pull qwen3:8b` (troque pelo modelo da sua placa, tabela da seção 4). Se a internet cair, repita o comando: ele continua de onde parou.
5. No programa, clique em **Verificar de novo**.

## 3. Usando o Strata

1. Instale o Strata e abra o aplicativo (ou rode `strata launch` no terminal).
2. Na tela **Modelos**, escolha o modelo, a versão e o **Contexto da conversa**, e clique em **Carregar modelo** (veja a imagem abaixo).
3. Espere aparecer que o modelo está pronto. Depois abra este programa: ele acha o Strata sozinho e mostra o nome do modelo na etapa **IA**.

![Tela Modelos do Strata: modelo Qwen4-35B-A3B, versão Compact, contexto 64K](img/strata-modelos.png)

*Tela Modelos do Strata. Nesta imagem: modelo **Qwen4-35B-A3B**, versão **Compact** (o Strata avisa "Precisa de 31 GB de memória"), contexto **64K**, previsão **Automático** e **Ler imagens** ligado.*

**O que cada campo significa**

- **Modelo e Versão**: o Strata mostra quanta memória a versão pede ("Precisa de 31 GB de memória"). Compare com o quadro "Este computador" que fica ao lado, na mesma tela dele.
- **Contexto da conversa**: use **64K** como mínimo para investigar e **128K** se a memória permitir. "64K" quer dizer cerca de 64 mil tokens.
- **Previsão**: deixe em **Automático (recomendado)**.
- **Uso do computador**: "Deixar espaço para o meu trabalho" mantém o computador utilizável. "Desempenho máximo" é mais rápido, mas o resto do computador pode ficar lento.
- **Ler imagens**: deixa o modelo ler imagens, se a versão tiver essa capacidade. Para o IPED com ferramentas de texto, não precisa mexer.

**Modelo recomendado (Strata):** `Qwen4-35B-A3B`, versão **Compact**. Foi o modelo testado com este programa: executou as ferramentas do IPED pelo chat, com contexto de 128K, num computador com placa de 16 GB de VRAM e 64 GB de RAM. **Se o seu computador tiver menos memória que isso, escolha uma versão menor no próprio Strata** (a tela dele mostra quanto cada uma pede); o Ollama fica para quando a placa não é aceita pelo Strata. Não testamos outras máquinas.

> Dica: se o Strata carregou o modelo mas este programa não o achou, abra a janela **Motores de IA** e clique em **Verificar de novo**. O programa procura o Strata em `http://127.0.0.1:8080` (terminal) e `http://127.0.0.1:47831` (aplicativo de janela).

## 4. Usando o Ollama

Na etapa **Assistente de IA**, escolha um dos modelos prontos e clique em **Baixar e usar**. O programa **tenta** instalar o Ollama (se faltar), baixa o modelo (só na primeira vez, são alguns GB) e já o seleciona. **Se a instalação automática falhar, siga o passo a passo manual acima.**

| Modelo pronto | Nome no Ollama | Tamanho do download | Indicado para |
|---|---|---|---|
| Leve | `qwen3:4b` | ≈ 2,5 GB | Placa com menos de 6 GB de VRAM, ou só processador. Rápido, análise mais simples |
| Equilibrado | `qwen3:8b` | ≈ 5,2 GB | Placas de 6 a 11 GB. Melhor equilíbrio entre velocidade e qualidade |
| Potente | `qwen3:14b` | ≈ 9,3 GB | Placas de 12 GB ou mais. Raciocina melhor com muitos itens |
| Máximo | `qwen3:30b` | ≈ 19 GB | Placas de 20 GB ou mais (ou muita RAM). Mais lento, mais capaz |

A tela **Dependências** já sugere o modelo certo para a memória da sua placa. Com uma placa de 8 GB, o recomendado é o **Equilibrado**.

Se o programa não conseguir instalar sozinho, ele abre um passo a passo manual. Em rede com proxy que pede login (erro 407), baixe o `OllamaSetup.exe` pelo navegador, que já está autenticado.

## 5. Quanto de memória eu preciso?

Regra prática: **o modelo mais o contexto precisam caber na memória**. Contexto maior consome mais memória e deixa a primeira resposta mais lenta.

- **Qualquer tamanho de placa aceita pelo Strata (recomendado):** use o Strata. Segundo a página dele, os pacotes do `Qwen4-35B-A3B` começam numa placa de 6 GB e o `Inkling 2 Mini` numa de 4 GB. Lembre que **o modelo usa placa + RAM**: a tela do Strata mostra quanto cada versão pede (no nosso teste, o Compact do `Qwen4-35B-A3B` pediu 31 GB de memória). Quanto mais memória, mais rápido.
- **Placa que o Strata não aceita, só processador, ou Strata que não instalou:** Ollama. Menos de 6 GB: `qwen3:4b` (Leve). De 6 a 11 GB: `qwen3:8b` (Equilibrado). De 12 GB em diante: `qwen3:14b` (Potente).
- **16 GB de VRAM e 64 GB de RAM** (configuração em que o Strata foi testado): Strata com `Qwen4-35B-A3B` Compact.

Para ver o que o seu computador tem e o que cabe, use o menu **IA → Desempenho e contexto**. Ele mostra a memória, estima o que cabe e recomenda modelo e contexto.

### Simulação rápida: o que esperar por tamanho de placa

> **É uma simulação, não uma medição.** Os valores são estimativas por faixas, feitas a partir do comportamento típico de modelos desse porte; a sua máquina pode ficar acima ou abaixo. **A única medida real aqui** é a do Strata: cerca de 24,5 tokens por segundo de escrita com o `Qwen4-35B-A3B` Compact numa máquina de 16 GB de VRAM e 64 GB de RAM. **Não medimos o Strata em placas de 4 e 8 GB, e não comparamos a velocidade dele com a do Ollama.** Para números da sua máquina, use **IA → Desempenho e contexto** e o indicador de velocidade (tok/s) do chat.

| Placa de vídeo | **Strata** (recomendado) | **Ollama** (alternativa), estimativa |
|---|---|---|
| **4 GB** | Começa com modelos pequenos como o `Inkling 2 Mini` (página do Strata); velocidade **não medida** | `qwen3:4b`, contexto 8K a 16K, escrita 15 a 30 tok/s, leitura 200 a 500 tok/s, análise ≈ 2 a 5 min |
| **8 GB** | `Qwen4-35B-A3B` começa em 6 GB (página do Strata), somando placa + RAM; velocidade **não medida** | `qwen3:8b`, contexto até 32K, escrita 25 a 45 tok/s, leitura 500 a 1.200 tok/s, análise ≈ 1 a 2,5 min |
| **16 GB** | O mesmo, mais rápido com mais memória; velocidade **não medida** | `qwen3:14b`, contexto 64K a 128K, escrita 20 a 40 tok/s, leitura 600 a 1.500 tok/s, análise ≈ 1 a 2,5 min |
| **16 GB + 64 GB de RAM** | `Qwen4-35B-A3B` Compact, contexto 64K a 128K, escrita **≈ 24 tok/s (medido)**, leitura não medida | (não aplicável) |

\* *Uma análise típica = a IA lê cerca de **40 mil tokens** (resultados de várias buscas no IPED, ou uns 30 mil palavras) e escreve cerca de **1.500 tokens** (uma resposta de uma página). O tempo é leitura + escrita. Perguntas curtas levam bem menos; investigações com muitas buscas, mais.*

Dicas: com pouca memória, **menos ferramentas ligadas** e **contexto menor** deixam tudo mais rápido; modelo grande demais para a placa vai para a RAM e fica muito mais lento.

## 6. Contexto: quanto configurar

- **Strata:** escolha na tela Modelos, **64K** no mínimo e **128K** se couber. O Strata **recusa** pedidos maiores que o contexto escolhido. O programa percebe a recusa e refaz o pedido com menos texto antigo, então a conversa continua.
- **Ollama:** o programa configura o "Analista IPED" com contexto de 131.072 tokens (128K). Em placas de 8 GB a parte que não cabe na placa vai para a RAM: perguntas curtas seguem rápidas, mas encher a janela deixa a leitura inicial lenta. O botão **Aplicar ajustes no Ollama** (em **IA → Desempenho e contexto**) grava as variáveis recomendadas (cache de contexto `q8_0`, atenção flash, um modelo por vez) e reinicia o Ollama.

Em ambos, o programa corta os resultados de busca mais antigos antes de estourar o contexto, para não perder a sua pergunta nem as instruções.

## 7. Parâmetros do modelo: temperatura, top K e top P

O "Analista IPED" já vem com os parâmetros ajustados. Você **não precisa mexer** neles:

| Parâmetro | Valor | Para que serve |
|---|---|---|
| **Temperatura** | 0,6 | Quanto o modelo "arrisca" ao escolher cada palavra. Baixa = escolhas mais previsíveis; alta = mais variadas |
| **Top K** | 20 | Só os 20 candidatos mais prováveis de cada palavra podem ser escolhidos |
| **Top P** | 0,95 | Entre eles, só os que somam 95% da probabilidade |
| Penalidade de repetição | desligada | Não usamos por padrão |

### Onde mudar a temperatura, o top P, o top K e os outros

Os valores ficam no Open WebUI (o chat), não no Strata nem no Ollama: o chat envia os valores em cada pedido ao motor, e o Strata os respeita (a página dele lista temperatura, top P, top K, mín. P, semente e penalidades). Há três lugares, do mais permanente ao mais pontual. Os nomes dos menus abaixo seguem a [documentação do Open WebUI](https://docs.openwebui.com/features/chat-conversations/chat-features/chat-params); versões diferentes podem trocar de lugar ou de nome.

1. **No modelo "Analista IPED" (vale para todos os chats que usam esse modelo).**
   1. No Open WebUI, abra **Workspace → Models** (Espaço de trabalho → Modelos).
   2. Clique no modelo **Analista IPED** (ou nos três pontinhos → **Edit**).
   3. Clique na linha **Advanced Params** (ela mostra quantos parâmetros foram alterados).
   4. Mude **Temperature**, **Top P**, **Top K** e o que mais precisar. Para um parâmetro que não aparece na lista, use **Add Custom Parameter** (por exemplo, `presence_penalty`, ou `reasoning_effort` com o valor `low`, se o seu motor aceitar; não testamos).
   5. Clique em **Save & Update**.
   Observação: **reabrir o programa recria esse modelo com os valores padrão (0,6, 0,95 e 20)**; se quiser manter os seus, use o lugar 2 ou 3.
2. **Na sua conta (vale para todos os seus chats).** Clique no seu nome → **Settings** → **General** → **Advanced Parameters**. O valor da conta vence o do modelo.
3. **Só neste chat.** No chat, clique no ícone de controles ao lado do campo de mensagem (**Controls** / controles do chat), expanda **Advanced Params** e ajuste. Vale só para essa conversa e vence os outros dois. Esse menu pode exigir permissão de administrador; o programa abre o Open WebUI sem login, no seu computador.

A ordem de prioridade, da maior para a menor, é: controles do próprio modelo, valor do chat, valor da conta, valor do modelo no Workspace.

**Como testar uma mudança:** altere um parâmetro por vez, repita a mesma pergunta num caso de treino e compare as respostas. Se a IA ficar repetitiva, suba um pouco a temperatura (0,6 → 0,7); se ficar dispersa ou inventar, baixe (0,6 → 0,5). A seção a seguir explica as razões. Em placas diferentes o resultado muda, e contar o que funcionou ajuda o projeto (seção 11).

### Por que 0,6 e não um valor baixo (0,1 a 0,3)

A dúvida é natural: pesquisa forense pede exatidão, então "quanto mais frio, melhor"? **As pesquisas não sustentam isso**, e foi por isso que o valor mudou de 0,3 (v1.4.2) para 0,6:

- **A temperatura entre 0 e 1 quase não muda o acerto.** [Renze e Guven (2024)](https://arxiv.org/pdf/2402.05201v1) testaram GPT-3.5, GPT-4 e Llama 2 em 10 conjuntos de questões, de 0,0 a 1,0 em passos de 0,1, e **não acharam efeito estatisticamente significativo** (p entre 0,406 e 1,000). O desempenho só desabou acima de 1,2 (no GPT-3.5). Limites: questões de múltipla escolha, poucos modelos, prompts de uma interação só.
- **Temperatura 0 aumenta o risco de loop.** Um estudo com 35 modelos abertos em perguntas sobre documentos longos (32K a 200K de contexto), [arXiv 2603.08274](https://arxiv.org/pdf/2603.08274v1), achou que temperatura 0 foi a melhor em acerto em 60% dos casos, **mas com diferença mediana de só ≈ 2 pontos**, e **gerou mais loops infinitos: até 48 vezes mais que a temperatura 1,0** (num modelo de 8B a 128K, 14% dos casos com 0,0 contra 2% com 1,0). O autor sugere **0,4 ou 0,7** como equilíbrio. Limites: só inglês, só modelos abertos, não testou 0,1 e 0,2, e não foi replicado de forma independente.
- **O fabricante recomenda 0,6.** A página do Qwen3 recomenda, no modo com raciocínio, temperatura 0,6, top P 0,95 e top K 20, e diz: *"DO NOT use greedy decoding, as it can lead to performance degradation and endless repetitions"* (decodificação gulosa = sempre o mais provável, o equivalente a temperatura 0). **Esses valores são do Qwen3**; para o Qwen4 e outros modelos, confira a página de cada um. A mesma página também recomenda, para modelos quantizados, `presence_penalty` 1,5 contra repetição; **não ligamos isso** porque não testamos o efeito sobre a cópia de números, nomes e hashes exatos.
- **Fidelidade vem de outras coisas.** O que mantém a resposta fiel ao material é o prompt do analista (relatar só o que foi executado) e o fato de os dados virem das ferramentas do IPED, não de temperatura baixa. Um modelo "engessado" também tende a repetir a mesma busca em vez de tentar outros termos, o que prejudica uma investigação.

### Simulação do efeito (não é medição)

O script `scripts/simular_parametros.py` calcula, com uma distribuição **ilustrativa** de candidatos (um modelo real tem milhares, com outras proporções), o que cada combinação faz num ponto de escolha incerto. Rode `python scripts/simular_parametros.py` para repetir.

| Configuração | Candidatos que ainda podem ser escolhidos | Duas execuções fazem a mesma escolha | Sai algum candidato improvável em 100 escolhas |
|---|---|---|---|
| Criativo (temp 1,0, top P 1,0, sem top K) | 32 | 5,8% | 100% |
| **Atual** (temp 0,6, top P 0,95, top K 20) | 20 | 15,9% | 100% |
| v1.4.2 (temp 0,3, top P 0,8, top K 20) | 2 | 60,7% | 0,0% |
| v1.4.1 e antes (temp 0,5, top P 0,6) | 3 | 42,3% | 0,0% |
| Rígido (temp 0,1, top P 0,5, top K 10) | 1 | 100% | 0,0% |

*Improvável* = candidato com menos de 5% no modelo puro.

**Como ler, com honestidade:** nesta simulação, valores baixos eliminam os candidatos improváveis e deixam as respostas mais repetíveis; valores altos deixam sair alternativas. **A simulação usa uma distribuição muito mais "aberta" do que a de um modelo real, que na maioria das palavras tem um candidato quase certo; por isso ela exagera o efeito, e não modela o risco de loop**, que é o que pesa contra valores muito baixos. Ela serve para ver o sentido do efeito, não para escolher o valor. A escolha de 0,6 vem das pesquisas acima e do fabricante, e **ainda não foi comparada com outros valores em testes reais com o seu modelo**. Se as respostas ficarem soltas demais ou repetitivas, a faixa razoável é de 0,4 a 0,7.

### Subagentes (opcional, experimental)

O Open WebUI tem a ferramenta `delegate_task`, que deixa o Analista IPED entregar uma tarefa a um subagente (por exemplo, "revise estes 30 itens") e receber só o resumo, sem encher a conversa principal. Vem **desligada**. Para ligar, abra o programa por linha de comando com `--subagentes` (ou grave `"subagentes": true` na configuração).

O que o programa faz quando ligado: ativa os subagentes no Open WebUI com **1 por vez** (numa placa só, subagentes simultâneos fazem o Strata perder o cache a cada troca; é uma simulação de tempo, não medição, e dá para aumentar com `--subagentes-simultaneos 2`, ou `"subagentes_simultaneos": 2` na configuração, para comparar os tempos) e libera no "Analista IPED" só a ferramenta de delegar; as outras ferramentas internas do Open WebUI continuam desligadas.

Limites a conhecer:
- Só subagentes em **primeiro plano** enxergam as ferramentas do IPED; os de segundo plano não, por isso ficam desligados.
- Exige chamada de função nativa (o preset já usa) e um modelo capaz de seguir a instrução de delegar.
- A conversa dos subagentes fica guardada pelo Open WebUI, fora do registro de auditoria deste programa.
- [não testado] Escrito a partir da leitura do código e da documentação do Open WebUI; ainda não foi validado em uma instalação real com o Strata. Se testar, conte em uma issue.

## 8. Se algo der errado

| Sintoma | O que fazer |
|---|---|
| "Somente Strata" e o chat não abre | Abra o Strata, carregue um modelo e clique em **Verificar de novo** |
| O programa usa o Ollama, mas eu queria o Strata | Confirme que o modelo está **carregado** no Strata (não só baixado). Depois escolha **Somente Strata** |
| A IA para no meio da investigação | O contexto pode estar pequeno. No Strata, escolha 128K; no Ollama, use um modelo menor ou o botão **Aplicar ajustes** |
| Resposta lenta | Veja [Se o Strata estiver lento](#se-o-strata-estiver-lento). Se for falta de memória, use uma versão menor (Strata) ou o modelo **Equilibrado**/**Leve** (Ollama) |
| O Windows ou o antivírus bloqueia o Strata | Libere o programa. Se continuar, rode `strata doctor --live` e veja a mensagem |

### Se o Strata estiver lento

Antes de mudar o modelo, confira o que costuma roubar a memória da placa. São **hipóteses de causa**, da mais provável para a menos; não medimos o efeito de cada uma na nossa máquina (o único número medido é ≈ 24,5 tok/s, no Qwen4-35B-A3B Compact, placa de 16 GB e 64 GB de RAM), e a velocidade varia muito de placa para placa.

1. **Feche o Ollama** (ícone da bandeja, "Quit") e programas pesados. Um modelo carregado no Ollama segura memória da placa por minutos. No terminal, `nvidia-smi` mostra quem está usando a placa: só o Strata deveria ocupar gigabytes.
2. **Impeça o Windows de "emprestar" a RAM como se fosse memória de vídeo** (fica lento sem dar erro). No Painel de Controle da NVIDIA: Gerenciar configurações 3D → Configurações de programa → `strata.exe` → **CUDA - Sysmem Fallback Policy: Prefer No Sysmem Fallback**. Se o log de início do Strata mostrar `LOW` na linha de memória livre da placa, é esse o caso.
3. **Deixe a previsão (Drafting/MTP) ligada** e o cache de experts em automático (o padrão).
4. **Guarde os modelos em SSD**, não em HD, e ligue o XMP/EXPO da memória RAM na BIOS.
5. Se a placa-mãe tiver vídeo integrado, ligue o monitor nela para liberar memória da placa.

Em placas diferentes o equilíbrio entre **tamanho do contexto, versão do modelo e velocidade** muda: o programa está em fase de testes e pode ser preciso ajustar esses parâmetros para a sua placa. Conte o resultado em uma issue (seção 11).

### Perguntas frequentes

Respostas curtas, com o ajuste principal de cada caso. **[testado]** = aconteceu nos nossos testes e o programa já trata ou corrigiu. **[estimativa]** = vem da recomendação do fabricante do modelo e de estudos publicados, e ainda não foi confirmado nos nossos testes. Mude **um ajuste por vez** (onde: seção 7, "Onde mudar a temperatura...").

**1. A IA entra em loop (repete a mesma frase ou a mesma busca).** [estimativa]
Causas conhecidas e o que fazer, nesta ordem:
- *Temperatura baixa demais* (perto de 0 a 0,3): é a causa mais citada. Use 0,6 (o padrão) ou suba até 0,7.
- *Contexto cheio ou perto do limite:* comece uma **nova conversa** e confira a janela (128K no Strata). Conversas muito longas pioram o loop.
- *Contexto pequeno demais:* a IA esquece o que já fez e repete. Aumente o contexto no Strata (64K no mínimo, 128K se couber).
- *Repetição de busca:* peça "use outro conjunto de termos" ou "resuma o que já encontrou e siga adiante".
- Só se continuar: adicione uma penalidade de repetição leve (parâmetro `presence_penalty`, com o menu "Add Custom Parameter"). Não testamos o efeito; uma penalidade alta pode atrapalhar a cópia exata de números, nomes e hashes.

**2. A IA fica "pensando" sem fim e não responde.** [estimativa]
- Aguarde um pouco: modelos com raciocínio escrevem bastante antes da resposta, e em conversa longa o primeiro texto demora (a leitura dos resultados é mais lenta que a escrita).
- Se passar de alguns minutos, clique em parar e reenvie pedindo uma resposta curta e objetiva.
- Reduza o raciocínio: em **Advanced Params** do modelo, adicione o parâmetro `reasoning_effort` com o valor `low` (se o motor aceitar). O raciocínio curto pode piorar a qualidade da análise; não testamos.
- Confira se não é loop (pergunta 1) e se a janela não estourou (pergunta 5).

**3. A IA responde muito rápido, mas de forma rasa ou simplificada.** [estimativa]
- Peça explicitamente: "pesquise no caso antes de responder e cite os arquivos e trechos".
- Confira se as **ferramentas do IPED estão ligadas** no modelo Analista IPED (menu **IA → Ferramentas da IA**). Sem ferramentas, a IA responde de memória, não do caso.
- Se você baixou o raciocínio (pergunta 2), volte ao padrão.
- Um modelo muito pequeno (versão leve) raciocina menos. Se a placa permitir, use uma versão maior no Strata.

**4. O Strata está lento.** Veja "Se o Strata estiver lento", acima. O único número que medimos foi ≈ 24,5 tok/s, e isso varia por placa. [testado]

**5. "request exceeds the context window" ou a IA para no meio.** [testado]
- O Strata recusa pedidos maiores que o contexto escolhido. A guarda de contexto percebe a recusa e refaz o pedido com menos texto antigo; não precisa fazer nada.
- Se acontecer sempre, o contexto está pequeno: carregue o modelo com 128K e comece uma nova conversa.

**6. A guarda encurtou resultados antigos. Perdi informação?** [testado]
- Quando a conversa passa da janela, a guarda corta primeiro os **resultados de ferramentas mais antigos** e mantém sempre o prompt e a sua pergunta. Se a resposta depender de algo antigo, peça de novo a busca ou comece uma nova conversa com um resumo.
- A linha `[contexto] ... cabe` no log mostra quanto da janela está em uso.

**7. A IA chama uma ferramenta e dá erro (argumentos cortados ou HTTP 500).** [testado]
- Argumentos de ferramenta cortados no meio são consertados pela guarda.
- Campos com `:` no nome (por exemplo `audio:transcription`) davam HTTP 500; o programa já escapa os `:` nas buscas (versão 1.4.1 em diante).

**8. A IA não acha algo que eu sei que existe.** [estimativa]
- A busca do IPED casa a palavra **exata** (`comprar` não casa `comprou`). Peça para a IA tentar variações ou use a ferramenta `search_terms`, em que o próprio modelo escolhe os termos.
- Confirme que o recurso existe no caso: transcrição de áudio e reconhecimento facial vêm **desligados por padrão** no IPED.

**9. Quero comparar valores diferentes.** Mude um por vez, repita a mesma pergunta num caso de treino e compare. Se funcionou melhor na sua placa, conte em uma issue (seção 11).

## 9. Privacidade

Tudo fica em `127.0.0.1`, ou seja, só neste computador. O programa não envia casos, perguntas nem respostas para a internet. A internet só é usada para baixar instaladores e modelos. Como o MCP é um protocolo aberto, **quem ligar o servidor a um modelo em nuvem envia o conteúdo ao provedor**; o projeto foi pensado para uso local e não recomenda isso com dados sensíveis.

## 10. O que ainda não foi validado

- O Strata só foi testado com o modelo e o computador citados na seção 3. A afirmação de que ele roda em placas de 4 e 6 GB vem da página do próprio Strata; não a reproduzimos, e também não comparamos a velocidade dele com a do Ollama.
- Os parâmetros de amostragem (temperatura 0,6, top P 0,95, top K 20) seguem a recomendação do Qwen3 e estudos publicados; ainda não foram comparados com outros valores em testes reais com o seu modelo.
- A instalação automática do Ollama e os endereços de download **não foram testados em um Windows real** pelos autores.
- A tela de desempenho não mede a velocidade do Strata; ela só mostra o que o motor informa.

## 11. Quero ajudar a testar e melhorar

Você não precisa saber programar. O que mais ajuda:

1. Use o programa em um caso de treino e anote: placa e memória, motor (Strata ou Ollama), modelo, janela de contexto, velocidade percebida e o que deu errado.
2. Abra uma [issue](../../issues) com essas informações e a versão do programa (aparece na janela). Prints são bem-vindos, mas sem dados de casos, nomes ou provas.
3. Se mudou temperatura, top K ou top P e a resposta melhorou ou piorou, conte qual valor usou: é assim que os valores pré-configurados da seção "Parâmetros do modelo" deixam de ser só recomendação do fabricante e passam a ser medidos.
4. Quem programa pode enviar um pull request; os testes rodam com `uv run pytest`.

