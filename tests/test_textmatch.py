from iped_mcp.textmatch import plain, snippet, terms_of


def patterns(query: str) -> list[str]:
    return [p.pattern for p in terms_of(query)]


def matches(query: str, text: str) -> list[bool]:
    folded = plain(text)
    return [p.search(folded) is not None for p in terms_of(query)]


# ------------------------------------------------------------------------------------------------ plain
def test_plain_keeps_length_and_folds_accents_and_case():
    for text in ("Ação ÇÃO ñ İ ß", "São Paulo", "ﬁm", "", "abc"):
        assert len(plain(text)) == len(text)
    assert plain("Ação ÇÃO ñ İ ß") == "acao cao n i ß"


def test_plain_positions_still_valid():
    text = "Relatório da OPERAÇÃO"
    pos = plain(text).index("operacao")
    assert text[pos : pos + 8] == "OPERAÇÃO"


# --------------------------------------------------------------------------------------------- terms_of
def test_terms_of_ignores_operators():
    assert len(terms_of("casa AND carro OR moto")) == 3
    assert matches("casa AND carro", "a casa e o carro") == [True, True]
    assert all("and" not in p and "or" not in p for p in patterns("casa AND carro OR moto"))


def test_terms_of_ignores_field_filters():
    assert patterns("category:Images casa") == [r"(?<!\w)casa(?!\w)"]
    assert patterns(r"Regex\:BR_CPF:123 casa") == [r"(?<!\w)casa(?!\w)"]
    assert patterns('name:"foo bar" casa') == [r"(?<!\w)casa(?!\w)"]


def test_terms_of_ignores_exclusions():
    assert patterns("casa -carro") == [r"(?<!\w)casa(?!\w)"]
    assert patterns('casa -"carro azul"') == [r"(?<!\w)casa(?!\w)"]
    assert patterns("casa NOT carro") == [r"(?<!\w)casa(?!\w)"]


def test_terms_of_keeps_phrases_unaccented():
    assert matches('"Operação Lava"', "na operacao   lava jato") == [True]
    assert matches('"operação lava"', "operação outra lava") == [False]


def test_terms_of_prefix_star():
    assert matches("relat*", "o RELATÓRIO final") == [True]
    assert matches("relat", "o relatório final") == [False]
    assert matches("rel?t*", "relatorio") == [True]


def test_terms_of_strips_lucene_decorations():
    assert matches("(túnel)", "o tunel") == [True]
    assert matches("+tunel", "o tunel") == [True]
    assert matches("tunel~2", "o tunel") == [True]
    assert matches("tunel^3", "o tunel") == [True]
    assert terms_of("") == []
    assert terms_of("AND OR") == []


# ---------------------------------------------------------------------------------------------- snippet
def test_snippet_accent_and_case_insensitive():
    text = "Ontem falamos sobre a OPERAÇÃO no galpão."
    assert "OPERAÇÃO" in snippet(text, terms_of("operacao"))
    assert "galpão" in snippet(text, terms_of("GALPAO"))


def test_snippet_ellipsis_on_cut_sides():
    text = "a" * 300 + " alvo " + "b" * 300
    s = snippet(text, terms_of("alvo"), width=10)
    assert s.startswith("…") and s.endswith("…") and "alvo" in s
    s = snippet("alvo " + "b" * 300, terms_of("alvo"), width=10)
    assert not s.startswith("…") and s.endswith("…")
    s = snippet("a" * 300 + " alvo", terms_of("alvo"), width=10)
    assert s.startswith("…") and not s.endswith("…")
    assert snippet("só alvo", terms_of("alvo")) == "só alvo"


def test_snippet_first_occurrence_of_any_term():
    text = "primeiro zebra depois alvo"
    assert snippet(text, terms_of("alvo zebra"), width=5).startswith("…eiro zebra")


def test_snippet_collapses_whitespace():
    assert snippet("linha\n\n  alvo\tfim", terms_of("alvo")) == "linha alvo fim"


def test_snippet_empty_when_no_match():
    assert snippet("nada aqui", terms_of("alvo")) == ""
    assert snippet("", terms_of("alvo")) == ""
    assert snippet("alvo", []) == ""
    # palavra inteira: "alvoroço" não casa com "alvo"
    assert snippet("alvoroço", terms_of("alvo")) == ""
