#!/usr/bin/env python3
"""Site público "Achados da Coruja" (fora do Claude), gerado a partir dos achados do Vigia de Preço.

Uso:
  python3 vitrine/gerar_site.py <achados.json> <pasta das fotos> <pasta de saída> [agora ISO]

- achados.json: documentos da coleção `achados`, como [{"id": ..., "data": {...}}, ...].
- pasta das fotos: arquivos <id do asset>.<ext> (as fotos `kit.vitrineFoto` baixadas da vitrine atual).
- pasta de saída: a pasta `site/` do repositório (publicada pela Cloudflare Pages). O gerador
  reescreve index.html e a subpasta fotos/ (só as fotos das ofertas que estão no ar).

Regras de entrada (iguais às da vitrine de 24/11/2026): o achado tem `kit`; `status` não é
"descartado" nem "substituido"; `validoAte` não passou; o nome não começa com "[teste]"; o preço
do kit fica abaixo da base de comparação. As ofertas são agrupadas pela `categoria` do achado.

Imprime um resumo em JSON com "hash": se for igual ao da última publicação, não precisa gravar.
"""
import hashlib, html, json, os, shutil, statistics, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
AQUI = Path(__file__).resolve().parent

INSTAGRAM = "https://www.instagram.com/ovigiadepreco/"
CANAL = "https://whatsapp.com/channel/0029Vb9fAcBFcow0RDmmaM47"
TIKTOK = "https://www.tiktok.com/@vigiadepreco"
X = "https://x.com/ovigiadepreco_"
BF_FIM = "2026-12-01T00:00:00-03:00"
VERDADE = {"abaixo_menor": "Desconto de verdade: abaixo do que vigiamos antes da Black Friday",
           "abaixo_media": "Abaixo da média que vigiamos antes da Black Friday"}

CATEGORIAS = {
    "beleza": "Beleza",
    "eletronicos": "Eletrônicos",
    "eletrodomesticos": "Eletrodomésticos",
    "casa": "Casa",
    "cmb": "Cama, mesa e banho",
    "moda": "Moda",
    "esporte": "Esporte",
    "mercado": "Mercado",
    "infantil": "Infantil",
    "pet": "Pet",
}

OWL = '<svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" viewBox="200 190 700 820"><path d="M262 600 Q200 760 300 900 Q330 760 300 600 Z M818 600 Q880 760 780 900 Q750 760 780 600 Z" fill="#4A1A42"/><path d="M300 430 L290 210 L430 320 Q540 290 650 320 L790 210 L780 430 Q850 560 830 740 Q800 960 540 990 Q280 960 250 740 Q230 560 300 430 Z" fill="#2D0A27"/><path d="M470 790 l35 28 l35 -28 M575 790 l35 28 l35 -28 M420 860 l35 28 l35 -28 M525 860 l35 28 l35 -28 M630 860 l35 28 l35 -28" fill="none" stroke="#D4EE1A" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/><circle cx="430" cy="520" r="125" fill="#F6F1E9"/><circle cx="650" cy="520" r="125" fill="#F6F1E9"/><circle cx="440" cy="520" r="88" fill="#E9B8FF"/><circle cx="660" cy="520" r="104" fill="#E9B8FF"/><circle cx="452" cy="515" r="52" fill="#2D0A27"/><circle cx="672" cy="515" r="62" fill="#2D0A27"/><circle cx="470" cy="494" r="16" fill="#FFFFFF"/><circle cx="692" cy="492" r="18" fill="#FFFFFF"/><path d="M330 378 L498 418 M750 378 L582 418" stroke="#D4EE1A" stroke-width="24" stroke-linecap="round"/><path d="M505 615 L575 615 L540 690 Z" fill="#E9B8FF"/><circle cx="660" cy="520" r="142" fill="none" stroke="#F6F1E9" stroke-width="26"/><path d="M762 622 L880 750" stroke="#F6F1E9" stroke-width="42" stroke-linecap="round"/></svg>'
OWL_CLARA = '<svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" viewBox="200 190 700 820"><path d="M262 600 Q200 760 300 900 Q330 760 300 600 Z M818 600 Q880 760 780 900 Q750 760 780 600 Z" fill="#D49BF0"/><path d="M300 430 L290 210 L430 320 Q540 290 650 320 L790 210 L780 430 Q850 560 830 740 Q800 960 540 990 Q280 960 250 740 Q230 560 300 430 Z" fill="#E9B8FF"/><path d="M470 790 l35 28 l35 -28 M575 790 l35 28 l35 -28 M420 860 l35 28 l35 -28 M525 860 l35 28 l35 -28 M630 860 l35 28 l35 -28" fill="none" stroke="#2D0A27" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/><circle cx="430" cy="520" r="125" fill="#F6F1E9"/><circle cx="650" cy="520" r="125" fill="#F6F1E9"/><circle cx="440" cy="520" r="88" fill="#D4EE1A"/><circle cx="660" cy="520" r="88" fill="#D4EE1A"/><circle cx="452" cy="515" r="52" fill="#2D0A27"/><circle cx="672" cy="515" r="52" fill="#2D0A27"/><circle cx="470" cy="494" r="16" fill="#FFFFFF"/><circle cx="692" cy="492" r="18" fill="#FFFFFF"/><path d="M330 378 L498 418 M750 378 L582 418" stroke="#2D0A27" stroke-width="24" stroke-linecap="round"/><path d="M505 615 L575 615 L540 690 Z" fill="#2D0A27"/></svg>'


def brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def iso(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=BRT)


def e(s):
    return html.escape(str(s or ""), quote=True)


def link_seguro(u):
    return u if isinstance(u, str) and u.startswith("https://") else ""


def loja_curta(n):
    return (n or "").replace(".com.br", "").strip()


def nome_categoria(cod):
    cod = (cod or "").strip().lower()
    if not cod:
        return "Outros"
    return CATEGORIAS.get(cod, cod.replace("-", " ").capitalize())


def titulo(a):
    k = a.get("kit") or {}
    if k.get("titulo"):
        return k["titulo"]
    return f"{a.get('marca') or ''} {a.get('modelo') or a.get('nome') or ''}".strip()


def subtitulo(a):
    k = a.get("kit") or {}
    if k.get("detalhe"):
        return k["detalhe"]
    partes = [a.get("nome") or ""]
    tam = a.get("tamanho") or ""
    if tam and tam.lower() not in partes[0].lower():
        partes.append(tam)
    return " · ".join(p for p in partes if p)


def base_comparacao(a):
    ref = a.get("referencia") or {}
    if ref.get("tipo") == "historico":
        return ref.get("maior"), "já custou"
    med = ref.get("mediana")
    if not med:
        lojas = [r["preco"] for r in ref.get("lojas", []) if r.get("preco")]
        med = statistics.median(lojas) if lojas else None
    return med, "costuma custar"


def selecionar(docs, agora):
    out = []
    for d in docs:
        a = dict(d.get("data") or d)
        a["id"] = d.get("id") or a.get("id")
        k = a.get("kit")
        if not k:
            continue
        if a.get("status") in ("descartado", "substituido"):
            continue
        if (a.get("nome") or "").startswith("[teste]"):
            continue
        if not a.get("validoAte") or iso(a["validoAte"]) < agora:
            continue
        preco = k.get("preco") or a.get("preco")
        med, rotulo = base_comparacao(a)
        if not (preco and med and preco < med):
            continue
        link = link_seguro(k.get("link") or a.get("link"))
        if not link:
            continue
        out.append({
            "id": a["id"], "titulo": titulo(a), "sub": subtitulo(a), "loja": loja_curta(a.get("loja")),
            "categoria": nome_categoria(a.get("categoria")),
            "preco": preco, "mediana": med, "rotulo": rotulo, "desconto": round((1 - preco / med) * 100),
            "link": link, "afiliado": bool(k.get("afiliado")),
            "foto": k.get("vitrineFoto") or "", "fala": k.get("fala") or "",
            "conferido": iso(k.get("criadoEm") or a.get("criadoEm")).astimezone(BRT).strftime("%d/%m"),
            "verdade": VERDADE.get(k.get("verdade")) if k.get("bf") else "",
            "kitEm": k.get("criadoEm") or a.get("criadoEm") or "", "validoAte": a["validoAte"],
        })
    out.sort(key=lambda o: o["kitEm"], reverse=True)
    return out


