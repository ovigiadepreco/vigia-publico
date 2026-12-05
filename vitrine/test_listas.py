"""Testes da lista escolar no site (vitrine/listas.py). Uso: python3 -m pytest vitrine/test_listas.py"""
import json, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import listas

AGORA = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
CFG = {"lojas": [{"id": "amazon", "nome": "Amazon.com.br", "carrinho": {"tipo": "amazon", "url": "https://www.amazon.com.br/gp/aws/cart/add.html"}},
                 {"id": "kalunga", "nome": "Kalunga", "carrinho": {"tipo": "claude"}}, {"id": "ml", "nome": "Mercado Livre"}]}
IT = {"id": "a1", "qtd": 2, "descricao": "caderno 96 folhas", "marca": "", "exigida": False}


def dados(cod="abcdefgh23", nome="3º ano", precos=None):
    return {"lojas": CFG, "listasSite": [{"id": "s-1", "data": {"codigo": cod, "nome": nome, "itens": [IT, {"id": "a2", "qtd": 1, "descricao": "livro X ISBN 9788547402044"}]}}],
            "listasSitePrecos": [{"id": "s-1", "data": {"atualizadoEm": "2026-12-05T10:00:00Z", "itens": precos or {}}}]}


def test_codigo_invalido_e_teste_nao_geram():
    assert listas.montar(dados(cod="../x")) == {}
    assert listas.montar(dados(nome="[teste] L")) == {}
    assert "testeab234" in listas.montar(dados(cod="testeab234", nome="[teste] L"))


def test_situacao_ofertas_e_afiliado():
    p = {"a1": {"base": listas.base(IT), "pesquisadoEm": "2026-12-05T10:00:00Z", "incompleto": False,
                "precos": [{"loja": "amazon", "preco": 10, "link": "https://www.amazon.com.br/dp/B07MQG8FYQ?x=1"},
                           {"loja": "ml", "preco": 9, "link": "https://produto.mercadolivre.com.br/MLB-1", "marketplace": True}]}}
    d = listas.montar(dados(precos=p))["abcdefgh23"]
    a1, a2 = d["itens"]
    assert a1["s"] == "ok" and a2["s"] == "aguardando" and a2["lv"] and not a1["lv"]
    amz = next(o for o in a1["of"] if o["l"] == "amazon")
    assert amz["c"] == "B07MQG8FYQ" and "tag=vigiadepre0e9-20" in amz["u"]
    assert "matt_word" in next(o for o in a1["of"] if o["l"] == "ml")["u"]
    assert d["lojas"]["amazon"]["car"]["tag"] == "vigiadepre0e9-20"
    assert "car" not in d["lojas"]["kalunga"]   # "claude" só vale para o casal


def test_base_mudou_volta_a_aguardar_e_opcoes():
    p = {"a1": {"base": "outra", "pesquisadoEm": "x", "precos": [{"loja": "ml", "preco": 9}]},
         "a2": {"base": "y", "pesquisadoEm": "x", "opcoes": [{"descricao": "A", "preco": 5, "loja": "ml"}, {"descricao": "B"}]}}
    a1, a2 = listas.montar(dados(precos=p))["abcdefgh23"]["itens"]
    assert a1["s"] == "aguardando" and a2["s"] == "escolher" and [o["d"] for o in a2["op"]] == ["A", "B"]


def test_gera_paginas_noindex_e_apaga_as_antigas():
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "lista" / "zzzzzzzzzz").mkdir(parents=True)
        (Path(t) / "lista" / "zzzzzzzzzz" / "index.html").write_text("x")
        assert listas.gerar_listas(dados(), t, AGORA) == ["abcdefgh23"]
        h = (Path(t) / "lista" / "abcdefgh23" / "index.html").read_text()
        assert "noindex" in h and "</script><script" not in h.split('id="dados">')[1].split("</script>")[0]
        assert not (Path(t) / "lista" / "zzzzzzzzzz").exists()


def test_dados_nao_quebram_o_script():
    d = dados(nome="</script><b>x")
    with tempfile.TemporaryDirectory() as t:
        listas.gerar_listas(d, t, AGORA)
        h = (Path(t) / "lista" / "abcdefgh23" / "index.html").read_text()
        assert "</script><b>" not in h


