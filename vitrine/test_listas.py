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
