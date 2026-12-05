import json, re, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import gerar_site as g
import areas as a

AGORA = g.iso("2026-12-03T21:47:00-03:00")
COD = "k7q2m9xdab"


def obs(dia, loja, preco, **k):
    o = {"data": dia, "rodada": "noite", "loja": loja, "preco": preco, "fonte": "loja", "conferir": False, "link": "https://loja.com.br/p"}
    o.update(k)
    return o


def dados(status="vigiando", nome="Air fryer Mondial 4 L", codigo=COD):
    return {
        "sugestoes": [{"id": "s1", "data": {"codigo": codigo, "produto": "air fryer mondial", "status": status, "itemIds": ["i1"]}},
                      {"id": "s2", "data": {"codigo": codigo, "produto": "sérum vitamina c", "status": "analise"}},
                      {"id": "s3", "data": {"codigo": "../../etc", "produto": "x", "status": "analise"}}],
        "items": [{"id": "i1", "data": {"nome": nome, "marca": "Mondial", "voltagem": "127 V", "status": "ativo", "categoria": "eletrodomesticos",
                                        "media12m": 427.10, "minimoProprio": 339.90}}],
        "history": [{"id": "i1_2026-12", "data": {"obs": {
                        "a": obs("2026-12-03T20:50:00-03:00", "Magazine Luiza", 349.90),
                        "b": obs("2026-12-03T20:50:00-03:00", "Amazon", 369.00),
                        "c": obs("2026-12-03T20:50:00-03:00", "Amazon", 399.00),
                        "d": obs("2026-12-03T20:50:00-03:00", "Zoom", 300.00, fonte="agregador"),
                        "e": obs("2026-12-03T20:50:00-03:00", "Shopee", 150.00, conferir=True),
                        "f": obs("2026-12-01T08:00:00-03:00", "Carrefour", 359.00)}}},
                    {"id": "i1_2026-08", "data": {"obs": {"a": obs("2026-08-10T08:00:00-03:00", "Magazine Luiza", 339.90)}}}],
    }


def test_monta_area_com_lojas_de_hoje_sem_agregador_nem_conferir():
    ar = a.montar(dados(), AGORA)
    assert list(ar) == [COD]                          # código inválido é ignorado
    p, s = ar[COD]
    assert p["hoje"] == 349.90 and [l["loja"] for l in p["lojas"]] == ["Magazine Luiza", "Amazon"]
    assert p["lojas"][1]["preco"] == 369.00          # menor preço da loja
    assert p["promo"] is True and p["recorde"] is False
    assert [m["mes"] for m in p["serie"]][-1] == "dez" and len(p["serie"]) == 12
    assert {m["mes"]: m["preco"] for m in p["serie"]}["ago"] == 339.90
    assert p["desc"] == "127 V"                        # marca já está no nome
    assert s["estado"] == "analise" and s["nome"] == "sérum vitamina c"


def test_recusada_e_analise_nao_mostram_item():
    ar = a.montar(dados(status="recusada"), AGORA)
    assert [x["estado"] for x in ar[COD]] == ["recusada", "analise"]


def test_item_de_teste_so_aparece_em_codigo_de_teste():
    assert [x["estado"] for x in a.montar(dados(nome="[teste] Air fryer"), AGORA)[COD]] == ["analise"]
    ar = a.montar(dados(nome="[teste] Air fryer", codigo="teste2345a"), AGORA)
    assert ar["teste2345a"][0]["nome"] == "[teste] Air fryer"


def test_gera_paginas_com_noindex_sem_dados_pessoais_e_apaga_codigos_antigos():
    with tempfile.TemporaryDirectory() as t:
        d = dados(); d["sugestoes"][0]["data"]["instagram"] = "@fulana"
        site = Path(t) / "site"
        r = g.gerar([], t, site, AGORA, None, d)
        assert r["areas"] == [COD]
        h = (site / "minha" / COD / "index.html").read_text(encoding="utf-8")
        assert 'name="robots" content="noindex' in h and "@fulana" not in h
        assert "Air fryer Mondial 4 L" in h and "Seus pedidos" in h
        js = re.search(r'<script type="application/json" id="dados">(.*?)</script>', h, re.S).group(1)
        assert json.loads(js)["codigo"] == COD
        g.gerar([], t, site, AGORA, None, {"sugestoes": []})
        assert not (site / "minha" / COD).exists()


def test_hash_do_site_muda_quando_a_area_muda():
    with tempfile.TemporaryDirectory() as t:
        h1 = g.gerar([], t, Path(t) / "s1", AGORA, None, dados())["hash"]
        d = dados(); d["history"][0]["data"]["obs"]["a"]["preco"] = 329.90
        h2 = g.gerar([], t, Path(t) / "s2", AGORA, None, d)["hash"]
        assert h1 != h2


def test_foto_do_item_entra_no_site():
    with tempfile.TemporaryDirectory() as t:
        fotos = Path(t) / "fotos"; fotos.mkdir()
        (fotos / "item-i1.jpg").write_bytes(b"\xff\xd8x")
        site = Path(t) / "site"
        g.gerar([], fotos, site, AGORA, None, dados())
        assert (site / "fotos" / "item-i1.jpg").exists()
        assert "../../fotos/item-i1.jpg" in (site / "minha" / COD / "index.html").read_text(encoding="utf-8")


