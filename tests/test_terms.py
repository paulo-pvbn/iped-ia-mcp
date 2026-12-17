from iped_mcp.terms import MIN_STEM, stem, term_query


def test_stem_long_words_lose_final_inflection():
    assert stem("relatorio") == "relatori*"
    assert stem("operacoes") == "operac*"
    assert stem("pagamentos") == "pagament*"
    assert stem("transferencias") == "transferenci*"


def test_stem_short_or_non_alpha_untouched():
    assert stem("casa") == "casa"
    assert stem("x" * (MIN_STEM - 1)) == "x" * (MIN_STEM - 1)
    assert stem("123456789") == "123456789"
    assert stem("abc123def") == "abc123def"


def test_stem_keeps_minimum_root():
    # "carros" (6): tirar "os" deixaria 4 letras; tira só "s"
    assert stem("carros") == "carro*"
    # sem terminação conhecida fica igual
    assert stem("cliquei") == "cliquei"


def test_term_query_long_word_stemmed_and_unaccented():
    assert term_query("Relatório") == "relatori*"
    assert term_query("  Operações ") == "operac*"


def test_term_query_short_word_untouched():
    assert term_query("Casa") == "casa"
    assert term_query("PIX") == "pix"


def test_term_query_user_wildcards_kept_lowercased():
    assert term_query("Relat*") == "relat*"
    assert term_query("CAS?") == "cas?"


def test_term_query_phrases_quoted_unaccented():
    assert term_query("João da Silva") == '"joao da silva"'
    assert term_query('"Operação"') == '"operacao"'
    assert term_query('"rua São João, 12"') == '"rua sao joao 12"'


def test_term_query_expand_false():
    assert term_query("Relatório", expand=False) == "relatorio"


def test_term_query_empty():
    assert term_query("") == ""
    assert term_query("   ") == ""
    assert term_query('""') == ""
    assert term_query("!!!") == ""
