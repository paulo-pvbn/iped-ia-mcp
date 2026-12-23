# Sub-agentes do Open WebUI no iped-ia-mcp

O chat do iped-ia-mcp roda no Open WebUI. Tarefas pesadas podem ser delegadas a **sub-agentes**, que trabalham em um contexto limpo e devolvem só o resultado, mantendo a conversa principal leve.

## Como funcionam (Open WebUI)

- O modelo delega chamando a ferramenta interna `delegate_task`.
- O sub-agente é uma conversa própria, com as mesmas ferramentas do chat, e devolve a resposta final.
- Chamadas intermediárias e becos sem saída ficam fora da conversa principal.
- Vários sub-agentes podem rodar em paralelo.
- Um sub-agente não delega a outro.

## Requisitos

1. Open WebUI com sub-agentes habilitados pelo administrador (`ENABLE_SUBAGENTS`, disponível a partir da versão 0.11).
2. Modelo com chamada de função **nativa** (Function Calling diferente de Legacy).
3. Capacidade **Builtin Tools** ligada no modelo, com a categoria de sub-agentes ativa.
4. Opcional: limite de rodadas por sub-agente (`SUBAGENTS_MAX_ITERATIONS`).

## Uso com um caso do IPED

Exemplos de tarefas que valem delegar: varrer um tema em muitos itens, comparar conversas de períodos diferentes, conferir várias hipóteses em paralelo. Cada sub-agente consulta o caso pelas mesmas ferramentas MCP e devolve um resumo, sem encher o contexto do chat principal.

## Estado de validação neste projeto

Preencher antes de divulgar:

- [ ] Versão do Open WebUI testada: ______
- [ ] Modelo e motor (Ollama ou Strata) testados: ______
- [ ] O servidor MCP do IPED chega ao sub-agente: ______
- [ ] Limite de contexto observado com sub-agentes: ______

## Atenção

Há relatos públicos de que sub-agentes usam as ferramentas do chat pai e de que sub-agentes em primeiro plano nem sempre herdam servidores de ferramentas diretos do usuário. Teste se as ferramentas do IPED aparecem para o sub-agente na sua versão do Open WebUI.