def test_formulario_com_codigo_mostra_link_pessoal():
    form = {"acao": "https://docs.google.com/forms/d/e/x/formResponse",
            "campos": {"produto": "entry.1", "link": "entry.2", "instagram": "entry.3", "codigo": "entry.4"}}
    h = g.sugestao_html(form)
    assert 'name="entry.4" data-codigo' in h and "Este é o seu link" in h
    sem = g.sugestao_html({**form, "campos": {"produto": "entry.1"}})
    assert "type=\"hidden\"" not in sem and "Este é o seu link" not in sem


def test_nome_sugestao_sem_descricao():
    # 04/12/2026: link obrigatório e descrição opcional no formulário
    assert a.nome_sugestao({"produto": " Café Baggio ", "link": "https://x.com"}) == "Café Baggio"
    assert a.nome_sugestao({"produto": "", "link": "https://www.amazon.com.br/dp/B0"}) == "Produto da amazon.com.br"
    assert a.nome_sugestao({}) == "Produto sugerido"


def test_pagina_404_explica_area_em_preparo():
    # 04/12/2026: link aberto antes da atualização seguinte do site caía na página inicial
    with tempfile.TemporaryDirectory() as t:
        g.gerar([], None, t, AGORA, None, None)
        h = (Path(t) / "404.html").read_text(encoding="utf-8")
    assert "Sua página está <em>a caminho</em>" in h and "Sua lista está <em>a caminho</em>" in h and "noindex" in h
    assert r"/^\/minha\/([a-z2-9]{10})\/?$/" in h and r"/^\/lista\/([a-z2-9]{10})\/?$/" in h


def test_links_das_lojas_saem_comissionados():
    # 04/12/2026: quem vê a área não é o casal, então Amazon, Mercado Livre e Magalu levam a identificação de afiliada.
    L = a.link_afiliado
    assert L("https://www.amazon.com.br/Flosser-x/dp/B0DR2ZWZND?__mk=1&sr=8-5") == "https://www.amazon.com.br/dp/B0DR2ZWZND?tag=vigiadepre0e9-20"
    assert L("https://www.amazon.com.br/gp/product/B07QBBT9XR") == "https://www.amazon.com.br/dp/B07QBBT9XR?tag=vigiadepre0e9-20"
    assert L("https://www.amazon.com.br/s?k=irrigador") == "https://www.amazon.com.br/s?k=irrigador"
    assert L("https://produto.mercadolivre.com.br/MLB-123-x?tracking=1#a") == "https://produto.mercadolivre.com.br/MLB-123-x?matt_word=mapr9806149&matt_tool=98598675"
    assert L("https://m.magazineluiza.com.br/x/p/abc123/pf/hdtf/?seller_id=y") == "https://www.magazinevoce.com.br/magazinevigiadepreco/x/p/abc123/pf/hdtf/"
    assert L("https://www.magazineluiza.com.br/busca/x/") == "https://www.magazineluiza.com.br/busca/x/"
    assert L("https://www.drogasil.com.br/x.html") == "https://www.drogasil.com.br/x.html"
    assert L("https://amazon.com.br.golpe.com/dp/B0DR2ZWZND") == "https://amazon.com.br.golpe.com/dp/B0DR2ZWZND"
    d = dados()
    d["history"][0]["data"]["obs"]["b"]["link"] = "https://www.amazon.com.br/dp/B0DR2ZWZND"
    p, _ = a.montar(d, AGORA)[COD]
    assert p["lojas"][1]["link"] == "https://www.amazon.com.br/dp/B0DR2ZWZND?tag=vigiadepre0e9-20"


def test_foto_da_loja_quando_nao_ha_foto_da_vitrine():
    # 05/12/2026: pedidos sem achado mostravam a coruja no lugar da foto
    assert a.foto_loja("https://product-data.raiadrogasil.io/images/16935055.webp") == "https://product-data.raiadrogasil.io/images/16935055.webp"
    assert a.foto_loja("http://x.com/a.jpg") is None
    assert a.foto_loja('https://x.com/a.jpg" onerror="x') is None
    assert a.foto_loja(None) is None
    p = a.produto({"id": "i1", "data": {"nome": "X", "fotoUrl": "https://img.loja.com.br/p.jpg"}}, [], AGORA)
    assert p["foto"] == "https://img.loja.com.br/p.jpg"


def test_pedido_aparece_na_hora():
    # 05/12/2026: o pedido aparece na página da pessoa sem esperar a atualização do site
    d = {"sugestoes": [{"id": "s1", "data": {"codigo": COD, "link": " https://loja.com.br/p ", "status": "vigiando", "itemIds": []}}]}
    assert a.links_por_codigo(d) == {COD: ["https://loja.com.br/p"]}
    h = a.pagina(COD, [], AGORA, ["https://loja.com.br/p"])
    assert '"links": ["https://loja.com.br/p"]' in h and "coruja.pedidos" in h
    with tempfile.TemporaryDirectory() as t:
        g.gerar([], None, t, AGORA, None, None)
        assert "coruja.pedidos" in (Path(t) / "404.html").read_text(encoding="utf-8")


def test_busca_nos_pedidos():
    # 05/12/2026: o campo vem escondido e o script só mostra com 6 pedidos ou mais
    h = a.pagina(COD, [], AGORA)
    assert 'data-busca' in h and 'placeholder="Buscar nos seus pedidos"' in h and "lis.length<6" in h
