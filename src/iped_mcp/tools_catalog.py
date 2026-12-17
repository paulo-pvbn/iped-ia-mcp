"""Catálogo das ferramentas do IPED e filtro que o Open WebUI usa para mostrá-las ao modelo.

Cada ferramenta ocupa contexto do modelo (a lista inteira passa de 4 mil tokens). Modelos locais pequenos
funcionam melhor com poucas: a janela do programa deixa o usuário ligar/desligar cada uma.
O Open WebUI compara o filtro com o FIM do nome da ferramenta (sufixo); `build_filter` cuida das ambiguidades.
"""

from __future__ import annotations

# (nome, grupo, tokens aproximados, descrição curta, ligada por padrão). Tokens medidos no esquema de cada ferramenta.
CATALOG: tuple[tuple[str, str, int, str, bool], ...] = (
    ("list_sources", "Geral", 100, "Lista as fontes (celular, nuvem, computador) do caso", True),
    ("search", "Geral", 270, "Busca Lucene (contagem, IDs e trecho dos primeiros resultados)", True),
    ("search_terms", "Geral", 280, "Busca vários termos de uma vez, com contagem por termo", True),
    ("item_info", "Geral", 210, "Propriedades de um item", True),
    ("item_text", "Geral", 200, "Texto extraído de um item, em fatias", True),
    ("item_export", "Geral", 185, "Salva o arquivo original ou a miniatura de um item", False),
    ("regex_types", "Regex", 130, "Tipos Regex:* com resultados (CPF, CNPJ, e-mail…)", False),
    ("regex_values", "Regex", 190, "Valores mais frequentes de um tipo (e CSV)", False),
    ("regex_items", "Regex", 175, "Itens onde um valor aparece", False),
    ("device_info", "UFED", 130, "Dados do aparelho (IMEI, modelo…)", False),
    ("ufed_search", "UFED", 280, "Busca por atributo ufed:", False),
    ("chat_overview", "Mensagens", 165, "Triagem: dono, totais, período, principais conversas", True),
    ("chat_conversation", "Mensagens", 270, "Uma conversa: volume, período, janela de tempo", True),
    ("chat_search", "Mensagens", 225, "Busca um termo em mensagens, áudios e anexos", True),
    ("chat_export", "Mensagens", 280, "Exporta uma conversa em JSON", False),
    ("chat_photo", "Mensagens", 170, "Salva a foto de perfil de um número", False),
    ("bookmarks_list", "Marcadores", 135, "Lista os marcadores", True),
    ("bookmark_items", "Marcadores", 235, "Itens de um marcador", True),
    ("bookmark_create", "Marcadores", 320, "Cria um marcador da IA (com itens, busca ou arquivo)", True),
    ("bookmark_add", "Marcadores", 325, "Acrescenta itens a um marcador da IA", True),
    ("bookmark_export", "Marcadores", 220, "Exporta arquivos ou propriedades de um marcador", False),
)

# Nomes da versão anterior das ferramentas → nomes atuais (configurações salvas continuam valendo).
LEGACY: dict[str, str] = {
    "topic_search": "search_terms", "doc_info": "item_info", "get_document": "item_info", "doc_text": "item_text",
    "doc_export": "item_export", "thumb_export": "item_export", "regex_list_types": "regex_types",
    "regex_stats": "regex_values", "regex_top_values": "regex_values", "regex_export_csv": "regex_values",
    "regex_value_docs": "regex_items", "ufed_device_info": "device_info", "ufed_list_fields": "ufed_search",
    "whatsapp_overview": "chat_overview", "whatsapp_account": "chat_overview", "whatsapp_conversation": "chat_conversation",
    "whatsapp_conversation_window": "chat_conversation", "whatsapp_text_search": "chat_search",
    "whatsapp_export_conversation": "chat_export", "whatsapp_profile_photo": "chat_photo", "whatsapp_reference": "chat_overview",
    "bookmarks_docs": "bookmark_items", "bookmarks_report": "bookmark_items", "bookmarks_create": "bookmark_create",
    "bookmarks_create_from_file": "bookmark_create", "bookmarks_add": "bookmark_add", "bookmarks_add_from_file": "bookmark_add",
    "bookmarks_save_search": "bookmark_add", "bookmarks_download": "bookmark_export", "bookmarks_download_info": "bookmark_export",
}  # fmt: skip

NAMES = tuple(c[0] for c in CATALOG)
DEFAULT = tuple(c[0] for c in CATALOG if c[4])
# Tokens do prompt padrão + folga para a conversa; acima disso o contexto de 16k começa a apertar.
TOKEN_WARN = 7000


def normalize(selected: object) -> list[str]:
    """Aceita lista ou texto 'a,b,c'; traduz nomes antigos, descarta desconhecidos, sem repetir, na ordem do catálogo."""
    items = selected.split(",") if isinstance(selected, str) else list(selected or [])
    wanted = {LEGACY.get(str(i).strip(), str(i).strip()) for i in items}
    return [n for n in NAMES if n in wanted]


def tokens(selected: object) -> int:
    chosen = set(normalize(selected))
    return sum(c[2] for c in CATALOG if c[0] in chosen)


def build_filter(selected: object, all_names: tuple[str, ...] | list[str] = NAMES) -> str:
    """Texto para `function_name_filter_list` do Open WebUI (casa por sufixo).

    Um nome curto como `search` também casaria `ufed_search`; as que sobram são bloqueadas com `!nome`.
    Sem nenhuma ferramenta escolhida devolve um filtro que não casa com nada.
    """
    chosen = normalize(selected)
    if not chosen:
        return "__nenhuma_ferramenta__"
    extras = [n for n in all_names if n not in chosen and any(n.endswith(c) for c in chosen)]
    return ",".join([*chosen, *(f"!{n}" for n in extras)])
