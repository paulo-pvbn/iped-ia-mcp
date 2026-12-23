# Usando o iped-ia-mcp com Ollama

O Ollama é um motor de IA local de primeira classe no iped-ia-mcp. Você não precisa do Strata para usar o programa.

## Como o programa escolhe o motor

Na etapa **IA**, o campo **Motor de IA** tem três opções:

| Opção | O que acontece |
|---|---|
| Automático (padrão) | Usa o Strata se estiver aberto com um modelo carregado; senão, usa o Ollama |
| Somente Strata | Se o Strata não responder, o chat não inicia |
| Somente Ollama | Ignora o Strata, mesmo aberto |

Pela linha de comando: `--motor auto|strata|ollama`. A escolha fica em `%APPDATA%\iped-ia-mcp\config.json` (`motor_ia`).

## Instalação e modelo

- O programa tenta instalar o Ollama (winget ou instalador oficial). Isso nem sempre funciona e pode exigir instalação manual: https://ollama.com/download
- Depois baixa um modelo pronto conforme a memória da placa: `qwen3:4b`, `qwen3:8b`, `qwen3:14b` ou `qwen3:30b`, e o seleciona.
- Se o motor estiver em outra máquina, use `--ollama-url`.

## O que esperar por tamanho de placa (estimativas, não medições)

| Placa | Modelo | Velocidade estimada | Análise típica |
|---|---|---|---|
| 4 GB | qwen3:4b | 15 a 30 tok/s | 2 a 5 min |
| 8 GB | qwen3:8b | 25 a 45 tok/s | 1 a 2,5 min |
| 16 GB | qwen3:14b | 20 a 40 tok/s | 1 a 2,5 min |

Análise típica: a IA lê cerca de 40 mil tokens e escreve cerca de 1.500. Estes valores são estimativas por faixa; ainda não foram medidos com o Ollama.

## Placa de 8 GB

Modelos acima de ~9B parâmetros não cabem na placa e rodam em parte na CPU, muito lentos. Use um modelo de 4B a 8B e deixe ligadas só as ferramentas de que precisa (menu **IA -> Ferramentas da IA**).

## Ajustes de desempenho

`OLLAMA_FLASH_ATTENTION=1` e `OLLAMA_KV_CACHE_TYPE=q8_0` ajudam. O botão **Aplicar ajustes no Ollama** grava essas variáveis. O `keep_alive` do modelo "Analista IPED" é de 30 minutos.

## Limites

Modelos pequenos erram mais ao consultar o caso. Para análise séria, prefira modelos maiores. Trocar de motor no meio da conversa não é automático.
