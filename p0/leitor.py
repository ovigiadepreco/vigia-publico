"""Leitores de preço da fase P0 do Vigia de Preço público.

Só lê páginas e APIs públicas, sem login, com um robô identificado.
Ordem de tentativa: API de catálogo VTEX, Shopify, dados estruturados
(JSON-LD), metatags de preço, leitores próprios (Amazon).
"""

from __future__ import annotations

import html as htmllib
import json
import re
import time
from urllib.parse import parse_qs, quote, urlsplit

import requests

UA = (
    "Mozilla/5.0 (compatible; VigiaDePrecoBot/0.1; "
    "+https://github.com/ovigiadepreco/vigia-publico)"
)
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9",
}

SINAIS_BLOQUEIO = (
    "captcha",
    "are you a robot",
    "você é um robô",
    "access denied",
    "acesso negado",
    "request unsuccessful",
    "pardon our interruption",
    "verifique que você é humano",
    "api-services-support@amazon.com",
    "challenge-platform",
    "perimeterx",
    "px-captcha",
)


# ---------------------------------------------------------------- utilidades

def num(valor) -> float | None:
    """Converte '1.234,56', '1234.56', 1234.56 ou 'R$ 99,90' em float."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor) if valor > 0 else None
    s = re.sub(r"[^\d,\.]", "", str(valor))
    if not s:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        f = float(s)
    except ValueError:
        return None
    return f if f > 0 else None


def baixar(url: str, timeout: int = 40, json_ok: bool = False, _tentativa: int = 1) -> dict:
    t = time.time()
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
    except requests.Timeout:
        if _tentativa == 1:
            return baixar(url, timeout, json_ok, _tentativa=2)
        return {
            "status": None, "url_final": url, "texto": "", "conteudo": b"", "tipo": "",
            "ms": int((time.time() - t) * 1000), "erro": "demorou mais de 40 s (2 tentativas)",
        }
    except requests.RequestException as e:
        return {
            "status": None, "url_final": url, "texto": "", "conteudo": b"", "tipo": "",
            "ms": int((time.time() - t) * 1000), "erro": f"{type(e).__name__}: {str(e)[:160]}",
        }
    return {
        "status": r.status_code,
        "url_final": r.url,
        "texto": r.text,
        "conteudo": r.content,
        "tipo": r.headers.get("content-type", ""),
        "ms": int((time.time() - t) * 1000),
        "erro": None,
    }


def bloqueado(resp: dict) -> str | None:
    if resp["erro"]:
        return "falha de conexão: " + resp["erro"]
    if resp["status"] in (401, 403, 429, 503):
        return f"recusado (HTTP {resp['status']})"
    if resp["status"] and resp["status"] >= 400:
        return f"erro HTTP {resp['status']}"
    baixo = resp["texto"][:20000].lower()
    for s in SINAIS_BLOQUEIO:
        if s in baixo:
            return f"verificação de robô ({s})"
    final = resp["url_final"].lower()
    if "/login" in final or "/registration" in final or "account-verification" in final:
        return "pediu login"
    return None


def texto_visivel(pagina: str, limite: int = 7000) -> str:
    s = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", pagina, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = htmllib.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    # Prioriza o trecho em volta do primeiro "R$", onde costuma estar o preço.
    i = s.find("R$")
    if i > 1500:
        s = s[:1500] + " … " + s[i - 1500:]
    return s[:limite]


def meta(pagina: str, nome: str) -> str | None:
    for padrao in (
        rf'<meta[^>]+(?:property|name|itemprop)=["\']{re.escape(nome)}["\'][^>]+content=["\']([^"\']+)',
        rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name|itemprop)=["\']{re.escape(nome)}["\']',
    ):
        m = re.search(padrao, pagina, re.I)
        if m:
            return htmllib.unescape(m.group(1))
    return None


# ------------------------------------------------------------- JSON-LD

def blocos_jsonld(pagina: str):
    for m in re.finditer(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        pagina,
        re.S | re.I,
    ):
        bruto = m.group(1).strip()
        for tentativa in (bruto, htmllib.unescape(bruto)):
            try:
                yield json.loads(tentativa)
                break
            except (json.JSONDecodeError, ValueError):
                continue


def _andar(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _andar(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _andar(v)


def _tipo(d: dict) -> set[str]:
    t = d.get("@type")
    if isinstance(t, list):
        return {str(x).lower() for x in t}
    return {str(t).lower()} if t else set()


def ler_jsonld(pagina: str) -> dict | None:
    for bloco in blocos_jsonld(pagina):
        for d in _andar(bloco):
            if "product" not in _tipo(d):
                continue
            ofertas = d.get("offers")
            if ofertas is None:
                continue
            lista = ofertas if isinstance(ofertas, list) else [ofertas]
            precos = []
            disponivel = None
            for o in lista:
                if not isinstance(o, dict):
                    continue
                for o2 in _andar(o):
                    p = num(o2.get("price")) or num(o2.get("lowPrice"))
                    if p:
                        precos.append(p)
                    av = str(o2.get("availability", "")).lower()
                    if av:
                        disponivel = disponivel or ("instock" in av or "limitedavailability" in av)
            if not precos:
                continue
            marca = d.get("brand")
            if isinstance(marca, dict):
                marca = marca.get("name")
            imagem = d.get("image")
            if isinstance(imagem, list):
                imagem = imagem[0] if imagem else None
            if isinstance(imagem, dict):
                imagem = imagem.get("url") or imagem.get("contentUrl")
            return {
                "preco": min(precos),
                "metodo": "dados estruturados (JSON-LD)",
                "nome": d.get("name"),
                "marca": marca,
                "imagem": imagem,
                "disponivel": disponivel,
            }
    return None


# ------------------------------------------------------------- VTEX

def ler_vtex(url: str) -> dict | None:
    partes = urlsplit(url)
    caminho = partes.path.rstrip("/")
    if not caminho.endswith("/p"):
        return None
    segmentos = caminho.split("/")
    if len(segmentos) < 3:
        return None
    link_text = segmentos[-2]
    api = f"{partes.scheme}://{partes.netloc}/api/catalog_system/pub/products/search/{quote(link_text)}/p"
    resp = baixar(api)
    if resp["status"] != 200:
        return {"falha": f"API VTEX respondeu {resp['status'] or resp['erro']}"}
    try:
        dados = json.loads(resp["texto"])
    except json.JSONDecodeError:
        return {"falha": "API VTEX não devolveu JSON"}
    if not dados:
        return {"falha": "API VTEX sem produto"}
    produto = dados[0]
    sku_pedido = (parse_qs(partes.query).get("idsku") or parse_qs(partes.query).get("skuId") or [None])[0]
    itens = produto.get("items") or []
    if sku_pedido:
        itens = [i for i in itens if str(i.get("itemId")) == str(sku_pedido)] or itens
    # Cada item é uma variação (tamanho, volume). O menor preço entre
    # variações diferentes enganaria; sem SKU no link, vale a primeira
    # variação com estoque, como a loja mostra ao abrir a página.
    por_item = []
    for item in itens:
        precos = []
        for vendedor in item.get("sellers") or []:
            oferta = vendedor.get("commertialOffer") or {}
            p = num(oferta.get("Price"))
            if p and (oferta.get("AvailableQuantity", 0) > 0 or oferta.get("IsAvailable")):
                precos.append(p)
        if precos:
            por_item.append({"nome": item.get("name") or item.get("nameComplete"), "preco": min(precos), "item": item})
    if not por_item:
        return {"falha": "API VTEX: produto sem estoque ou sem preço", "nome": produto.get("productName")}
    escolhido = por_item[0]
    imagem = None
    if escolhido["item"].get("images"):
        imagem = escolhido["item"]["images"][0].get("imageUrl")
    metodo = "API pública VTEX"
    if len(por_item) > 1:
        metodo += f" ({len(por_item)} variações; usada: {escolhido['nome']})"
    return {
        "preco": escolhido["preco"],
        "metodo": metodo,
        "nome": produto.get("productName"),
        "marca": produto.get("brand"),
        "imagem": imagem,
        "disponivel": True,
        "variacoes": [{"nome": v["nome"], "preco": v["preco"]} for v in por_item],
    }


# ------------------------------------------------------------- Shopify

def ler_shopify(url: str) -> dict | None:
    partes = urlsplit(url)
    m = re.search(r"/products/([^/?#]+)", partes.path)
    if not m:
        return None
    api = f"{partes.scheme}://{partes.netloc}/products/{m.group(1)}.js"
    resp = baixar(api)
    if resp["status"] != 200:
        return {"falha": f"Shopify respondeu {resp['status'] or resp['erro']}"}
    try:
        dados = json.loads(resp["texto"])
    except json.JSONDecodeError:
        return {"falha": "Shopify não devolveu JSON"}
    variante_pedida = (parse_qs(partes.query).get("variant") or [None])[0]
    variantes = dados.get("variants") or []
    if variante_pedida:
        variantes = [v for v in variantes if str(v.get("id")) == variante_pedida] or variantes
    disponiveis = [v for v in variantes if v.get("available")]
    usar = disponiveis or variantes
    if not usar:
        return {"falha": "Shopify sem variantes"}
    preco = min(v["price"] for v in usar) / 100
    imagem = dados.get("featured_image")
    if imagem and imagem.startswith("//"):
        imagem = "https:" + imagem
    return {
        "preco": preco,
        "metodo": "Shopify (.js público)",
        "nome": dados.get("title"),
        "marca": dados.get("vendor"),
        "imagem": imagem,
        "disponivel": bool(disponiveis),
    }


# ------------------------------------------------------------- Amazon

def ler_amazon(pagina: str) -> dict | None:
    # O preço a pagar vem marcado como "priceToPay"; sem ele, o primeiro preço
    # da página é o do vendedor principal (conferido na rodada de 28/11).
    preco = None
    m = re.search(r'priceToPay.{0,400}?class="a-offscreen">\s*R\$\s*(?:&nbsp;|\xa0)?\s*([\d\.,]+)', pagina, re.S)
    if m:
        preco = num(m.group(1))
    if not preco:
        m = re.search(r'class="a-offscreen">\s*R\$\s*(?:&nbsp;|\xa0)?\s*([\d\.,]+)', pagina)
        if m:
            preco = num(m.group(1))
    if not preco:
        m = re.search(r'"priceAmount"\s*:\s*([\d\.]+)', pagina)
        if m:
            preco = num(m.group(1))
    if not preco:
        return None
    nome = None
    m = re.search(r'id="productTitle"[^>]*>\s*(.*?)\s*</span>', pagina, re.S)
    if m:
        nome = htmllib.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
    imagem = None
    m = re.search(r'data-old-hires="(https://[^"]+)"', pagina) or re.search(r'"hiRes":"(https://[^"]+)"', pagina)
    if m:
        imagem = m.group(1)
    # Diagnóstico: outros preços da página e se há vendedor principal (buy box).
    candidatos = [num(v) for v in re.findall(r'class="a-offscreen">\s*R\$\s*(?:&nbsp;|\xa0)?\s*([\d\.,]+)', pagina)[:8]]
    tem_buybox = "add-to-cart-button" in pagina or 'id="buybox"' in pagina
    sem_vendedor = "Ver todas as opções de compra" in pagina or "See All Buying Options" in pagina
    metodo = "página da Amazon"
    detalhes = []
    if not tem_buybox or sem_vendedor:
        detalhes.append("sem vendedor principal na página")
    if candidatos:
        detalhes.append("preços na página: " + ", ".join(f"{c:.2f}" for c in candidatos if c))
    if detalhes:
        metodo += " (" + "; ".join(detalhes) + ")"
    return {"preco": preco, "metodo": metodo, "nome": nome, "marca": None, "imagem": imagem, "disponivel": None}


# ------------------------------------------------------------- leitura

def ler(url: str) -> dict:
    """Lê um link de produto e devolve preço, método e motivo de falha."""
    host = urlsplit(url).netloc.lower()
    tentativas = []

    if "/products/" in url and "amazon" not in host:
        r = ler_shopify(url)
        if r and r.get("preco"):
            r["ms"] = 0
            return r
        if r:
            tentativas.append(r.get("falha"))

    if urlsplit(url).path.rstrip("/").endswith("/p"):
        r = ler_vtex(url)
        if r and r.get("preco"):
            r["ms"] = 0
            return r
        if r:
            tentativas.append(r.get("falha"))

    resp = baixar(url)
    motivo = bloqueado(resp)
    base = {"status": resp["status"], "ms": resp["ms"], "url_final": resp["url_final"]}
    if motivo:
        return {**base, "preco": None, "falha": motivo, "tentativas": tentativas}

    pagina = resp["texto"]
    r = None
    if "amazon." in host:
        r = ler_amazon(pagina)
    r = r or ler_jsonld(pagina)
    if not r:
        p = num(meta(pagina, "product:price:amount")) or num(meta(pagina, "og:price:amount")) or num(meta(pagina, "price"))
        if p:
            r = {"preco": p, "metodo": "metatag de preço", "nome": meta(pagina, "og:title"), "marca": None, "imagem": None, "disponivel": None}
    if r:
        r.setdefault("imagem", None)
        r["imagem"] = r.get("imagem") or meta(pagina, "og:image")
        r["texto"] = texto_visivel(pagina)
        return {**base, **r, "tentativas": tentativas}
    return {
        **base,
        "preco": None,
        "falha": "página abriu, mas o preço não está em dados legíveis",
        "tentativas": tentativas,
        "texto": texto_visivel(pagina),
        "imagem": meta(pagina, "og:image"),
    }


def ler_json(url: str) -> dict:
    resp = baixar(url)
    motivo = bloqueado(resp)
    saida = {"url": url, "status": resp["status"], "ms": resp["ms"], "falha": motivo}
    if not motivo:
        try:
            dados = json.loads(resp["texto"])
            saida["resumo"] = resumo_json(dados)
        except json.JSONDecodeError:
            saida["falha"] = "não devolveu JSON"
    return saida


def resumo_json(dados) -> str:
    if isinstance(dados, dict):
        if "results" in dados and isinstance(dados["results"], list):
            precos = [num(x.get("price")) for x in dados["results"] if isinstance(x, dict)]
            precos = [p for p in precos if p]
            return f"{len(dados['results'])} anúncios; menor preço {min(precos):.2f}" if precos else f"{len(dados['results'])} anúncios, sem preço"
        nome = dados.get("name") or dados.get("title")
        return f"produto: {nome}" if nome else "JSON sem nome: " + ", ".join(list(dados)[:6])
    return f"lista com {len(dados)} itens" if isinstance(dados, list) else "formato inesperado"


# ------------------------------------------------------------- Promobit

def ler_promobit(termo: str) -> dict:
    url = "https://www.promobit.com.br/buscar/?q=" + quote(termo)
    resp = baixar(url)
    motivo = bloqueado(resp)
    saida = {"termo": termo, "url": url, "status": resp["status"], "falha": motivo, "ofertas": []}
    if motivo:
        return saida
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', resp["texto"], re.S)
    if not m:
        saida["falha"] = "página abriu, mas sem dados estruturados de ofertas"
        return saida
    try:
        dados = json.loads(m.group(1))
    except json.JSONDecodeError:
        saida["falha"] = "dados de ofertas ilegíveis"
        return saida
    vistos = set()
    for d in _andar(dados):
        if not isinstance(d, dict):
            continue
        preco = num(d.get("offerPrice") or d.get("price"))
        loja_obj = d.get("store")
        loja = d.get("storeName") or (
            (loja_obj.get("storeName") or loja_obj.get("name")) if isinstance(loja_obj, dict) else None
        )
        titulo = d.get("offerTitle") or d.get("title")
        if preco and loja and titulo:
            chave = (titulo, preco)
            if chave in vistos:
                continue
            vistos.add(chave)
            saida["ofertas"].append({"titulo": str(titulo)[:90], "loja": loja, "preco": preco})
        if len(saida["ofertas"]) >= 5:
            break
    if not saida["ofertas"]:
        saida["falha"] = "nenhuma oferta reconhecida nos dados"
        # Diagnóstico: quais campos aparecem perto de preços, para ajustar o leitor.
        amostras = []
        for d in _andar(dados):
            if isinstance(d, dict) and any("price" in str(k).lower() for k in d):
                amostras.append(sorted(str(k) for k in d)[:25])
            if len(amostras) >= 3:
                break
        saida["diagnostico"] = {"chaves_topo": list((dados.get("props") or {}).get("pageProps", {}).keys())[:20], "objetos_com_preco": amostras}
    return saida
