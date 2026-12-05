import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import gerar_site as g

AGORA = g.iso("2026-11-28T15:00:00-03:00")

def achado(id_, cat="beleza", preco=50.0, valido="2026-12-05T00:00:00-03:00", titulo="Produto", link="https://loja.com.br/p",
           criado="2026-11-28T10:00:00-03:00", status="novo"):
    return {"id": id_, "data": {"categoria": cat, "status": status, "validoAte": valido, "loja": "amazon",
            "nome": titulo, "criadoEm": criado,
            "referencia": {"tipo": "mediana", "mediana": 100.0},
            "kit": {"titulo": titulo, "detalhe": "x", "preco": preco, "link": link, "afiliado": True,
                    "criadoEm": "2026-11-28T10:00:00-03:00"}}}

def test_filtra_vencidos_testes_e_links_ruins():
    docs = [achado("a"), achado("b", criado="2026-11-20T10:00:00-03:00"),
            achado("c", titulo="[teste] algo"), achado("d", link="http://inseguro")]
    ids = [o["id"] for o in g.selecionar(docs, AGORA)]
    assert ids == ["a"]

def test_gera_pagina_com_categorias_e_redes():
    with tempfile.TemporaryDirectory() as t:
        r = g.gerar([achado("a"), achado("b", cat="cmb")], t, Path(t) / "site", AGORA)
        html = (Path(t) / "site" / "index.html").read_text(encoding="utf-8")
        assert "Cama, mesa e banho" in html and "Beleza" in html
        assert "instagram.com/ovigiadepreco" in html and "whatsapp.com/channel" in html
        assert "Como associado da Amazon, ganho com compras qualificadas" in html
        assert r["hash"]

def test_hash_muda_so_quando_conteudo_muda():
    with tempfile.TemporaryDirectory() as t:
        h1 = g.gerar([achado("a")], t, Path(t) / "s1", AGORA)["hash"]
        h2 = g.gerar([achado("a")], t, Path(t) / "s2", AGORA)["hash"]
        h3 = g.gerar([achado("a", preco=40.0)], t, Path(t) / "s3", AGORA)["hash"]
        assert h1 == h2 and h1 != h3

def test_fica_5_dias_no_site_mesmo_depois_das_48_horas():
    agora = g.iso("2026-12-03T09:00:00-03:00")          # 4 dias e 23 h depois de 28/11 10h
    docs = [achado("a", valido="2026-11-30T10:00:00-03:00"),  # validade de 48 h já passou: continua no site
            achado("b", criado="2026-11-28T08:00:00-03:00"),  # 5 dias e 1 h: saiu
            achado("c", status="descartado")]                 # tirado do ar pela conferência: saiu
    assert [o["id"] for o in g.selecionar(docs, agora)] == ["a"]

def test_amazon_mostra_hora_e_aviso_outras_lojas_so_data():
    am = achado("a"); am["data"]["kit"]["conferidoHora"] = "11:24"
    sem = achado("b")                                    # Amazon de kit antigo, sem hora
    ml = achado("c"); ml["data"]["loja"] = "Mercado Livre"; ml["data"]["kit"]["conferidoHora"] = "11:24"
    notas = {o["id"]: g.nota(o) for o in g.selecionar([am, sem, ml], AGORA)}
    assert "conferido em 28/11 às 11h24. Vale o preço na Amazon na hora da compra." in notas["a"]
    assert "conferido em 28/11. Vale o preço na Amazon na hora da compra." in notas["b"]
    assert "conferido em 28/11. Pode mudar a qualquer momento." in notas["c"]

def test_busca_na_pagina_inicial():
    # 05/12/2026, pedido da usuária: campo de busca no menu fixo; cada card leva o texto de busca sem acento
    with tempfile.TemporaryDirectory() as t:
        g.gerar([achado("a", titulo="Panela Elétrica Mondial"), achado("b", cat="cmb")], t, Path(t) / "site", AGORA)
        html = (Path(t) / "site" / "index.html").read_text(encoding="utf-8")
        assert 'id="busca"' in html and 'placeholder="Buscar produto, marca ou loja"' in html
        assert 'data-b="panela eletrica mondial x amazon beleza"' in html
        assert "Nenhum achado com" in html and "Pedir pra coruja vigiar" in html
    assert g.norm_busca("Café 3-em-1", "Época Cosméticos") == "cafe 3 em 1 epoca cosmeticos"

def test_sem_ofertas_nao_tem_busca():
    with tempfile.TemporaryDirectory() as t:
        g.gerar([], t, Path(t) / "site", AGORA)
        assert 'id="busca"' not in (Path(t) / "site" / "index.html").read_text(encoding="utf-8")
