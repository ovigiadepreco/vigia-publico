"""Testes dos leitores da P0 (sem rede)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import ia  # noqa: E402
import leitor  # noqa: E402
import rodar  # noqa: E402


def test_num_formatos():
    assert leitor.num("R$ 1.234,56") == 1234.56
    assert leitor.num("1234.56") == 1234.56
    assert leitor.num("99,90") == 99.90
    assert leitor.num("3.689") == 3689.0
    assert leitor.num(129.9) == 129.9
    assert leitor.num("0") is None
    assert leitor.num(None) is None
    assert leitor.num(True) is None


def test_jsonld_produto_com_varias_ofertas():
    pagina = """<html><script type="application/ld+json">
    {"@context":"https://schema.org","@type":"Product","name":"Minesol Oil Control","brand":{"@type":"Brand","name":"Neostrata"},
     "image":["https://img/1.jpg"],
     "offers":{"@type":"AggregateOffer","lowPrice":"52.99","offers":[{"@type":"Offer","price":"58.90","availability":"https://schema.org/InStock"}]}}
    </script></html>"""
    r = leitor.ler_jsonld(pagina)
    assert r["preco"] == 52.99
    assert r["marca"] == "Neostrata"
    assert r["imagem"] == "https://img/1.jpg"
    assert r["disponivel"] is True


def test_jsonld_em_graph():
    pagina = '<script type="application/ld+json">{"@graph":[{"@type":"WebPage"},{"@type":["Product"],"name":"X","offers":[{"price":15.99}]}]}</script>'
    assert leitor.ler_jsonld(pagina)["preco"] == 15.99


def test_jsonld_sem_produto():
    assert leitor.ler_jsonld('<script type="application/ld+json">{"@type":"Organization"}</script>') is None


def test_metatag():
    pagina = '<meta property="product:price:amount" content="41.99"><meta content="https://i/x.png" property="og:image">'
    assert leitor.meta(pagina, "product:price:amount") == "41.99"
    assert leitor.meta(pagina, "og:image") == "https://i/x.png"


def test_amazon_preco_no_bloco_principal():
    pagina = (
        '<span id="productTitle"> Óleo Absolut Repair 90 ml </span>'
        '<div id="corePriceDisplay_desktop_feature_div"><span class="a-price"><span class="a-offscreen">R$&nbsp;129,90</span></span></div>'
        '<img data-old-hires="https://m.media-amazon.com/images/I/x.jpg">'
    )
    r = leitor.ler_amazon(pagina)
    assert r["preco"] == 129.90
    assert r["nome"] == "Óleo Absolut Repair 90 ml"
    assert r["imagem"].endswith("x.jpg")


def test_bloqueio_detectado():
    base = {"erro": None, "status": 200, "texto": "", "url_final": "https://x"}
    assert leitor.bloqueado({**base, "status": 403}).startswith("recusado")
    assert "robô" in leitor.bloqueado({**base, "texto": "<form action='/errors/validateCaptcha'>"})
    assert leitor.bloqueado({**base, "url_final": "https://www.mercadolivre.com.br/login?x"}) == "pediu login"
    assert leitor.bloqueado(base) is None


def test_vtex(monkeypatch):
    dados = [{
        "productName": "Biore Cleansing Oil", "brand": "Bioré",
        "items": [
            {"itemId": "1", "images": [{"imageUrl": "https://img/b.jpg"}],
             "sellers": [{"commertialOffer": {"Price": 41.99, "AvailableQuantity": 10}},
                         {"commertialOffer": {"Price": 39.0, "AvailableQuantity": 0}}]},
        ],
    }]
    chamadas = []

    def falso(url, **_):
        chamadas.append(url)
        return {"status": 200, "texto": json.dumps(dados), "erro": None}

    monkeypatch.setattr(leitor, "baixar", falso)
    r = leitor.ler_vtex("https://www.paguemenos.com.br/oleo-de-limpeza-demaquilante-biore-150ml/p")
    assert chamadas[0].endswith("/api/catalog_system/pub/products/search/oleo-de-limpeza-demaquilante-biore-150ml/p")
    assert r["preco"] == 41.99  # o de R$ 39 está sem estoque
    assert r["imagem"] == "https://img/b.jpg"


def test_shopify_variante_em_centavos(monkeypatch):
    dados = {"title": "Wingsuit", "vendor": "Insider", "featured_image": "//cdn/w.jpg",
             "variants": [{"id": 1, "price": 40945, "available": True}, {"id": 2, "price": 50000, "available": True}]}
    monkeypatch.setattr(leitor, "baixar", lambda url, **_: {"status": 200, "texto": json.dumps(dados), "erro": None})
    r = leitor.ler_shopify("https://www.insiderstore.com.br/products/wingsuit?variant=1")
    assert r["preco"] == 409.45
    assert r["imagem"] == "https://cdn/w.jpg"


def test_acerto_de_foto():
    esperado = {"marca": "L'Oréal", "chaves": ["absolut repair"]}
    assert ia.acertou_foto({"marca": "L'Oreal Professionnel", "modelo": "Absolut Repair Oil", "nome": None}, esperado)
    assert not ia.acertou_foto({"marca": "Wella", "modelo": "Oil Reflections"}, esperado)
    assert not ia.acertou_foto(None, esperado)


def test_extrair_json_com_texto_em_volta():
    assert ia.extrair_json('Claro! ```json\n{"preco": 41.99}\n```') == {"preco": 41.99}


def test_avaliacao_e_brl():
    assert rodar.avaliar({"ref": 100.0}, {"preco": 112.0}) == "certo"
    assert rodar.avaliar({"ref": 100.0}, {"preco": 130.0}) == "conferir"
    assert rodar.avaliar({"ref": 100.0}, {"preco": None}) == "sem preço"
    assert rodar.brl(1234.5) == "R$ 1.234,50"


def test_tres_rodadas_seguidas():
    hist = [{"lojas_ok": {"A": True, "B": True}}, {"lojas_ok": {"A": True, "B": False}}, {"lojas_ok": {"A": True, "B": True}}]
    assert rodar.consecutivas(hist, ["A", "B"]) == {"A": True, "B": False}
    assert rodar.consecutivas(hist[:2], ["A", "B"]) == {}


def test_casos_validos():
    casos = json.loads((Path(__file__).parent / "casos.json").read_text(encoding="utf-8"))
    assert "Magazine Luiza" in casos["lojas_principais"]
    assert len(casos["lojas_principais"]) == 10
    for link in casos["links"]:
        assert link["produto"] in casos["produtos"], link
        assert link["url"].startswith("https://")
    principais = {x["loja"] for x in casos["links"] if not x.get("extra") and not x.get("grupo")}
    assert principais == set(casos["lojas_principais"])


def test_vtex_varias_variacoes_usa_a_primeira(monkeypatch):
    dados = [{"productName": "Ultimate Luxe Oil", "brand": "Wella", "items": [
        {"itemId": "10", "name": "100 ml", "sellers": [{"commertialOffer": {"Price": 151.9, "AvailableQuantity": 3}}]},
        {"itemId": "11", "name": "30 ml", "sellers": [{"commertialOffer": {"Price": 76.9, "AvailableQuantity": 3}}]},
    ]}]
    monkeypatch.setattr(leitor, "baixar", lambda url, **_: {"status": 200, "texto": json.dumps(dados), "erro": None})
    r = leitor.ler_vtex("https://loja.wella.com.br/oleo-x/p")
    assert r["preco"] == 151.9
    assert "2 variações" in r["metodo"]
    r = leitor.ler_vtex("https://loja.wella.com.br/oleo-x/p?skuId=11")
    assert r["preco"] == 76.9


def test_json_no_fim_do_raciocinio():
    assert ia.extrair_json('Penso que {"a": 1} não… final: {"preco": 41.99, "nome": "x"}') == {"preco": 41.99, "nome": "x"}
