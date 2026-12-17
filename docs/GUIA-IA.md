# Guia da IA: Strata ou Ollama, modelo, memória e ajustes

Este guia é para quem **não é da área de informática**. Em poucas páginas você escolhe o motor de IA, o modelo e confere se o seu computador aguenta. Tudo roda **neste computador**: nenhum caso, pergunta ou resposta sai dele.

## 1. O que é cada coisa

- **Motor de IA**: o programa que "roda" o modelo. Aqui há dois: **Strata** (prioritário) e **Ollama** (alternativa).
- **Modelo**: o "cérebro" que responde. Modelos maiores raciocinam melhor, mas pedem mais memória e demoram mais.
- **Contexto (em tokens)**: o tamanho da "memória de curto prazo" da conversa. Um token é um pedaço de palavra; 1.000 tokens são cerca de 700 palavras. Pergunta, instruções, resultados das buscas no IPED e resposta ocupam esse espaço. **Se o contexto for pequeno, a IA esquece o começo da conversa** ou o motor recusa o pedido.
- **VRAM**: a memória da placa de vídeo. **RAM**: a memória do computador. Quanto mais memória, maior o modelo que cabe.

## 2. Qual motor usar

| | **Strata** (prioritário) | **Ollama** (alternativa) |
|---|---|---|
| Para quem | Quem tem memória de sobra (placa de vídeo e RAM) e quer um modelo grande e mais capaz | Quem quer o caminho mais simples, ou tem pouca memória |
| Instalação | Você instala o Strata ([github.com/Niko1221/Strata](https://github.com/Niko1221/Strata)). **Este programa não instala o Strata.** | **Este programa instala sozinho** o Ollama e baixa o modelo |
| Modelo | Você escolhe e carrega no Strata | Quatro modelos prontos, o programa sugere o que cabe na sua placa |
| Quando falta memória | Recusa o pedido grande demais (o programa refaz com menos texto) | Divide o modelo entre placa e RAM, e fica mais lento |

**Na dúvida, deixe em "Automático"** (já vem assim): se o Strata estiver aberto com um modelo carregado, ele é usado; se não, o programa usa o Ollama.

Você escolhe o motor na etapa **IA** do programa, no campo **Motor de IA**:

- **Automático**: Strata se ele responder, senão Ollama.
- **Somente Strata**: se o Strata não responder, o chat não abre e a mensagem diz o que fazer.
- **Somente Ollama**: ignora o Strata, mesmo aberto.

O programa também tem a janela **IA → Motores de IA (Strata e Ollama)**, com um cartão para cada motor mostrando o estado dele (se está respondendo e qual modelo), o botão **Verificar de novo** e a escolha de qual usar.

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

**Modelo recomendado (Strata):** `Qwen4-35B-A3B`, versão **Compact**. Foi o modelo testado com este programa: executou as ferramentas do IPED pelo chat, com contexto de 128K, num computador com placa de 16 GB de VRAM e 64 GB de RAM. **Se o seu computador tiver menos memória que isso, use o Ollama ou uma versão menor.** Não testamos outras máquinas.

> Dica: se o Strata carregou o modelo mas este programa não o achou, abra a janela **Motores de IA** e clique em **Verificar de novo**. O programa procura o Strata em `http://127.0.0.1:8080` (terminal) e `http://127.0.0.1:47831` (aplicativo de janela).

## 4. Usando o Ollama

Não precisa instalar nada antes. Na etapa **Assistente de IA**, escolha um dos modelos prontos e clique em **Baixar e usar**. O programa instala o Ollama (se faltar), baixa o modelo (só na primeira vez, são alguns GB) e já o seleciona.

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

- **Menos de 6 GB de VRAM, ou sem placa dedicada:** Ollama com o modelo **Leve**. Funciona, mas é mais lento e simples.
- **6 a 11 GB de VRAM:** Ollama com o **Equilibrado** é o ponto de partida.
- **12 a 20 GB de VRAM:** Ollama com o **Potente**, ou Strata se você tiver bastante RAM.
- **16 GB de VRAM e 64 GB de RAM** (configuração em que o Strata foi testado): Strata com `Qwen4-35B-A3B` Compact.

Para ver o que o seu computador tem e o que cabe, use o menu **IA → Desempenho e contexto**. Ele mostra a memória, estima o que cabe e recomenda modelo e contexto.

### Simulação rápida: o que esperar por tamanho de placa

> **É uma simulação, não uma medição.** Os valores são estimativas por faixas, feitas a partir do comportamento típico de modelos desse porte; a sua máquina pode ficar acima ou abaixo. **A única medida real aqui** é a do Strata: cerca de 24,5 tokens por segundo de escrita com o `Qwen4-35B-A3B` Compact numa máquina de 16 GB de VRAM e 64 GB de RAM. Para números da sua máquina, use **IA → Desempenho e contexto** e o indicador de velocidade (tok/s) do chat.

| Placa de vídeo | Motor e modelo sugerido | Contexto confortável | Escrita da resposta (tokens/s) | Leitura do material (tokens/s) | Análise típica* |
|---|---|---|---|---|---|
| **4 GB** | Ollama, `qwen3:4b` (Leve) | 8K a 16K tokens, poucas ferramentas ligadas | 15 a 30 | 200 a 500 | ≈ 2 a 5 min |
| **8 GB** | Ollama, `qwen3:8b` (Equilibrado) | até 32K na placa; 128K passa para a RAM e a leitura fica lenta | 25 a 45 | 500 a 1.200 | ≈ 1 a 2,5 min |
| **16 GB** | Ollama, `qwen3:14b` (Potente) | 64K a 128K | 20 a 40 | 600 a 1.500 | ≈ 1 a 2,5 min |
| **16 GB + 64 GB de RAM** | Strata, `Qwen4-35B-A3B` Compact | 64K a 128K | ≈ 24 (medido) | não medido | ≥ 1 min só de escrita, mais a leitura |

\* *Uma análise típica = a IA lê cerca de **40 mil tokens** (resultados de várias buscas no IPED, ou uns 30 mil palavras) e escreve cerca de **1.500 tokens** (uma resposta de uma página). O tempo é leitura + escrita. Perguntas curtas levam bem menos; investigações com muitas buscas, mais.*

Dicas: com pouca memória, **menos ferramentas ligadas** e **contexto menor** deixam tudo mais rápido; modelo grande demais para a placa vai para a RAM e fica muito mais lento.

## 6. Contexto: quanto configurar

- **Strata:** escolha na tela Modelos, **64K** no mínimo e **128K** se couber. O Strata **recusa** pedidos maiores que o contexto escolhido. O programa percebe a recusa e refaz o pedido com menos texto antigo, então a conversa continua.
- **Ollama:** o programa configura o "Analista IPED" com contexto de 131.072 tokens (128K). Em placas de 8 GB a parte que não cabe na placa vai para a RAM: perguntas curtas seguem rápidas, mas encher a janela deixa a leitura inicial lenta. O botão **Aplicar ajustes no Ollama** (em **IA → Desempenho e contexto**) grava as variáveis recomendadas (cache de contexto `q8_0`, atenção flash, um modelo por vez) e reinicia o Ollama.

Em ambos, o programa corta os resultados de busca mais antigos antes de estourar o contexto, para não perder a sua pergunta nem as instruções.

## Parâmetros do modelo: temperatura, top K e top P

O "Analista IPED" já vem com os parâmetros ajustados para análise de evidências. Você **não precisa mexer** neles:

| Parâmetro | Valor | Para que serve |
|---|---|---|
| **Temperatura** | 0,3 | Quanto o modelo "arrisca". Baixa = respostas estáveis e fiéis ao que a ferramenta devolveu. 0 seria sempre a mesma escolha e pode entrar em repetição, por isso não usamos 0 |
| **Top K** | 20 | Só os 20 candidatos mais prováveis de cada palavra podem ser escolhidos |
| **Top P** | 0,8 | Entre eles, só os que somam 80% da probabilidade |
| Penalidade de repetição | desligada | Ela atrapalha copiar números, nomes e hashes exatos |

O Strata aceita `temperature`, `top_p` e `top_k` em cada pedido (segundo a documentação dele, que também diz que o top K guarda no máximo 64 candidatos). No Ollama, o Open WebUI repassa os mesmos valores.

### Simulação do efeito (não é medição)

O script `scripts/simular_parametros.py` calcula, com uma distribuição **ilustrativa** de candidatos (um modelo real tem milhares, com outras proporções), o que cada combinação faz num ponto de escolha incerto. Rode `python scripts/simular_parametros.py` para repetir.

| Configuração | Candidatos que ainda podem ser escolhidos | Duas execuções fazem a mesma escolha | Sai algum candidato improvável em 100 escolhas |
|---|---|---|---|
| Criativo (temp 1,0, top P 1,0, sem top K) | 32 | 5,8% | 100% |
| Anterior do programa (temp 0,5, top P 0,6) | 3 | 42,3% | 0,0% |
| **Atual** (temp 0,3, top P 0,8, top K 20) | 2 | 60,7% | 0,0% |
| Rígido (temp 0,1, top P 0,5, top K 10) | 1 | 100% | 0,0% |

*Improvável* = candidato com menos de 5% no modelo puro; é a fonte típica de erros e de "viagens" na resposta.

**Como ler:** soltar os parâmetros (linha "Criativo") quase garante que algum candidato improvável apareça numa resposta longa. As três últimas linhas eliminam isso; a "Atual" deixa a resposta mais estável que a anterior, mas ainda deixa o modelo escolher entre alternativas ao decidir o que buscar. A linha "Rígido" é sempre igual e pode travar em repetição. **Isto mostra o sentido do efeito, não prevê a sua máquina**: o valor 0,3 não foi comparado com outros em testes reais com o seu modelo.

## 7. Se algo der errado

| Sintoma | O que fazer |
|---|---|
| "Somente Strata" e o chat não abre | Abra o Strata, carregue um modelo e clique em **Verificar de novo** |
| O programa usa o Ollama, mas eu queria o Strata | Confirme que o modelo está **carregado** no Strata (não só baixado). Depois escolha **Somente Strata** |
| A IA para no meio da investigação | O contexto pode estar pequeno. No Strata, escolha 128K; no Ollama, use um modelo menor ou o botão **Aplicar ajustes** |
| Resposta lenta | Modelo grande demais para a memória. Use uma versão menor (Strata) ou o modelo **Equilibrado**/**Leve** (Ollama) |
| O Windows ou o antivírus bloqueia o Strata | Libere o programa. Se continuar, rode `strata doctor --live` e veja a mensagem |

## 8. Privacidade

Tudo fica em `127.0.0.1`, ou seja, só neste computador. O programa não envia casos, perguntas nem respostas para a internet. A internet só é usada para baixar instaladores e modelos.

## 9. O que ainda não foi validado

- O Strata só foi testado com o modelo e o computador citados na seção 3.
- Os parâmetros de amostragem (temperatura 0,3, top P 0,8, top K 20) vêm de critério técnico e de uma simulação ilustrativa; ainda não foram comparados com outros valores em testes reais.
- A instalação automática do Ollama e os endereços de download **não foram testados em um Windows real** pelos autores.
- A tela de desempenho não mede a velocidade do Strata; ela só mostra o que o motor informa.