def agrupar(ofertas):
    """Categorias com mais ofertas primeiro; no empate, ordem alfabética. Dentro, a ordem de `ofertas`."""
    grupos = {}
    for o in ofertas:
        grupos.setdefault(o["categoria"], []).append(o)
    return sorted(grupos.items(), key=lambda kv: (-len(kv[1]), kv[0]))


def ancora(nome):
    import unicodedata
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return "cat-" + "".join(c if c.isalnum() else "-" for c in s).strip("-")


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
:root{--ameixa:#2D0A27;--ameixa2:#4A1A42;--lima:#D4EE1A;--lilas:#E9B8FF;--creme:#F6F1E9;--tinta:#2D0A27;--suave:#6E5A69}
html{background:var(--creme);scroll-behavior:smooth}
body{font-family:Inter,system-ui,sans-serif;color:var(--tinta);background:var(--creme);-webkit-font-smoothing:antialiased}
a{color:inherit}
.wrap{max-width:1080px;margin:0 auto;padding:0 18px 48px}
header{background:var(--ameixa);color:var(--creme);border-radius:0 0 32px 32px;padding:28px 22px 26px;position:relative;overflow:hidden;max-width:1080px;margin:0 auto}
header:before{content:"";position:absolute;width:220px;height:220px;border-radius:50%;background:var(--lilas);opacity:.18;right:-70px;top:-90px}
header:after{content:"";position:absolute;width:120px;height:120px;border-radius:50%;background:var(--lima);opacity:.16;left:-40px;bottom:-60px}
.top{display:flex;align-items:center;gap:16px;position:relative;z-index:1}
.owl{width:76px;flex:none}
.owl svg{width:100%;height:auto;display:block}
.pill{display:inline-block;background:var(--lima);color:var(--ameixa);font-weight:800;font-size:12px;letter-spacing:2px;padding:6px 12px;border-radius:999px}
h1{font-family:"Inter Tight",Inter,sans-serif;font-weight:800;font-size:32px;line-height:1.02;letter-spacing:-1px;margin-top:8px}
.intro{position:relative;z-index:1;margin-top:16px;font-size:15px;line-height:1.45;color:rgba(246,241,233,.86);max-width:560px}
.redes{position:relative;z-index:1;display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.redes a{text-decoration:none;font-size:13px;font-weight:700;padding:9px 13px;border-radius:999px;border:1.5px solid rgba(233,184,255,.5);color:var(--creme);min-height:44px;display:inline-flex;align-items:center;gap:6px}
.redes a.canal{background:var(--lima);border-color:var(--lima);color:var(--ameixa)}
.redes svg{width:16px;height:16px;flex:none}
.cats{display:flex;gap:8px;overflow-x:auto;padding:18px 0 4px;scrollbar-width:none}
.cats::-webkit-scrollbar{display:none}
.cats a{flex:none;text-decoration:none;font-size:14px;font-weight:700;padding:10px 14px;border-radius:999px;background:#fff;border:1.5px solid rgba(45,10,39,.12);min-height:44px;display:inline-flex;align-items:center;gap:6px}
.cats a span{color:var(--suave);font-weight:600}
.cats a.sug{background:var(--lilas);border-color:var(--lilas)}
section.cat{margin-top:26px;scroll-margin-top:12px}
section.cat>h2{font-family:"Inter Tight",Inter,sans-serif;font-size:24px;letter-spacing:-.5px;display:flex;align-items:baseline;gap:10px}
section.cat>h2 small{font-family:Inter,sans-serif;font-size:14px;font-weight:600;color:var(--suave);letter-spacing:0}
.lista{margin-top:14px;display:grid;gap:16px;grid-template-columns:repeat(auto-fill,minmax(280px,1fr))}
.card{background:#fff;border-radius:26px;overflow:hidden;box-shadow:0 1px 0 rgba(45,10,39,.06),0 8px 24px -14px rgba(45,10,39,.35);display:flex;flex-direction:column}
.img{display:block;background:#fff;aspect-ratio:1/1;position:relative;border-bottom:1px solid rgba(45,10,39,.08)}
.img img{position:absolute;inset:28px;width:calc(100% - 56px);height:calc(100% - 56px);object-fit:contain;display:block}
.img.sem{display:flex;align-items:center;justify-content:center;background:var(--lilas)}
.img.sem svg{width:96px;height:auto}
.selo{position:absolute;right:14px;top:14px;background:var(--lima);color:var(--ameixa);font-weight:900;font-size:15px;padding:8px 12px;border-radius:999px;font-family:"Inter Tight",Inter,sans-serif}
.corpo{padding:16px 18px 18px;display:flex;flex-direction:column;flex:1}
.loja{font-size:12px;font-weight:800;letter-spacing:1.5px;text-transform:uppercase;color:var(--suave)}
h3{font-family:"Inter Tight",Inter,sans-serif;font-size:21px;line-height:1.15;letter-spacing:-.4px;margin-top:4px}
.sub{font-size:14px;color:var(--suave);margin-top:4px;line-height:1.35}
.precos{display:flex;align-items:flex-end;justify-content:space-between;gap:10px;margin-top:14px;flex-wrap:wrap}
.preco{font-family:"Inter Tight",Inter,sans-serif;font-weight:900;font-size:32px;letter-spacing:-1px;line-height:1}
.costuma{font-size:13px;color:var(--suave);text-align:right;line-height:1.35}
.costuma b{color:var(--tinta)}
.fala{margin-top:12px;font-size:14px;font-style:italic;color:var(--ameixa2)}
.btn{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:auto;min-height:52px;border-radius:16px;background:var(--ameixa);color:var(--creme);text-decoration:none;font-weight:800;font-size:16px;border:0;cursor:pointer;width:100%;font-family:inherit}
.corpo .btn{margin-top:14px}
.nota{font-size:12px;color:var(--suave);margin-top:8px;text-align:center}
.vazio{margin-top:22px;background:#fff;border-radius:26px;padding:28px 22px;text-align:center}
.vazio svg{width:90px;height:auto}
.vazio h2{margin-top:10px;font-family:"Inter Tight",Inter,sans-serif}
.vazio p{margin-top:8px;font-size:15px;line-height:1.45;color:var(--suave)}
.bf{position:relative;z-index:1;margin-top:16px;background:var(--lima);color:var(--ameixa);border-radius:16px;padding:12px 14px;font-weight:900;font-size:14px;letter-spacing:1.5px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;max-width:560px}
.bf span{font-weight:700;letter-spacing:0}
.verdade{display:inline-block;margin-top:8px;background:var(--lilas);color:var(--ameixa);font-size:12px;font-weight:800;padding:6px 10px;border-radius:999px;align-self:flex-start}
.sugira{margin-top:34px;background:var(--ameixa);color:var(--creme);border-radius:28px;padding:26px 22px;scroll-margin-top:12px;display:grid;gap:18px}
@media(min-width:820px){.sugira{grid-template-columns:1fr 1.2fr;align-items:start;padding:32px}}
.sugira h2{font-family:"Inter Tight",Inter,sans-serif;font-size:26px;letter-spacing:-.5px;line-height:1.1}
.sugira p{margin-top:10px;font-size:15px;line-height:1.5;color:rgba(246,241,233,.86)}
.sugira form{display:grid;gap:12px}
.sugira label{font-size:14px;font-weight:700;display:grid;gap:6px}
.sugira label small{font-weight:500;color:rgba(246,241,233,.7)}
.sugira input,.sugira textarea{font:inherit;font-size:16px;color:var(--tinta);background:var(--creme);border:2px solid transparent;border-radius:14px;padding:12px 14px;min-height:48px;width:100%}
.sugira textarea{min-height:96px;resize:vertical}
.sugira input:focus,.sugira textarea:focus{outline:none;border-color:var(--lima)}
.sugira .btn{background:var(--lima);color:var(--ameixa)}
.sugira .aviso{font-size:12px;color:rgba(246,241,233,.7);line-height:1.45}
.sugira .ok{background:var(--lima);color:var(--ameixa);border-radius:16px;padding:16px;font-weight:700;line-height:1.45}
.sugira .erro{color:var(--lima);font-weight:700;font-size:14px}
.oculto{display:none!important}
footer{margin-top:28px;font-size:12px;line-height:1.55;color:var(--suave);max-width:720px}
footer p+p{margin-top:8px}
"""

ICONES = {
    "whatsapp": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2Zm0 18.2a8.2 8.2 0 0 1-4.2-1.1l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2Zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8s-.4-.1-.6.1l-.8 1c-.1.2-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.3-.4.2-.4.7-1.3.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.2 5.2 0 0 0 1.1 2.7 11.8 11.8 0 0 0 4.5 4c1.7.7 2.3.8 3.2.7a2.7 2.7 0 0 0 1.8-1.3 2.2 2.2 0 0 0 .1-1.3c0-.1-.2-.2-.5-.3Z"/></svg>',
    "instagram": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2" d="M7 3h10a4 4 0 0 1 4 4v10a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V7a4 4 0 0 1 4-4Zm5 5a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm5.5-1.5h.01"/></svg>',
    "tiktok": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M16.6 5.8A4.3 4.3 0 0 1 15.5 3h-3.1v12.4a2.6 2.6 0 1 1-1.8-2.5V9.7a5.8 5.8 0 1 0 5 5.7V9.1a7.4 7.4 0 0 0 4.3 1.4V7.4a4.3 4.3 0 0 1-3.3-1.6Z"/></svg>',
    "x": '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M17.8 3h3.1l-6.8 7.7L22 21h-6.2l-4.9-6.4L5.3 21H2.2l7.3-8.3L2 3h6.3l4.4 5.9L17.8 3Zm-1.1 16.2h1.7L7.4 4.7H5.6l11.1 14.5Z"/></svg>',
}


def redes_html():
    itens = [("canal", CANAL, "whatsapp", "Canal do WhatsApp"), ("", INSTAGRAM, "instagram", "Instagram"),
             ("", TIKTOK, "tiktok", "TikTok"), ("", X, "x", "X (Twitter)")]
    return "".join(f'<a class="{c}" href="{u}" rel="noopener" target="_blank">{ICONES[i]}{t}</a>' for c, u, i, t in itens)


def card(o, fotos_ok):
    selo = f'<span class="selo">{o["desconto"]}% mais barato</span>'
    rel = "noopener sponsored" if o["afiliado"] else "noopener"
    if o["foto"] and o["foto"] in fotos_ok:
        img = (f'<a class="img" href="{e(o["link"])}" rel="{rel}" target="_blank"><img src="fotos/{e(fotos_ok[o["foto"]])}" '
               f'alt="Foto do produto: {e(o["titulo"])}" loading="lazy">{selo}</a>')
    else:
        img = f'<a class="img sem" href="{e(o["link"])}" rel="{rel}" target="_blank" aria-label="{e(o["titulo"])}">{OWL}{selo}</a>'
    return f"""<article class="card">{img}<div class="corpo">
<div class="loja">{e(o["loja"])}</div>
<h3>{e(o["titulo"])}</h3>{f'<p class="sub">{e(o["sub"])}</p>' if o["sub"] else ''}
{f'<span class="verdade">✓ {e(o["verdade"])}</span>' if o.get("verdade") else ''}
<div class="precos"><div class="preco">{brl(o["preco"])}</div><div class="costuma">{e(o["rotulo"])}<br><b>{brl(o["mediana"])}</b></div></div>
{f'<p class="fala">“{e(o["fala"])}”</p>' if o["fala"] else ''}
<a class="btn" href="{e(o["link"])}" rel="{rel}" target="_blank">Ver na {e(o["loja"])} ↗</a>
<p class="nota">Preço à vista, sem frete, conferido em {o["conferido"]}. Pode mudar a qualquer momento.{' Link de afiliado.' if o["afiliado"] else ''}</p>
</div></article>"""


def sugestao_html(form):
    """Formulário de sugestão. `form` = {"acao": URL formResponse do Google Forms, "campos": {"produto": "entry.X", ...}}.
    Sem configuração, a seção mostra só o convite para mandar pelo Instagram."""
    topo = """<div><h2>Sugira um produto pra coruja vigiar</h2>
<p>Tem algo que você quer comprar e acha que vai baixar de preço? Me conta. Eu escolho os produtos que vou acompanhar, confiro os preços com calma e, quando cair de verdade, aparece aqui e nas redes.</p></div>"""
    if not (form and form.get("acao") and form.get("campos", {}).get("produto")):
        return f"""<section class="sugira" id="sugira">{topo}
<div><a class="btn" href="{INSTAGRAM}" rel="noopener" target="_blank">Mandar no Instagram ↗</a></div></section>"""
    c = form["campos"]
    insta = f'<label>Seu @ no Instagram <small>(opcional, se quiser que eu te marque quando achar)</small><input name="{e(c["instagram"])}" autocomplete="off" maxlength="60" placeholder="@seuperfil"></label>' if c.get("instagram") else ""
    link = f'<label>Link do produto <small>(opcional)</small><input name="{e(c["link"])}" type="url" inputmode="url" maxlength="500" placeholder="https://"></label>' if c.get("link") else ""
    return f"""<section class="sugira" id="sugira">{topo}
<div><form data-sugestao action="{e(form["acao"])}" method="POST" target="envio-sugestao">
<label>Qual produto? <small>Marca, modelo e tamanho, se souber</small><textarea name="{e(c["produto"])}" required maxlength="500" placeholder="Ex.: Air fryer Mondial 4 litros, 127 V"></textarea></label>
{link}{insta}
<button class="btn" type="submit">Mandar sugestão</button>
<p class="erro oculto" data-erro role="alert">Não consegui enviar agora. Tente de novo em instantes.</p>
<p class="aviso">Não precisa de cadastro. Não peço nome, e-mail nem telefone. Leio todas as sugestões, mas não consigo vigiar todas.</p>
</form>
<p class="ok oculto" data-ok role="status">Recebi! 🦉 Se eu começar a vigiar e o preço cair de verdade, aparece aqui e nas redes.</p>
<iframe name="envio-sugestao" title="envio" class="oculto"></iframe></div>
<script>(function(){{var f=document.querySelector("[data-sugestao]"),ok=document.querySelector("[data-ok]"),er=document.querySelector("[data-erro]");
f.addEventListener("submit",function(ev){{ev.preventDefault();er.classList.add("oculto");var b=f.querySelector("button");b.disabled=true;
fetch(f.action,{{method:"POST",mode:"no-cors",body:new FormData(f)}}).then(function(){{f.classList.add("oculto");ok.classList.remove("oculto")}})
.catch(function(){{er.classList.remove("oculto");b.disabled=false}})}})}})()</script>
</section>"""


def pagina(ofertas, agora, fotos_ok, form):
    atual = agora.astimezone(BRT).strftime("%d/%m, %Hh%M")
    bf = ""
    if agora < iso(BF_FIM):
        bf = (f'<div class="bf" data-bf>BLACK FRIDAY DA CORUJA <span data-cd>até segunda, 30/11</span></div>'
              f'<script>(function(){{var f=new Date("{BF_FIM}").getTime(),b=document.querySelector("[data-bf]"),c=document.querySelector("[data-cd]");'
              f'function t(){{var r=f-Date.now();if(r<=0){{b.remove();return}}var d=Math.floor(r/864e5),h=Math.floor(r%864e5/36e5),m=Math.floor(r%36e5/6e4);'
              f'c.textContent="termina em "+(d?d+"d ":"")+h+"h "+m+"min"}}t();setInterval(t,30000)}})()</script>')
    grupos = agrupar(ofertas)
    if ofertas:
        chips = "".join(f'<a href="#{ancora(n)}">{e(n)} <span>{len(lst)}</span></a>' for n, lst in grupos)
        nav = f'<nav class="cats" aria-label="Categorias">{chips}<a class="sug" href="#sugira">Sugerir produto</a></nav>'
        secoes = "".join(
            f'<section class="cat" id="{ancora(n)}"><h2>{e(n)} <small>{len(lst)} {"oferta" if len(lst) == 1 else "ofertas"}</small></h2>'
            f'<div class="lista">{"".join(card(o, fotos_ok) for o in lst)}</div></section>'
            for n, lst in grupos)
        corpo = nav + "<main>" + secoes + "</main>"
    else:
        corpo = f"""<main class="vazio">{OWL}<h2>A coruja está de olho</h2>
<p>Nenhuma oferta ativa agora. As próximas aparecem aqui assim que eu conferir. Siga o canal do WhatsApp para receber primeiro.</p>
<a class="btn" href="{CANAL}" rel="noopener" target="_blank">Entrar no canal ↗</a></main>"""
    favicon = "data:image/svg+xml," + OWL.replace('aria-hidden="true" ', "").replace("#", "%23").replace('"', "'")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Achados da Coruja · Vigia de Preço</title>
<meta name="description" content="As promoções que a coruja do Vigia de Preço conferiu, por categoria, com link direto para a loja.">
<meta property="og:title" content="Achados da Coruja · Vigia de Preço">
<meta property="og:description" content="Só preço que caiu de verdade. Vigiou, comprou!">
<meta name="theme-color" content="#2D0A27">
<link rel="icon" href="{favicon}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:ital,wght@0,400;0,500;0,600;0,700;0,800;0,900;1,400&family=Inter+Tight:wght@800;900&display=swap" rel="stylesheet">
<style>{CSS}</style></head>
<body>
<header><div class="top"><div class="owl">{OWL_CLARA}</div><div><span class="pill">VIGIA DE PREÇO</span><h1>Achados da Coruja</h1></div></div>
<p class="intro">As promoções que eu conferi antes de mostrar aqui. Toque na oferta e vá direto pra loja.</p>
{bf}
<nav class="redes" aria-label="Redes da coruja">{redes_html()}</nav>
</header>
<div class="wrap">
{corpo}
{sugestao_html(form)}
<footer>
<p>Alguns links são de afiliado: se você comprar por eles, posso ganhar uma comissão, sem custo extra pra você. Como associado da Amazon, ganho com compras qualificadas.</p>
<p>“Costuma custar” é a mediana do preço à vista do mesmo produto em outras lojas que conferi. “Já custou” é o maior preço à vista que registrei para o produto desde que comecei a vigiá-lo. Preços sem frete, conferidos na data indicada em cada oferta; podem mudar a qualquer momento. Confira na loja antes de comprar.</p>
<p>As sugestões enviadas pelo formulário ficam guardadas numa planilha do Google, usadas só para escolher produtos para vigiar. Não peço dados pessoais.</p>
<p>Atualizada em {atual}.</p>
</footer>
</div>
</body></html>
"""


def preparar_fotos(ofertas, pasta_fotos, saida):
    """Copia para saida/fotos só as fotos das ofertas no ar e apaga as que saíram. Devolve {asset_id: arquivo}."""
    destino = Path(saida) / "fotos"
    destino.mkdir(parents=True, exist_ok=True)
    disponiveis = {}
    if pasta_fotos and Path(pasta_fotos).is_dir():
        for p in Path(pasta_fotos).iterdir():
            if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                disponiveis[p.stem] = p
    usados = {}
    for o in ofertas:
        f = o["foto"]
        if f and f in disponiveis and f not in usados:
            nome = f + disponiveis[f].suffix.lower()
            if not (destino / nome).exists():
                shutil.copyfile(disponiveis[f], destino / nome)
            usados[f] = nome
        elif f and f not in usados:
            existentes = [x.name for x in destino.glob(f + ".*")]
            if existentes:
                usados[f] = existentes[0]
    for p in destino.iterdir():
        if p.is_file() and p.name not in usados.values():
            p.unlink()
    return usados


def carregar_form():
    cfg = AQUI / "config.json"
    if cfg.exists():
        return json.loads(cfg.read_text(encoding="utf-8")).get("sugestao")
    return None


def gerar(docs, pasta_fotos, saida, agora, form=None):
    ofertas = selecionar(docs, agora)
    Path(saida).mkdir(parents=True, exist_ok=True)
    fotos_ok = preparar_fotos(ofertas, pasta_fotos, saida)
    html_ = pagina(ofertas, agora, fotos_ok, form)
    (Path(saida) / "index.html").write_text(html_, encoding="utf-8")
    base = json.dumps([{k: o[k] for k in ("id", "preco", "foto", "link", "titulo", "validoAte", "rotulo", "categoria")} for o in ofertas]
                      + [{"form": form}, {"fotos": sorted(fotos_ok.values())}], sort_keys=True)
    return {
        "ofertas": [f'{o["categoria"]} · {o["titulo"]} · {brl(o["preco"])} na {o["loja"]}' for o in ofertas],
        "ids": [o["id"] for o in ofertas],
        "fotos_faltando": sorted({o["foto"] for o in ofertas if o["foto"] and o["foto"] not in fotos_ok}),
        "hash": hashlib.sha1(base.encode()).hexdigest(),
    }


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(0)
    docs = json.load(open(sys.argv[1], encoding="utf-8"))
    agora = iso(sys.argv[4]) if len(sys.argv) > 4 else datetime.now(timezone.utc)
    resumo = gerar(docs, sys.argv[2], sys.argv[3], agora, carregar_form())
    print(json.dumps(resumo, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
