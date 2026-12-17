# Histórico de mudanças

## 2.0.0 — uma nova geração

A 2.0.0 é um divisor de águas. O programa foi **completamente reescrito e redesenhado por
dentro**: continua em Python e continua conversando com o IPED pela Web API, mas a estrutura, os
comandos e a forma de cuidar do contexto do modelo são novos. Somando o que mudou ao longo do
caminho (o chat pelo Open WebUI, o motor local Strata ou Ollama, a guarda de contexto com cache,
a janela pensada para quem não é programador) e o que chega agora (servidor e ferramentas
refeitos, acesso assíncrono, lançador novo), o resultado é um programa diferente tanto do projeto
que inspirou a ideia quanto das versões anteriores deste repositório. A partir desta versão o
projeto inteiro fica sob a [licença GPL-3.0](LICENSE), a mesma do IPED: qualquer pessoa pode usar,
estudar, modificar e redistribuir, desde que as versões modificadas também sigam abertas sob a GPL.

A ideia de conversar com o IPED por MCP veio do projeto
[`caiocfcs/iped-mcp`](https://github.com/caiocfcs/iped-mcp), de Caio, a quem fica o crédito. A partir da 2.0.0 todo o código foi escrito do zero: nenhum
arquivo de código do projeto original permanece.

### Contexto com cache: o modelo gasta menos para saber mais

- A guarda de contexto conta os tokens de cada mensagem uma vez só e guarda o resultado; encaixar
  uma conversa longa na janela do modelo ficou dezenas de vezes mais rápido.
- O texto dos itens fica num cache com teto de memória, e as propriedades vêm em lote quando o
  IPED oferece isso, então perguntas seguidas sobre os mesmos itens não repetem o trabalho.
- As ferramentas foram enxugadas: a lista inteira caiu de mais de 9 mil para cerca de 4.500
  tokens, sobrando mais janela para as provas e para a resposta.

### Ferramentas: 38 → 24, com nomes novos

Menos ferramentas, cada uma com um verbo claro e descrição curta. Nomes salvos na configuração
da janela são traduzidos sozinhos.

| Antes | Agora |
|---|---|
| `list_sources` | `list_sources` (também avisa servidor fora do ar) |
| `search` | `search` (`extra_filters` virou `filters`) |
| `topic_search` | `search_terms` (`limit_per_term` virou `per_term`) |
| `doc_info`, `get_document` | `item_info` |
| `doc_text` | `item_text` (devolve `next_offset`) |
| `doc_export`, `thumb_export` | `item_export` (`kind=file` ou `thumb`) |
| `regex_list_types` | `regex_types` |
| `regex_stats`, `regex_top_values`, `regex_export_csv` | `regex_values` (`csv=true`) |
| `regex_value_docs` | `regex_items` |
| `ufed_device_info` | `device_info` |
| `ufed_search`, `ufed_list_fields` | `ufed_search` (sem atributo, lista os campos) |
| `whatsapp_overview`, `whatsapp_account` | `chat_overview` |
| `whatsapp_conversation`, `whatsapp_conversation_window` | `chat_conversation` (`start`/`end` opcionais) |
| `whatsapp_text_search` | `chat_search` |
| `whatsapp_export_conversation` | `chat_export` |
| `whatsapp_profile_photo` | `chat_photo` |
| `whatsapp_reference` | recurso MCP `iped://referencia/mensagens` |
| `bookmarks_list` | `bookmarks_list` (com contagem de itens) |
| `bookmarks_docs`, `bookmarks_report` | `bookmark_items` (`details=true`) |
| `bookmarks_create`, `bookmarks_create_from_file` | `bookmark_create` (ids, busca ou arquivo) |
| `bookmarks_add`, `bookmarks_add_from_file`, `bookmarks_save_search` | `bookmark_add` (ids, busca ou arquivo) |
| `bookmarks_download`, `bookmarks_download_info` | `bookmark_export` (`kind=files` ou `info`) |
| `bookmarks_remove`, `bookmarks_remove_from_file` | `bookmark_remove` (desligada por padrão) |
| `bookmarks_rename` | `bookmark_rename` (desligada por padrão) |
| `bookmarks_delete` | `bookmark_delete` (desligada por padrão) |

### Melhorias

- **Mensagens de qualquer origem**: as ferramentas `chat_*` usam os campos comuns `Communication:*`
  do IPED, então funcionam com o leitor de WhatsApp do próprio IPED e com relatórios UFED.
  Números são comparados só pelos dígitos.
- **Marcadores do perito protegidos**: com o prefixo da IA configurado, só marcadores da IA
  aceitam escrita.
- **Cadeia de custódia nas exportações**: todo arquivo gravado devolve o SHA-256; exportações de
  marcador gravam um manifesto. Tudo vai para uma pasta de exportação fixa
  (`IPED_MCP_EXPORT_DIR`); o modelo não escolhe caminhos.
- **Mais rápido**: acesso assíncrono à Web API, propriedades em lote pela rota `docs/batch`
  (quando o IPED tem) e chamadas paralelas com limite quando não tem; cache de texto com teto de memória.
- **Regex do próprio caso**: `regex_types` lê o `RegexConfig.txt` do caso quando ele está acessível.
- **Lançador das Web APIs** reescrito (`python -m iped_mcp.launch_webapi`): escuta só em
  127.0.0.1 por padrão, espera cada Web API responder de fato antes de dizer que está pronto,
  avisa se uma cair depois e passa à janela linhas em JSON.
- **Erros claros**: fonte inexistente lista as fontes válidas; servidor fora do ar e consulta
  recusada pelo IPED aparecem em português, dizendo o que fazer.
- Ferramentas declaram ao cliente se só leem ou se alteram algo (anotações MCP).
- Testes sem Java nem IPED, com uma Web API de mentira em memória (`tests/fake_iped.py`).

### A validar num caso real

As ferramentas de mensagens dependem de como a Web API devolve direção, datas e números das
mensagens; isso foi tirado do código do IPED e ainda não foi conferido num caso. A lista está
no início de `src/iped_mcp/tools/messages.py`.