def test_pagina_de_envio_sem_e_com_formulario():
    assert "Em breve" in listas.pagina_envio(None, AGORA)
    f = {"acao": "https://docs.google.com/forms/d/e/X/formResponse", "campos": {"texto": "entry.1", "link": "entry.2", "nome": "entry.3", "codigo": "entry.4"}}
    h = listas.pagina_envio(f, AGORA)
    assert 'name="entry.1"' in h and 'name="entry.4"' in h and "ler-arquivo.js" in h


FORM = {"acao": "https://docs.google.com/forms/d/e/x/formResponse", "campos": {"texto": "entry.1", "link": "entry.2", "nome": "entry.3", "codigo": "entry.4"}}


def dados_orc(precos=None, orcs=None):
    d = dados(precos=precos)
    d["listasSite"][0]["data"]["orcamentos"] = orcs if orcs is not None else {
        "s-77": {"loja": "Papelaria Central", "data": "2026-12-05", "obs": "Rua A, 1", "itens": {"a1": {"total": 15.8, "qtd": 2, "produto": "Caderno Tilibra"}, "a2": None}},
        "../x": {"loja": "Ruim", "itens": {"a1": {"total": 1}}}, "s-78": {"loja": " ", "itens": {}}}
    return d


def test_orcamento_vira_loja_sem_link_e_poe_item_na_conta():
    p = {"a1": {"base": listas.base(IT), "pesquisadoEm": "2026-12-05T10:00:00Z", "incompleto": False, "precos": [{"loja": "amazon", "preco": 10, "link": "https://www.amazon.com.br/dp/B07MQG8FYQ"}]}}
    d = listas.montar(dados_orc(precos=p))["abcdefgh23"]
    assert d["orcs"] == ["orc-s-77"]
    assert d["lojas"]["orc-s-77"] == {"nome": "Papelaria Central", "orc": {"data": "2026-12-05", "obs": "Rua A, 1"}}
    a1 = d["itens"][0]
    assert a1["s"] == "ok" and a1["s0"] == "ok"
    assert a1["of"][-1] == {"l": "orc-s-77", "p": 15.8, "e": 2, "n": "Caderno Tilibra", "u": ""}
    # sem pesquisa ainda: o orçamento já põe o item na conta
    d2 = listas.montar(dados_orc())["abcdefgh23"]
    assert d2["itens"][0]["s"] == "ok" and d2["itens"][0]["s0"] == "aguardando" and [o["l"] for o in d2["itens"][0]["of"]] == ["orc-s-77"]
    assert d2["itens"][1]["s"] == "aguardando"
    # item vago com orçamento: continua com as opções para escolher
    pv = {"a1": {"base": listas.base(IT), "pesquisadoEm": "x", "opcoes": [{"descricao": "caderno A", "preco": 9, "loja": "amazon"}]}}
    a = listas.montar(dados_orc(precos=pv))["abcdefgh23"]["itens"][0]
    assert a["s"] == "ok" and a["s0"] == "escolher" and a["op"][0]["d"] == "caderno A"


def test_pagina_com_orcamento_e_formulario():
    with tempfile.TemporaryDirectory() as t:
        listas.gerar_listas(dados_orc(), t, AGORA, FORM)
        h = (Path(t) / "lista" / "abcdefgh23" / "index.html").read_text(encoding="utf-8")
        assert "Orçamentos de lojas sem site" in h and 'data-orc action="https://docs.google.com/forms/d/e/x/formResponse"' in h
        assert 'name="entry.3" data-nome' in h and 'name="entry.4" value="abcdefgh23"' in h and "../../lista-escolar/ler-arquivo.js" in h
        listas.gerar_listas(dados_orc(), t, AGORA)
        h = (Path(t) / "lista" / "abcdefgh23" / "index.html").read_text(encoding="utf-8")
        assert "data-orc " not in h and "ler-arquivo.js" not in h


def test_busca_so_em_lista_com_6_itens_ou_mais():
    # 05/12/2026, pedido da usuária: campo de busca no site público
    base = {"codigo": "abcdefgh23", "nome": "", "lojas": {}, "orcs": [], "atualizadoEm": "", "link": None, "conferir": False}
    pouca = listas.pagina({**base, "itens": [{"id": f"i{n}", "q": 1, "d": "lápis", "s": "aguardando"} for n in range(5)]}, AGORA)
    cheia = listas.pagina({**base, "itens": [{"id": f"i{n}", "q": 1, "d": "lápis", "s": "aguardando"} for n in range(6)]}, AGORA)
    assert 'id="busca"' not in pouca and 'id="busca"' in cheia
    assert 'placeholder="Buscar item da lista"' in cheia and "Nenhum item da lista com" in cheia
