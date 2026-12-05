#!/usr/bin/env python3
"""Site público "Achados da Coruja" (fora do Claude), gerado a partir dos achados do Vigia de Preço.

Uso:
  python3 vitrine/gerar_site.py <achados.json> <pasta das fotos> <pasta de saída> [agora ISO] [areas.json]

- areas.json (opcional, 03/12/2026): sugestões, itens e histórico para as áreas de quem sugere
  (ver vitrine/areas.py). As fotos desses itens vêm da pasta das fotos como item-<itemId>.<ext>.

- achados.json: documentos da coleção `achados`, como [{"id": ..., "data": {...}}, ...].
- pasta das fotos: arquivos <id do asset>.<ext> (as fotos `kit.vitrineFoto` baixadas da vitrine atual).
- pasta de saída: a pasta `site/` do repositório (publicada pela Cloudflare Pages). O gerador
  reescreve index.html e a subpasta fotos/ (só as fotos das ofertas que estão no ar).

Regras de entrada (iguais às da vitrine de 24/11/2026): o achado tem `kit`; `status` não é
"descartado" nem "substituido"; foi achado há no máximo 5 dias (`criadoEm`; regra de 29/11/2026:
as ofertas ficam 5 dias no site e só saem antes se a conferência diária tirar do ar, por falta de
estoque ou porque deixou de ser promoção); o nome não começa com "[teste]"; o preço
do kit fica abaixo da base de comparação. As ofertas são agrupadas pela `categoria` do achado.

Imprime um resumo em JSON com "hash": se for igual ao da última publicação, não precisa gravar.
"""
import hashlib, html, json, os, re, shutil, statistics, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
PRAZO_SITE = timedelta(days=5)   # 29/11/2026, pedido da usuária: cada oferta fica 5 dias no site
AQUI = Path(__file__).resolve().parent

INSTAGRAM = "https://www.instagram.com/ovigiadepreco/"
CANAL = "https://whatsapp.com/channel/0029Vb9fAcBFcow0RDmmaM47"
TIKTOK = "https://www.tiktok.com/@vigiadepreco"
X = "https://x.com/ovigiadepreco_"
BF_FIM = "2026-12-01T00:00:00-03:00"
NATAL_INI, NATAL_FIM = "2026-12-01T00:00:00-03:00", "2026-12-26T00:00:00-03:00"   # Natal da Coruja (01/12/2026): selo até o fim de 25/12
VERDADE = {"abaixo_menor": "Desconto de verdade: abaixo do que vigiamos antes da Black Friday",
           "abaixo_media": "Abaixo da média que vigiamos antes da Black Friday"}

CATEGORIAS = {
    "beleza": "Beleza",
    "eletronicos": "Eletrônicos",
    "eletrodomesticos": "Eletrodomésticos",
    "bebidas": "Bebidas e vinhos",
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
LUPA_LIMA = '<circle cx="660" cy="520" r="142" fill="none" stroke="#D4EE1A" stroke-width="26"/><path d="M762 622 L880 750" stroke="#D4EE1A" stroke-width="42" stroke-linecap="round"/>'
OWL_LUPA = OWL_CLARA.replace("</svg>", LUPA_LIMA + "</svg>")
OWL_ETIQUETA = OWL_CLARA.replace("</svg>", '<g transform="rotate(-16 770 850)"><rect x="690" y="790" width="170" height="110" rx="20" fill="#D4EE1A"/><circle cx="716" cy="845" r="11" fill="#2D0A27"/><text x="800" y="878" font-family="Inter,Arial,sans-serif" font-weight="900" font-size="78" text-anchor="middle" fill="#2D0A27">%</text></g></svg>')


def ancora_oferta(oid):
    return "of-" + "".join(c if c.isalnum() else "-" for c in str(oid)).strip("-")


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


AVISO_AMAZON = "Vale o preço na Amazon na hora da compra."


def eh_amazon(loja):
    return "amazon" in (loja or "").lower()


def hora_fmt(h):
    """'11:24' -> '11h24'; qualquer outra coisa -> ''."""
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", h or "")
    return f"{int(m.group(1)):02d}h{m.group(2)}" if m else ""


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
        if not a.get("criadoEm"):
            continue
        ate = iso(a["criadoEm"]) + PRAZO_SITE
        if ate < agora:
            continue
        preco = k.get("preco") or a.get("preco")
        med, rotulo = base_comparacao(a)
        if not (preco and med and preco < med):
            continue
        link = link_seguro(k.get("link") or a.get("link"))
        if not link:
            continue
        # 29/11/2026, pedido da usuária: na Amazon, a nota mostra também a hora em que a rotina leu o preço
        # (kit.conferidoHora, "HH:MM" de Brasília) e o aviso da Amazon (contrato de associados, Licença 2(i)).
        amazon = eh_amazon(a.get("loja"))
        conferido = iso(k.get("criadoEm") or a.get("criadoEm")).astimezone(BRT).strftime("%d/%m")
        hora = hora_fmt(k.get("conferidoHora")) if amazon else ""
        if hora:
            conferido += f" às {hora}"
        out.append({
            "id": a["id"], "titulo": titulo(a), "sub": subtitulo(a), "loja": loja_curta(a.get("loja")),
            "categoria": nome_categoria(a.get("categoria")),
            "preco": preco, "mediana": med, "rotulo": rotulo, "desconto": round((1 - preco / med) * 100),
            "link": link, "afiliado": bool(k.get("afiliado")),
            "foto": k.get("vitrineFoto") or "", "fala": k.get("fala") or "",
            "conferido": conferido, "amazon": amazon,
            "verdade": VERDADE.get(k.get("verdade")) if k.get("bf") else "",
            "kitEm": k.get("criadoEm") or a.get("criadoEm") or "", "noArAte": ate.isoformat(),
        })
    out.sort(key=lambda o: o["kitEm"], reverse=True)
    return out


def agrupar(ofertas):
    """Categorias com mais ofertas primeiro; no empate, ordem alfabética. Dentro, a ordem de `ofertas`."""
    grupos = {}
    for o in ofertas:
        grupos.setdefault(o["categoria"], []).append(o)
    return sorted(grupos.items(), key=lambda kv: (-len(kv[1]), kv[0]))


def norm_busca(*partes):
    """Texto de busca (05/12/2026): minúsculas, sem acento e sem pontuação, igual ao nb() do JS das páginas."""
    import unicodedata
    s = unicodedata.normalize("NFKD", " ".join(p or "" for p in partes)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def ancora(nome):
    import unicodedata
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return "cat-" + "".join(c if c.isalnum() else "-" for c in s).strip("-")


CSS = """
/* Layout de 28/11/2026 (2ª versão, pedido da usuária: "mais moderno, elegante e chamativo, não uma grade simples de cards").
   Marca mantida (ameixa, lima, lilás, creme, coruja). Topo escuro com o achado do momento em destaque, faixa corrida com os
   descontos, pódio dos maiores descontos e trilhos horizontais por categoria. Texto de leitura 16px; hover só com ponteiro fino;
   movimento desligado para quem pede menos movimento. */
*{box-sizing:border-box;margin:0;padding:0}
:root{--ameixa:#2D0A27;--ameixa2:#4A1A42;--noite:#1E0619;--lima:#D4EE1A;--lilas:#E9B8FF;--creme:#F6F1E9;--creme2:#EDE4D6;
--tinta:#2D0A27;--texto:#4A3A47;--suave:#6E5A69;--claro:#D9CCD5;--linha:rgba(45,10,39,.12);
--ease:cubic-bezier(.2,.8,.2,1);--ease-in:cubic-bezier(.22,1,.36,1);--gut:20px;--max:1240px;
--serif:"Fraunces",Georgia,serif;--disp:"Inter Tight",Inter,system-ui,sans-serif}
@media(min-width:720px){:root{--gut:40px}}
html{background:var(--noite);scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{font-family:Inter,system-ui,sans-serif;font-size:16px;line-height:1.5;color:var(--tinta);background:var(--creme);-webkit-font-smoothing:antialiased;overflow-x:hidden}
a{color:inherit}
img{max-width:100%}
:focus-visible{outline:2px solid var(--ameixa);outline-offset:3px;border-radius:6px}
.hero :focus-visible,.sugira :focus-visible,.rodape :focus-visible,.fita :focus-visible{outline-color:var(--lima)}
.pular{position:absolute;left:var(--gut);top:-80px;z-index:50;background:var(--lima);color:var(--ameixa);font-weight:700;padding:12px 16px;border-radius:10px;text-decoration:none}
.pular:focus{top:12px}
.in{max-width:var(--max);margin:0 auto;padding:0 var(--gut)}
em{font-family:var(--serif);font-style:italic;font-weight:500;letter-spacing:-.01em}

/* ---------- topo ---------- */
.hero{position:relative;color:var(--creme);background:var(--noite);overflow:hidden;isolation:isolate}
.hero:before{content:"";position:absolute;inset:-20% -10% auto auto;width:780px;height:780px;border-radius:50%;
background:radial-gradient(closest-side,rgba(233,184,255,.30),rgba(233,184,255,0));z-index:-1}
.hero:after{content:"";position:absolute;left:-220px;bottom:-260px;width:620px;height:620px;border-radius:50%;
background:radial-gradient(closest-side,rgba(212,238,26,.16),rgba(212,238,26,0));z-index:-1}
.grao{position:absolute;inset:0;z-index:-1;opacity:.22;mix-blend-mode:soft-light;pointer-events:none;
background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
.barra{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:20px 0}
.marca{display:flex;align-items:center;gap:14px;text-decoration:none}
.marca .owl{width:64px;filter:drop-shadow(0 8px 18px rgba(233,184,255,.25))}
.marca .nome{font-family:var(--disp);font-weight:900;font-size:24px;letter-spacing:-.03em;line-height:1}
.marca .nome em{color:var(--lilas);font-weight:400;font-size:1.05em}
@media(min-width:960px){.marca .owl{width:76px}.marca .nome{font-size:28px}}
.owl svg{width:100%;height:auto;display:block}
.redes{display:flex;align-items:center;gap:8px}
.redes a{width:44px;height:44px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;border:1px solid rgba(246,241,233,.22);color:var(--creme);
transition:background-color 160ms var(--ease),border-color 160ms var(--ease),transform 160ms var(--ease)}
.redes a svg{width:19px;height:19px}
.redes a.canal{width:auto;height:44px;border-radius:999px;padding:0 16px 0 5px;gap:10px;background:var(--lima);border-color:transparent;color:var(--ameixa);font-weight:600;font-size:14px;letter-spacing:.01em;text-decoration:none;box-shadow:0 6px 20px -8px rgba(212,238,26,.55)}
.redes a.canal .ic{width:34px;height:34px;border-radius:50%;background:var(--ameixa);color:var(--lima);display:inline-flex;align-items:center;justify-content:center;flex:none}
.redes a.canal .ic svg{width:17px;height:17px}
.redes a.canal .seta{opacity:.55;font-size:13px;margin-left:-2px}
@media(max-width:560px){.redes a.canal span:not(.ic){display:none}.redes a.canal{width:44px;padding:0;justify-content:center;background:transparent;border:1px solid rgba(212,238,26,.6);box-shadow:none}.redes a.canal .ic{width:32px;height:32px;background:var(--lima);color:var(--ameixa)}}
.palco{display:grid;gap:40px;padding:32px 0 64px;align-items:center}
@media(min-width:960px){.palco{grid-template-columns:1.1fr .9fr;gap:56px;padding:12px 0 56px}}
.chamada .bf b{font-weight:inherit}
.chamada .bf em{font-family:inherit;font-style:normal;font-weight:inherit;letter-spacing:0}
.chamada .bf{display:inline-flex;align-items:center;gap:10px;background:rgba(212,238,26,.12);border:1px solid rgba(212,238,26,.4);color:var(--lima);
font-weight:700;font-size:14px;padding:8px 14px 8px 10px;border-radius:999px}
.chamada .bf i{width:8px;height:8px;border-radius:50%;background:var(--lima);box-shadow:0 0 0 0 rgba(212,238,26,.6);animation:pulsa 1.8s infinite}
.chamada .bf span{color:var(--creme);font-weight:600;font-variant-numeric:tabular-nums}
.chamada .natal{display:inline-flex;align-items:center;gap:10px;background:#C8102E;border:1px solid #E8B84A;color:#FFF6E5;font-weight:700;font-size:14px;padding:8px 14px 8px 12px;border-radius:999px}
.chamada .natal b{color:#E8B84A;font-weight:900}
.chamada .natal span{color:#FFF6E5;font-weight:600}
.chamada .natal+h1,.chamada .bf+h1{margin-top:22px}
@keyframes pulsa{70%{box-shadow:0 0 0 10px rgba(212,238,26,0)}100%{box-shadow:0 0 0 0 rgba(212,238,26,0)}}
h1{font-family:var(--disp);font-weight:900;font-size:clamp(52px,8.6vw,118px);line-height:.88;letter-spacing:-.045em;margin-top:22px}
h1 em{display:block;font-weight:400;color:var(--lilas);font-size:.92em;letter-spacing:-.03em;margin-top:.06em}
.chamada p.intro{margin-top:24px;font-size:18px;line-height:1.55;color:var(--claro);max-width:44ch}
.numeros{display:flex;flex-wrap:wrap;gap:12px 32px;margin-top:28px}
.numeros div{display:flex;flex-direction:column}
.numeros b{font-family:var(--disp);font-weight:900;font-size:34px;line-height:1;letter-spacing:-.03em;color:var(--creme);font-variant-numeric:tabular-nums}
.numeros b.lima{color:var(--lima)}
.numeros span{font-size:14px;color:var(--claro);margin-top:6px}
.acoes{display:flex;flex-wrap:wrap;gap:12px;margin-top:32px}
.bt{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:52px;padding:0 26px;border-radius:999px;font-weight:700;font-size:16px;text-decoration:none;border:0;cursor:pointer;font-family:inherit;
transition:background-color 160ms var(--ease),transform 160ms var(--ease),border-color 160ms var(--ease),color 160ms var(--ease)}
.bt.lima{background:var(--lima);color:var(--ameixa)}
.bt.contorno{border:1.5px solid rgba(246,241,233,.35);color:var(--creme)}
.bt.escuro{background:var(--ameixa);color:var(--creme)}
.bt:active{transform:translateY(1px) scale(.985);transition-duration:90ms}

/* achado do momento */
.destaque{position:relative;border-radius:32px;background:linear-gradient(160deg,#F9F4EC 0%,#EBDDF0 100%);color:var(--tinta);padding:24px;
box-shadow:0 40px 80px -30px rgba(0,0,0,.55),0 0 0 1px rgba(255,255,255,.06);transform:rotate(-1.2deg)}
@media(min-width:960px){.destaque{padding:22px 26px;max-width:460px;justify-self:end;width:100%}}
.destaque .rot{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:13px;font-weight:700;letter-spacing:.02em}
.destaque .rot span:first-child{background:var(--ameixa);color:var(--lima);padding:6px 12px;border-radius:999px}
.destaque .rot span:last-child{color:var(--suave);font-weight:600}
.destaque .foto{display:block;position:relative;aspect-ratio:4/3;margin:12px 0 6px}
@media(min-width:960px){.destaque .foto{aspect-ratio:auto;height:clamp(150px,26vh,250px)}}
.destaque .foto:before{content:"";position:absolute;top:4%;bottom:4%;left:50%;aspect-ratio:1;transform:translateX(-50%);border-radius:50%;background:#fff;box-shadow:inset 0 -20px 40px rgba(45,10,39,.05)}
.destaque .foto img{position:absolute;top:10%;left:0;right:0;margin:auto;width:70%;height:80%;object-fit:contain;filter:drop-shadow(0 24px 24px rgba(45,10,39,.18));transition:transform 700ms var(--ease)}
.destaque .foto.sem svg{position:absolute;inset:14% 30%;width:40%;height:auto}
.carimbo{position:absolute;right:-10px;top:70px;width:100px;height:100px;border-radius:50%;background:var(--lima);color:var(--ameixa);display:flex;flex-direction:column;align-items:center;justify-content:center;
transform:rotate(12deg);font-family:var(--disp);box-shadow:0 12px 24px -8px rgba(45,10,39,.35);z-index:1}
.carimbo b{font-weight:900;font-size:32px;line-height:.9;letter-spacing:-.04em}
.carimbo span{font-size:12px;font-weight:700;margin-top:4px}
.destaque h2{font-family:var(--disp);font-weight:800;font-size:clamp(22px,1.9vw,26px);line-height:1.08;letter-spacing:-.02em}
.destaque .sub{margin-top:6px;color:var(--texto);font-size:16px}
.destaque .linha-preco{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-top:12px}
.destaque .preco{font-family:var(--disp);font-weight:900;font-size:clamp(36px,3.6vw,46px);line-height:.9;letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.destaque .bt{width:100%;margin-top:14px;min-height:48px}
.destaque .nota{margin-top:8px}
@media(min-width:960px){h1{font-size:clamp(52px,7.4vw,104px);margin-top:18px}.chamada p.intro{margin-top:18px}.numeros{margin-top:22px}.acoes{margin-top:24px}}

/* faixa corrida */
.fita{background:var(--lima);color:var(--ameixa);overflow:hidden;border-block:1px solid rgba(45,10,39,.15)}
.fita .trilho-fita{display:flex;width:max-content;animation:corre 60s linear infinite}
.fita:hover .trilho-fita{animation-play-state:paused}
.fita ul{display:flex;list-style:none}
.fita li{display:flex;align-items:center;white-space:nowrap}
.fita li a{display:flex;align-items:center;gap:10px;padding:14px 22px;font-weight:700;font-size:15px;text-decoration:none;border-radius:999px}
.fita li a:hover{text-decoration:underline;text-underline-offset:4px}
.fita li b{font-family:var(--disp);font-weight:900;font-size:18px;font-variant-numeric:tabular-nums}
.fita li:after{content:"✦";opacity:.5}
@keyframes corre{to{transform:translateX(-50%)}}

/* menu de categorias */
.cats{position:sticky;top:0;z-index:20;background:rgba(246,241,233,.86);backdrop-filter:saturate(1.4) blur(14px);-webkit-backdrop-filter:saturate(1.4) blur(14px);border-bottom:1px solid var(--linha)}
.cats .in{display:flex;align-items:center;gap:8px 12px;padding-top:12px;padding-bottom:12px}
.cats .chips{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;flex:1}
.cats .chips::-webkit-scrollbar{display:none}
@media(max-width:699px){.cats .in{flex-direction:column;align-items:stretch;padding-top:10px;padding-bottom:10px}}

/* busca (05/12/2026, pedido da usuária: "campo de busca no site público") */
.busca{position:relative;flex:none;width:300px}
@media(max-width:699px){.busca{width:100%}}
.busca svg{position:absolute;left:16px;top:50%;width:20px;height:20px;margin-top:-10px;fill:none;stroke:var(--suave);stroke-width:2;stroke-linecap:round;pointer-events:none}
.busca input{width:100%;height:44px;border-radius:999px;border:1px solid var(--linha);background:#fff;font:500 16px Inter,system-ui,sans-serif;color:var(--tinta);padding:0 48px 0 46px;-webkit-appearance:none;appearance:none}
.busca input::placeholder{color:var(--suave)}
.busca input::-webkit-search-cancel-button{display:none}
.busca input:focus{outline:2px solid var(--ameixa);outline-offset:1px;border-color:transparent}
.busca .limpa{position:absolute;right:4px;top:4px;width:36px;height:36px;border-radius:50%;border:0;background:var(--creme2);color:var(--tinta);font-size:20px;line-height:1;cursor:pointer}
.busca-st{padding-top:32px}
.busca-st p{font-size:16px;color:var(--texto)}
.busca-st p b{color:var(--tinta)}
.busca-st button.lk{background:none;border:0;font:inherit;color:var(--tinta);font-weight:700;text-decoration:underline;text-underline-offset:3px;cursor:pointer;min-height:44px;padding:0 4px}
.busca-vazio{display:flex;gap:20px;align-items:center;background:#fff;border:1px solid var(--linha);border-radius:20px;padding:24px;margin-top:8px}
.busca-vazio .owl{flex:none;width:72px}.busca-vazio .owl svg{width:100%;height:auto;display:block}
.busca-vazio h2{font-family:var(--disp);font-weight:900;font-size:24px;line-height:1.1;letter-spacing:-.02em}
.busca-vazio p{margin-top:6px}.busca-vazio .bt{margin-top:16px}
@media(max-width:520px){.busca-vazio{flex-direction:column;align-items:flex-start}}
.buscando .podio{display:none}
.buscando section.cat{padding-top:40px}
.cats a{flex:none;text-decoration:none;font-size:15px;font-weight:600;padding:0 16px;border-radius:999px;min-height:44px;display:inline-flex;align-items:center;gap:8px;color:var(--tinta);
transition:background-color 150ms var(--ease),color 150ms var(--ease)}
.cats a span{font-size:13px;font-weight:700;min-width:24px;height:24px;padding:0 6px;border-radius:999px;background:var(--creme2);display:inline-flex;align-items:center;justify-content:center;font-variant-numeric:tabular-nums}
.cats a.sug{background:var(--ameixa);color:var(--creme)}

/* pódio */
.podio{padding-top:72px;padding-bottom:8px}
.cab{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap}
.cab h2{font-family:var(--disp);font-weight:900;font-size:clamp(34px,4.4vw,60px);line-height:.95;letter-spacing:-.04em}
.cab h2 em{color:var(--ameixa2)}
.cab p{color:var(--suave);font-size:15px;max-width:36ch}
.podio ol{list-style:none;display:grid;gap:16px;margin-top:32px}
@media(min-width:860px){.podio ol{grid-template-columns:repeat(3,1fr);gap:20px}}
.lugar{position:relative;display:grid;grid-template-columns:96px 1fr;gap:16px;align-items:center;background:#fff;border-radius:24px;padding:16px 20px 16px 16px;text-decoration:none;border:1px solid var(--linha);overflow:hidden;
transition:transform 200ms var(--ease),box-shadow 200ms var(--ease)}
@media(min-width:860px){.lugar{grid-template-columns:1fr;padding:24px;align-items:start}}
.lugar .n{position:absolute;right:16px;top:4px;font-family:var(--disp);font-weight:900;font-size:72px;line-height:1;letter-spacing:-.05em;color:transparent;-webkit-text-stroke:1.5px rgba(45,10,39,.18)}
@media(min-width:860px){.lugar .n{font-size:120px;right:20px;top:0}}
.lugar .ft{aspect-ratio:1;border-radius:18px;background:var(--creme);position:relative;overflow:hidden}
@media(min-width:860px){.lugar .ft{width:58%;border-radius:50%}}
.lugar .ft img{position:absolute;inset:12%;width:76%;height:76%;object-fit:contain}
.lugar .ft.sem svg{position:absolute;inset:20%;width:60%;height:auto}
.lugar .pct{display:inline-block;background:var(--lima);font-family:var(--disp);font-weight:900;font-size:15px;padding:4px 10px;border-radius:999px;font-variant-numeric:tabular-nums}
@media(min-width:860px){.lugar .pct{margin-top:16px;font-size:17px}}
.lugar h3{font-family:var(--disp);font-weight:800;font-size:19px;line-height:1.15;letter-spacing:-.015em;margin-top:8px}
.lugar .pr{font-family:var(--disp);font-weight:900;font-size:26px;letter-spacing:-.03em;margin-top:6px;font-variant-numeric:tabular-nums}
.lugar .pr small{font-family:Inter,sans-serif;font-weight:500;font-size:14px;color:var(--suave);letter-spacing:0;margin-left:6px}

/* categorias em trilhos */
section.cat{padding-top:72px;scroll-margin-top:72px}
.cab .ctrl{display:flex;gap:8px}
.cab .ctrl button{width:48px;height:48px;border-radius:50%;border:1.5px solid var(--linha);background:#fff;color:var(--tinta);font-size:20px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;
transition:background-color 150ms var(--ease),border-color 150ms var(--ease),opacity 150ms var(--ease)}
.cab .ctrl button:disabled{opacity:.35;cursor:default}
@media(hover:none){.cab .ctrl{display:none}}
.cab .qtd{font-family:Inter,sans-serif;font-size:15px;font-weight:600;color:var(--suave);letter-spacing:0;margin-left:10px;vertical-align:.35em}
.trilho{display:flex;gap:16px;overflow-x:auto;scroll-snap-type:x mandatory;scroll-padding-inline:var(--gut);padding:28px var(--gut) 12px;margin-top:4px;scrollbar-width:none;
max-width:calc(var(--max) + 0px);margin-inline:auto}
.trilho::-webkit-scrollbar{display:none}
@media(min-width:720px){.trilho{gap:20px}}
.card{flex:none;width:min(78vw,296px);scroll-snap-align:start;display:flex;flex-direction:column;border-radius:28px;background:#fff;border:1px solid var(--linha);overflow:hidden;position:relative;
transition:transform 220ms var(--ease),box-shadow 220ms var(--ease)}

.card{scroll-margin-top:96px;scroll-margin-left:var(--gut)}
.card:target{box-shadow:0 0 0 3px var(--lima),0 0 0 6px var(--ameixa);animation:pisca 1.2s var(--ease) 2}
@keyframes pisca{50%{box-shadow:0 0 0 3px var(--lima),0 0 0 10px rgba(45,10,39,.25)}}

.img{display:block;position:relative;aspect-ratio:5/4;overflow:hidden;background:var(--tom,#F3ECE2)}
.card:nth-child(4n+2){--tom:#F1E3F7}.card:nth-child(4n+3){--tom:#EEF4CE}.card:nth-child(4n+4){--tom:#EAE7F3}
.img img{position:absolute;inset:10%;width:80%;height:80%;object-fit:contain;mix-blend-mode:multiply;transition:transform 600ms var(--ease)}
.img.sem svg{position:absolute;inset:26%;width:48%;height:auto}
.selo{position:absolute;left:14px;top:14px;background:var(--ameixa);color:var(--lima);font-family:var(--disp);font-weight:900;font-size:16px;padding:7px 12px;border-radius:999px;font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.lj{position:absolute;right:14px;top:14px;background:rgba(255,255,255,.85);backdrop-filter:blur(6px);font-size:13px;font-weight:700;padding:6px 10px;border-radius:999px}
.corpo{padding:16px 18px 18px;display:flex;flex-direction:column;flex:1}
h3{font-family:var(--disp);font-weight:800;font-size:19px;line-height:1.15;letter-spacing:-.015em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}
.sub{font-size:14px;color:var(--texto);margin-top:4px;line-height:1.4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.img .verdade{position:absolute;left:14px;bottom:12px;margin:0;box-shadow:0 4px 12px -6px rgba(45,10,39,.4)}
.verdade{display:inline-flex;gap:6px;margin-top:10px;background:var(--lilas);color:var(--ameixa);font-size:13px;font-weight:700;padding:5px 10px;border-radius:10px;align-self:flex-start;line-height:1.3}
.precos{display:flex;flex-direction:column;gap:2px;margin-top:auto;padding-top:14px;border-top:1px solid var(--linha);margin-top:auto}
.corpo .fala+.precos,.corpo .sub+.precos,.corpo h3+.precos,.corpo .verdade+.precos{margin-top:14px}
.preco{font-family:var(--disp);font-weight:900;font-size:34px;letter-spacing:-.04em;line-height:1;font-variant-numeric:tabular-nums;white-space:nowrap}
.costuma{font-size:14px;color:var(--suave);line-height:1.3}
.costuma b{font-weight:700;color:var(--texto);font-variant-numeric:tabular-nums;white-space:nowrap}
.fala{margin-top:10px;font-family:var(--serif);font-style:italic;font-size:15px;line-height:1.35;color:var(--ameixa2);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.7em}
.corpo .bt{margin-top:14px;width:100%;min-height:46px;font-size:15px}
.nota{font-size:12.5px;color:var(--suave);margin-top:10px;line-height:1.4}

.vazio{margin:72px auto 0;max-width:640px;text-align:center;padding:0 var(--gut)}
.vazio svg{width:110px;height:auto}
.vazio h2{margin-top:16px;font-family:var(--disp);font-weight:900;font-size:36px;letter-spacing:-.03em}
.vazio p{margin:10px auto 0;font-size:17px;color:var(--texto);max-width:48ch}
.vazio .bt{margin-top:24px}

/* sugestão */
.escolar{margin:96px auto 0;max-width:var(--max);background:var(--lima);color:var(--ameixa);border-radius:36px;padding:36px var(--gut);display:grid;gap:24px;align-items:center;position:relative;overflow:hidden;isolation:isolate;scroll-margin-top:72px}
@media(min-width:720px){.escolar{margin-inline:var(--gut);padding:48px 56px}}
@media(min-width:1320px){.escolar{margin-inline:auto}}
@media(min-width:900px){.escolar{grid-template-columns:1.3fr 1fr;gap:48px}}
.escolar .esc-selo{display:inline-block;font-size:13px;font-weight:700;background:var(--ameixa);color:var(--lima);border-radius:999px;padding:4px 12px}
.escolar h2{font-family:var(--disp);font-weight:900;font-size:clamp(34px,4.2vw,54px);letter-spacing:-.04em;line-height:.95;margin-top:14px}
.escolar h2 em{font-weight:400}
.escolar p{margin-top:14px;font-size:17px;line-height:1.55;max-width:48ch}
.escolar ul{list-style:none;display:grid;gap:10px}
.escolar li{background:rgba(255,255,255,.55);border-radius:16px;padding:12px 16px;font-size:15px;font-weight:600;display:flex;gap:10px;align-items:center}
.escolar li b{font-family:var(--disp);font-weight:900;font-size:20px;min-width:28px}
.escolar .bt{margin-top:22px}
.escolar+.sugira{margin-top:32px}
.sugira{margin:96px auto 0;max-width:var(--max);background:var(--ameixa);color:var(--creme);border-radius:36px;padding:40px var(--gut);scroll-margin-top:72px;display:grid;gap:32px;position:relative;overflow:hidden;isolation:isolate}
@media(min-width:720px){.sugira{margin-inline:var(--gut);padding:56px}}
@media(min-width:1320px){.sugira{margin-inline:auto}}
@media(min-width:900px){.sugira{grid-template-columns:1fr 1.1fr;gap:64px;align-items:start}}
.sugira:before{content:"";position:absolute;right:-160px;top:-160px;width:420px;height:420px;border-radius:50%;background:radial-gradient(closest-side,rgba(212,238,26,.22),rgba(212,238,26,0));z-index:-1}
.sugira h2{font-family:var(--disp);font-weight:900;font-size:clamp(36px,4.4vw,58px);letter-spacing:-.04em;line-height:.95}
.sugira h2 em{color:var(--lilas);font-weight:400}
.sugira p{margin-top:16px;font-size:17px;line-height:1.55;color:var(--claro);max-width:44ch}
.sugira .owlz{width:120px;margin-top:28px}
.passos{list-style:none;counter-reset:p;margin:28px 0 0;padding:0;display:grid;gap:14px;max-width:44ch}
.passos li{counter-increment:p;display:grid;grid-template-columns:36px 1fr;gap:14px;align-items:center;font-size:16px;line-height:1.5;color:var(--claro)}
.passos li:before{content:counter(p);width:36px;height:36px;border-radius:50%;background:var(--lima);color:var(--ameixa);font-family:var(--disp);font-weight:900;font-size:17px;display:grid;place-items:center}
.passos b{color:var(--creme);font-weight:700}
.sg-cartao{background:rgba(246,241,233,.06);border:1px solid rgba(246,241,233,.14);border-radius:28px;padding:24px}
@media(min-width:720px){.sg-cartao{padding:32px}}
.sg-mais summary{cursor:pointer;list-style:none;font-size:15px;font-weight:600;color:var(--creme);display:inline-flex;align-items:center;gap:8px;min-height:44px}
.sg-mais summary::-webkit-details-marker{display:none}
.sg-mais summary:before{content:"+";width:24px;height:24px;border-radius:50%;border:1.5px solid rgba(246,241,233,.4);display:grid;place-items:center;font-size:16px;line-height:1}
.sg-mais[open] summary:before{content:"–"}
.sg-mais summary span{color:var(--claro);font-weight:400}
.sg-mais summary:focus-visible{outline:2px solid var(--lima);outline-offset:4px;border-radius:8px}
.sg-mais .campo{margin-top:10px}
.sugira .status:empty{display:none}
@media(max-width:899px){.sugira .sg-intro .owlz{display:none}}
.meu{background:#fff;color:var(--ameixa);border-radius:16px;padding:16px;margin:12px 0}.meu p{margin:0 0 8px;color:var(--ameixa);max-width:none;font-size:15px;font-weight:400}
.meu-l a{font-weight:700;overflow-wrap:anywhere;color:var(--ameixa)}.meu .meu-n{font-size:13px;color:var(--texto);margin-top:10px}
.meus{margin:0 0 20px}.meus a{display:inline-flex;align-items:center;gap:6px;min-height:40px;padding:8px 16px;border:1.5px solid var(--lima);border-radius:999px;color:var(--lima);font-weight:700;font-size:15px;text-decoration:none}.meus a:hover{background:rgba(212,238,26,.12)}
.sugira form{display:grid;gap:18px}
.sugira .campo{display:grid;gap:8px}
.sugira .sg-intro>p{font-size:18px}
.sugira label{font-size:15px;font-weight:600}
.sugira .dica{font-size:14px;color:var(--claro);margin-top:-4px}
.sugira input,.sugira textarea{font:inherit;font-size:16px;color:var(--creme);background:rgba(246,241,233,.07);border:1.5px solid rgba(246,241,233,.2);border-radius:16px;padding:14px 16px;min-height:52px;width:100%;
transition:border-color 140ms var(--ease),box-shadow 140ms var(--ease),background-color 140ms var(--ease)}
.sugira input::placeholder,.sugira textarea::placeholder{color:rgba(217,204,213,.6)}
.sugira textarea{min-height:112px;resize:vertical}
.sugira input:focus,.sugira textarea:focus{outline:none;border-color:var(--lima);background:rgba(246,241,233,.1);box-shadow:0 0 0 4px rgba(212,238,26,.18)}
.sugira [aria-invalid=true]{border-color:#FFB4A8}
.sugira .erro-campo{font-size:14px;font-weight:600;color:#FFD1C9}
.sugira .bt{width:100%}
.sugira .aviso{font-size:14px;color:var(--claro);line-height:1.5}
.sugira .status{font-size:15px;font-weight:600;color:var(--lima);min-height:1.5em}
.sugira .ok{background:var(--lima);color:var(--ameixa);border-radius:20px;padding:24px;font-weight:600;line-height:1.5;display:grid;gap:10px}
.sugira .ok p{color:var(--ameixa);margin-top:0;max-width:none;font-size:16px}
.sugira .ok .ok-t{font-family:var(--disp);font-weight:900;font-size:26px !important;letter-spacing:-.02em;line-height:1.1}
.sugira .ok .ok-canal{font-weight:700;margin-top:4px}
.sugira .ok .bt{margin-top:8px;width:100%}.sugira .ok .bt svg{width:20px;height:20px}
.oculto{display:none!important}

/* rodapé */
.rodape{margin-top:96px;background:var(--noite);color:var(--claro)}
.rodape .in:first-child{padding-top:48px;padding-bottom:32px;display:flex;align-items:center;justify-content:space-between;gap:24px;flex-wrap:wrap}
.assina-bloco{display:flex;align-items:center;gap:16px}
.rodape .owlr{width:72px}.rodape .owlr svg{width:100%;height:auto;display:block}
.rodape .assina{font-family:var(--disp);font-weight:900;font-size:clamp(34px,4vw,52px);line-height:.95;letter-spacing:-.04em;color:var(--creme)}
.rodape .assina em{color:var(--lima);font-weight:400}
.miudo{font-size:12px;line-height:1.6;color:rgba(217,204,213,.65);padding-top:16px;padding-bottom:28px;border-top:1px solid rgba(246,241,233,.08)}
.miudo a{color:inherit;text-underline-offset:3px}

@media(max-width:600px){
.marca{white-space:nowrap;gap:8px}.marca .owl{width:46px}.marca .nome{font-size:18px}
.barra{gap:8px}.barra .redes{gap:4px}.barra .redes a{width:36px!important;height:36px!important}.barra .redes a svg{width:16px;height:16px}
.redes{gap:6px}.barra .redes a{width:40px;height:40px}
.chamada .bf{font-size:13px;white-space:nowrap}.bfc{display:none}
.chamada .natal{font-size:13px}.chamada .natal span{display:none}
h1{margin-top:18px}
.chamada p.intro{font-size:17px;margin-top:18px}
.numeros{display:grid;grid-template-columns:repeat(3,auto);justify-content:start;gap:8px 24px;margin-top:22px}.numeros b{font-size:28px}.numeros span{font-size:13px}
.acoes{flex-wrap:nowrap;gap:8px;margin-top:24px}.acoes .bt{flex:1;padding:0 14px;font-size:15px;min-height:50px}
.palco{gap:32px;padding:16px 0 48px}
.destaque{transform:none;border-radius:26px;padding:20px}.entra .destaque{animation-name:sobe}
.carimbo{width:92px;height:92px;top:64px;right:-6px}.carimbo b{font-size:28px}
.podio,section.cat{padding-top:56px}}
/* hover só com ponteiro fino */
@media(hover:hover) and (pointer:fine){
.card:hover{transform:translateY(-4px);box-shadow:0 24px 40px -24px rgba(45,10,39,.35)}
.card:hover .img img,.destaque .foto:hover img{transform:scale(1.05) rotate(-1deg)}
.lugar:hover{transform:translateY(-3px);box-shadow:0 20px 36px -24px rgba(45,10,39,.35)}
.bt.lima:hover{background:#E2F74A;transform:translateY(-1px)}
.bt.escuro:hover{background:#4A2443;transform:translateY(-1px)}
.bt.contorno:hover{border-color:var(--lima);color:var(--lima)}
.redes a:hover{border-color:var(--lilas);transform:translateY(-1px)}
.redes a.canal:hover{background:#E2F74A}
.cats a:hover{background:var(--creme2)}
.cats a.sug:hover{background:var(--ameixa2)}
.cab .ctrl button:not(:disabled):hover{background:var(--ameixa);color:var(--creme);border-color:var(--ameixa)}}

/* entrada do topo */
@keyframes sobe{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
@keyframes chega{from{opacity:0;transform:rotate(2deg) translateY(30px) scale(.97)}to{opacity:1;transform:rotate(-1.2deg)}}
.entra h1{animation:sobe 800ms var(--ease-in) both}
.entra .bf,.entra .natal{animation:sobe 600ms var(--ease-in) both}
.entra .intro{animation:sobe 600ms var(--ease-in) 120ms both}
.entra .numeros{animation:sobe 600ms var(--ease-in) 200ms both}
.entra .acoes{animation:sobe 600ms var(--ease-in) 260ms both}
.entra .destaque{animation:chega 1000ms var(--ease-in) 180ms both}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation:none!important;transition-property:color,background-color,border-color,opacity!important;scroll-behavior:auto!important}
.card:hover,.lugar:hover,.bt:hover,.bt:active,.redes a:hover{transform:none!important}.card:hover .img img,.destaque .foto:hover img{transform:none!important}
.fita .trilho-fita{width:auto;flex-wrap:wrap}.fita ul[aria-hidden]{display:none}}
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
    out = []
    for c, u, i, t in itens:
        if c:
            out.append(f'<a class="{c}" href="{u}" rel="noopener" target="_blank" aria-label="{t}"><span class="ic">{ICONES[i]}</span><span>Canal no WhatsApp</span><span class="seta" aria-hidden="true">↗</span></a>')
        else:
            out.append(f'<a href="{u}" rel="noopener" target="_blank" aria-label="{t}" title="{t}">{ICONES[i]}</a>')
    return "".join(out)


def sugestao_html(form):
    """Formulário de sugestão. `form` = {"acao": URL formResponse do Google Forms, "campos": {"produto": "entry.X", ...}}.
    Sem configuração, a seção mostra só o convite para mandar pelo Instagram."""
    topo = f"""<div class="sg-intro"><h2>Sugira um produto <em>pra coruja vigiar</em></h2>
<p>Tem algo que você quer comprar? Mande o link e a coruja passa a vigiar o preço pra você.</p>
<ol class="passos"><li><span><b>Cole o link</b> do produto, de qualquer loja.</span></li><li><span><b>A coruja confere</b> os preços duas vezes por dia, nas lojas brasileiras.</span></li><li><span><b>Você acompanha</b> na sua página o preço de hoje, o histórico e as promoções.</span></li></ol>
<div class="owlz">{OWL_ETIQUETA}</div></div>"""
    if not (form and form.get("acao") and form.get("campos", {}).get("produto")):
        return f"""<section class="sugira" id="sugira">{topo}
<div><a class="bt lima" href="{INSTAGRAM}" rel="noopener" target="_blank">Mandar no Instagram ↗</a></div></section>"""
    c = form["campos"]
    link = (f'<div class="campo"><label for="sg-link">Link de referência do produto</label><p class="dica" id="sg-link-dica">Cole o link do produto em qualquer loja, para eu saber exatamente qual é.</p>'
            f'<input id="sg-link" name="{e(c["link"])}" type="url" inputmode="url" maxlength="500" placeholder="https://" aria-required="true" aria-describedby="sg-link-dica sg-link-erro">'
            f'<p class="erro-campo oculto" id="sg-link-erro">Cole o link do produto, começando com https://.</p></div>') if c.get("link") else ""
    cod_in = f'<input type="hidden" name="{e(c["codigo"])}" data-codigo>' if c.get("codigo") else ""
    meu_link = ('<div class="meu oculto" data-meu><p>Este é o seu link. Nele você acompanha os produtos que pediu: o preço de hoje em cada loja, o histórico e se está em promoção.</p>'
                '<p class="meu-l"><a data-meu-a href="#"></a></p><button class="bt escuro" type="button" data-meu-copiar>Copiar link</button>'
                '<p class="meu-n">Guarde o link: ele não tem seu nome e é a única forma de entrar. Neste navegador ele fica salvo, e suas próximas sugestões vão para a mesma lista. '
                'A página aparece depois da próxima atualização do site (por volta das 12h e das 22h).</p></div>') if c.get("codigo") else ""
    ver_meus = '<p class="meus oculto" data-meus><a href="#">Ver seus pedidos <span aria-hidden="true">→</span></a></p>' if c.get("codigo") else ""
    return f"""<section class="sugira" id="sugira">{topo}
<div class="sg-cartao">{ver_meus}<form data-sugestao action="{e(form["acao"])}" method="POST" target="envio-sugestao" novalidate>
{link}<details class="sg-mais"><summary>Adicionar detalhes <span>(opcional)</span></summary><div class="campo"><label for="sg-produto">Quer explicar melhor?</label><p class="dica" id="sg-produto-dica">Tamanho, cor, voltagem ou o que fizer diferença.</p>
<textarea id="sg-produto" name="{e(c["produto"])}" maxlength="500" placeholder="Ex.: o de 4 litros, 127 V" aria-describedby="sg-produto-dica"></textarea></div></details>
{cod_in}
<button class="bt lima" type="submit">Mandar pra coruja vigiar</button>
<p class="status" data-status role="status" aria-live="polite"></p>
<p class="aviso">Não precisa de cadastro. Não peço nome, e-mail nem telefone.</p>
</form>
<div class="ok oculto" data-ok tabindex="-1"><p class="ok-t">Pronto, a coruja já vai vigiar!</p>
{meu_link}<p>Quando o preço cair de verdade, aparece aqui e nas redes.</p>
<p class="ok-canal">No canal do WhatsApp fica fácil acompanhar os itens que eu vigio: cada achado chega direto no seu celular, sem precisar procurar.</p>
<a class="bt escuro" href="{CANAL}" rel="noopener" target="_blank">{ICONES["whatsapp"]}Entrar no canal do WhatsApp</a></div>
<iframe name="envio-sugestao" title="envio" class="oculto"></iframe></div>
<script>(function(){{var f=document.querySelector("[data-sugestao]"),ok=document.querySelector("[data-ok]"),st=document.querySelector("[data-status]");
var ci=f.querySelector("[data-codigo]"),cod=null;function url(c){{return location.origin+"/minha/"+c+"/"}}
try{{cod=localStorage.getItem("coruja.codigo");if(cod&&!/^[a-z2-9]{{10}}$/.test(cod))cod=null}}catch(x){{}}
var vm=document.querySelector("[data-meus]");if(vm&&cod){{vm.querySelector("a").href=url(cod);vm.classList.remove("oculto")}}
function novo(){{var a="23456789abcdefghjkmnpqrstuvwxyz",r=new Uint32Array(10),s="";crypto.getRandomValues(r);for(var i=0;i<10;i++)s+=a[r[i]%a.length];return s}}
function marca(el,ruim){{if(!el)return;var er=document.getElementById(el.id+"-erro");el.setAttribute("aria-invalid",ruim?"true":"false");if(er)er.classList.toggle("oculto",!ruim)}}
f.addEventListener("submit",function(ev){{ev.preventDefault();var p=f.querySelector("#sg-produto"),l=f.querySelector("#sg-link"),erros=[];
if(l){{var v=l.value.trim(),lr=!/^https?:\\/\\/\\S+\\.\\S+/.test(v);marca(l,lr);if(lr)erros.push(l)}}
else{{var pr=!p.value.trim();marca(p,pr);if(pr)erros.push(p)}}
if(erros.length){{st.textContent=erros.length==1?"Falta corrigir 1 campo.":"Faltam corrigir "+erros.length+" campos.";erros[0].focus();return}}
if(ci){{if(!cod){{cod=novo();try{{localStorage.setItem("coruja.codigo",cod)}}catch(x){{}}}}ci.value=cod}}
var b=f.querySelector("button"),t=setTimeout(function(){{st.textContent="Enviando…"}},300);b.disabled=true;
fetch(f.action,{{method:"POST",mode:"no-cors",body:new FormData(f)}}).then(function(){{clearTimeout(t);st.textContent="";f.classList.add("oculto");ok.classList.remove("oculto");
try{{var pd=JSON.parse(localStorage.getItem("coruja.pedidos")||"[]");pd.push({{l:l?l.value.trim().slice(0,500):"",p:p.value.trim().slice(0,140),em:new Date().toISOString()}});localStorage.setItem("coruja.pedidos",JSON.stringify(pd.slice(-20)))}}catch(x){{}}
var m=ok.querySelector("[data-meu]");if(m&&cod){{var a=m.querySelector("[data-meu-a]");a.href=url(cod);a.textContent=url(cod).replace(/^https?:\\/\\//,"");m.classList.remove("oculto");
m.querySelector("[data-meu-copiar]").onclick=function(ev){{var bb=ev.currentTarget,o=bb.textContent;Promise.resolve().then(function(){{return navigator.clipboard.writeText(url(cod))}}).then(function(){{bb.textContent="Link copiado"}},function(){{bb.textContent="Copie o link acima"}}).then(function(){{setTimeout(function(){{bb.textContent=o}},2500)}})}}}}
ok.focus()}})
.catch(function(){{clearTimeout(t);st.textContent="Não consegui enviar agora. O que você escreveu continua aqui; tente de novo em instantes.";b.disabled=false}})}})}})()</script>
</section>"""


def escolar_html():
    """Chamada para a lista escolar (05/12/2026, pedido da usuária): leva à página /lista-escolar/."""
    return """<section class="escolar" id="lista-escolar" aria-labelledby="h-escolar"><div><span class="esc-selo">Novo · volta às aulas</span>
<h2 id="h-escolar">Lista escolar <em>sem garimpo</em></h2>
<p>Mande a lista de material da escola e a coruja mostra onde o pacote sai mais barato, item por item, com os livros. Grátis e sem cadastro.</p>
<a class="bt escuro" href="lista-escolar/">Comparar minha lista →</a></div>
<ul><li><b>1</b>Cole o texto, mande o PDF ou o link</li><li><b>2</b>A coruja pesquisa Kalunga, Magalu, Amazon e mais</li><li><b>3</b>Você vê a loja mais barata e o carrinho pronto</li></ul></section>"""


def rel_de(o):
    return "noopener sponsored" if o["afiliado"] else "noopener"


def foto(o, fotos_ok, classe, extra=""):
    """Link com a foto do produto (ou a coruja, sem foto)."""
    if o["foto"] and o["foto"] in fotos_ok:
        return (f'<a class="{classe}" href="{e(o["link"])}" rel="{rel_de(o)}" target="_blank" tabindex="-1">'
                f'<img src="fotos/{e(fotos_ok[o["foto"]])}" alt="Foto do produto: {e(o["titulo"])}" loading="lazy">{extra}</a>')
    return (f'<a class="{classe} sem" href="{e(o["link"])}" rel="{rel_de(o)}" target="_blank" tabindex="-1" '
            f'aria-label="{e(o["titulo"])}">{OWL}{extra}</a>')


def nota(o):
    return (f'<p class="nota">Preço à vista, sem frete, conferido em {o["conferido"]}. '
            f'{AVISO_AMAZON if o.get("amazon") else "Pode mudar a qualquer momento."}'
            f'{" Link de afiliado." if o["afiliado"] else ""}</p>')


def card(o, fotos_ok, largo=False):
    extra = f'<span class="selo">−{o["desconto"]}%</span><span class="lj">{e(o["loja"])}</span>'
    if o.get("verdade"):
        extra += f'<span class="verdade" title="{e(o["verdade"])}">✓ {e(o["verdade"].split(":")[0])}</span>'
    return f"""<article class="card{' largo' if largo else ''}" id="{ancora_oferta(o["id"])}" data-b="{e(norm_busca(o["titulo"], o["sub"], o["loja"], o["categoria"]))}">{foto(o, fotos_ok, "img", extra)}<div class="corpo">
<h3>{e(o["titulo"])}</h3>{f'<p class="sub">{e(o["sub"])}</p>' if o["sub"] else ''}
{f'<p class="fala">“{e(o["fala"])}”</p>' if o["fala"] else ''}
<div class="precos"><div class="preco">{brl(o["preco"])}</div><div class="costuma">{e(o["rotulo"])} <b>{brl(o["mediana"])}</b></div></div>
<a class="bt escuro" href="{e(o["link"])}" rel="{rel_de(o)}" target="_blank">Ver na {e(o["loja"])} ↗</a>
{nota(o)}
</div></article>"""


def destaque_html(o, fotos_ok):
    carimbo = f'<span class="carimbo" aria-hidden="true"><b>−{o["desconto"]}%</b><span>de desconto</span></span>'
    return f"""<article class="destaque" aria-labelledby="dq-t">{carimbo}
<div class="rot"><span>Achado do momento</span><span>{e(o["loja"])} · {e(o["categoria"])}</span></div>
{foto(o, fotos_ok, "foto")}
<h2 id="dq-t">{e(o["titulo"])}</h2>{f'<p class="sub">{e(o["sub"])}</p>' if o["sub"] else ''}
<div class="linha-preco"><div class="preco">{brl(o["preco"])}</div><div class="costuma">{e(o["rotulo"])} <b>{brl(o["mediana"])}</b></div></div>
<a class="bt escuro" href="{e(o["link"])}" rel="{rel_de(o)}" target="_blank">Ver na {e(o["loja"])} ↗</a>
{nota(o)}
</article>"""


def podio_html(lista, fotos_ok):
    itens = []
    for i, o in enumerate(lista, 2):
        if o["foto"] and o["foto"] in fotos_ok:
            ft = f'<span class="ft"><img src="fotos/{e(fotos_ok[o["foto"]])}" alt="" loading="lazy"></span>'
        else:
            ft = f'<span class="ft sem">{OWL}</span>'
        itens.append(f'<li><a class="lugar" href="{e(o["link"])}" rel="{rel_de(o)}" target="_blank"><span class="n" aria-hidden="true">{i:02d}</span>{ft}'
                     f'<span><span class="pct">−{o["desconto"]}%</span><h3>{e(o["titulo"])}</h3>'
                     f'<p class="pr">{brl(o["preco"])}<small>na {e(o["loja"])}</small></p></span></a></li>')
    return (f'<section class="podio in" aria-labelledby="podio-t"><div class="cab"><h2 id="podio-t">Os maiores <em>descontos</em> agora</h2>'
            f'<p>Comparados com o que esses produtos costumam custar. Toque para ir direto à loja.</p></div><ol>{"".join(itens)}</ol></section>')


def fita_html(ofertas):
    def itens(foco):
        t = "" if foco else ' tabindex="-1"'
        return "".join(f'<li><a href="#{ancora_oferta(o["id"])}"{t}>{e(o["titulo"])} <b>−{o["desconto"]}%</b></a></li>' for o in ofertas[:14])
    return (f'<nav class="fita" aria-label="Maiores descontos"><div class="trilho-fita"><ul>{itens(True)}</ul>'
            f'<ul aria-hidden="true">{itens(False)}</ul></div></nav>')


LUPA_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/></svg>'
BUSCA_CAMPO = (f'<div class="busca" role="search">{LUPA_SVG}<label class="oculto" for="busca">Buscar nos achados</label>'
               '<input id="busca" type="search" placeholder="Buscar produto, marca ou loja" autocomplete="off" enterkeyhint="search" maxlength="60">'
               '<button type="button" class="limpa oculto" data-limpa aria-label="Limpar a busca">×</button></div>')
BUSCA_RES = ('<div class="in busca-st oculto" data-busca-st><p role="status" aria-live="polite" data-busca-n></p>'
             f'<div class="busca-vazio oculto" data-busca-vazio><span class="owl">{OWL_LUPA}</span><div><h2>Nenhum achado com “<span data-busca-q></span>” agora</h2>'
             '<p>Aqui só entra o que caiu de verdade nos últimos 5 dias. Quer que a coruja vigie esse produto pra você?</p>'
             '<a class="bt escuro" href="#sugira" data-busca-sug>Pedir pra coruja vigiar</a></div></div></div>')
# busca instantânea: sem diferenciar acento nem maiúscula; cada palavra digitada precisa ser o começo de uma palavra do título, detalhe, loja ou categoria
BUSCA_JS = r"""<script>(function(){var i=document.getElementById("busca");if(!i)return;var nav=document.querySelector(".cats"),st=document.querySelector("[data-busca-st]"),
n=st.querySelector("[data-busca-n]"),vz=st.querySelector("[data-busca-vazio]"),lp=nav.querySelector("[data-limpa]"),pulou=false;
function nb(t){return String(t||"").normalize("NFD").replace(/[̀-ͯ]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim()}
var secs=[].slice.call(document.querySelectorAll("section.cat")).map(function(s){var c=nav.querySelector('a[href="#'+s.id+'"]');
return{s:s,cards:[].slice.call(s.querySelectorAll(".card")),q:s.querySelector(".qtd"),q0:s.querySelector(".qtd").textContent,c:c,c0:c?c.querySelector("span").textContent:""}});
function filtra(){var t=nb(i.value),ps=t?t.split(" "):[],tot=0;document.body.classList.toggle("buscando",!!t);lp.classList.toggle("oculto",!i.value);
secs.forEach(function(x){var k=0;x.cards.forEach(function(c){var ok=ps.every(function(p){return(" "+c.dataset.b).indexOf(" "+p)>=0});c.classList.toggle("oculto",!ok);if(ok)k++});
tot+=k;x.s.classList.toggle("oculto",!k);if(x.c){x.c.classList.toggle("oculto",!k);x.c.querySelector("span").textContent=t?k:x.c0}
x.q.textContent=t?k+(k==1?" oferta":" ofertas"):x.q0;var tr=x.s.querySelector(".trilho");if(tr){tr.scrollLeft=0;tr.dispatchEvent(new Event("scroll"))}});
st.classList.toggle("oculto",!t);if(!t)return;var q=i.value.trim();
if(tot){n.innerHTML="<b>"+tot+(tot==1?" achado":" achados")+"</b> com “"+q.replace(/[&<>]/g,"")+"” <button type=button class=lk data-limpar>Limpar busca</button>";n.classList.remove("oculto");vz.classList.add("oculto")}
else{n.textContent="";n.classList.add("oculto");vz.querySelector("[data-busca-q]").textContent=q;vz.classList.remove("oculto")}}
function limpa(){i.value="";filtra();i.focus()}
i.addEventListener("input",function(){filtra();if(!pulou&&i.value&&nav.getBoundingClientRect().top>1){pulou=true;nav.scrollIntoView()}});
i.addEventListener("keydown",function(e){if(e.key==="Enter"){e.preventDefault();i.blur()}else if(e.key==="Escape"&&i.value){e.preventDefault();limpa()}});
lp.addEventListener("click",limpa);st.addEventListener("click",function(e){if(e.target.closest("[data-limpar]"))limpa()});
var sg=st.querySelector("[data-busca-sug]");if(sg)sg.addEventListener("click",function(){var d=document.querySelector(".sg-mais"),p=document.getElementById("sg-produto");
if(p&&!p.value){p.value=i.value.trim();if(d)d.open=true}});
try{var b=new URLSearchParams(location.search).get("busca");if(b){i.value=b.slice(0,60);filtra()}}catch(e){}})()</script>"""

TRILHO_JS = """<script>(function(){document.querySelectorAll("[data-trilho]").forEach(function(t){
var s=document.getElementById(t.getAttribute("data-trilho"));if(!s)return;var a=t.querySelector("[data-ant]"),p=t.querySelector("[data-prox]");
function upd(){a.disabled=s.scrollLeft<8;p.disabled=s.scrollLeft+s.clientWidth>=s.scrollWidth-8}
function vai(d){s.scrollBy({left:d*Math.max(280,s.clientWidth*.8),behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"})}
a.addEventListener("click",function(){vai(-1)});p.addEventListener("click",function(){vai(1)});s.addEventListener("scroll",upd,{passive:true});addEventListener("resize",upd);upd()})})()</script>"""


def pagina(ofertas, agora, fotos_ok, form):
    atual = agora.astimezone(BRT).strftime("%d/%m, %Hh%M")
    bf = ""
    if agora < iso(BF_FIM):
        bf = (f'<div class="bf" data-bf><i></i><b class="bft">Black Friday<em class="bfc"> da Coruja</em></b><span data-cd>até segunda, 30/11</span></div>'
              f'<script>(function(){{var f=new Date("{BF_FIM}").getTime(),b=document.querySelector("[data-bf]"),c=document.querySelector("[data-cd]");'
              f'function t(){{var r=f-Date.now();if(r<=0){{b.remove();return}}var d=Math.floor(r/864e5),h=Math.floor(r%864e5/36e5),m=Math.floor(r%36e5/6e4);'
              f'c.textContent="· acaba em "+(d?d+"d ":"")+h+"h "+m+"min"}}t();setInterval(t,30000)}})()</script>')
    if iso(NATAL_INI) <= agora < iso(NATAL_FIM):
        bf += (f'<div class="natal" data-natal><b>✦</b> Natal da Coruja <b>✦</b><span>· presentes e ceia conferidos até 25/12</span></div>'
               f'<script>(function(){{if(Date.now()>=new Date("{NATAL_FIM}").getTime()){{var b=document.querySelector("[data-natal]");if(b)b.remove()}}}})()</script>')
    grupos = agrupar(ofertas)
    por_desc = sorted(ofertas, key=lambda o: (-o["desconto"], o["titulo"]))
    if ofertas:
        top = por_desc[0]
        numeros = (f'<div class="numeros"><div><b>{len(ofertas)}</b><span>{"oferta conferida" if len(ofertas) == 1 else "ofertas conferidas"}</span></div>'
                   f'<div><b class="lima">−{top["desconto"]}%</b><span>maior desconto</span></div>'
                   f'<div><b>{len(grupos)}</b><span>{"categoria" if len(grupos) == 1 else "categorias"}</span></div></div>')
        lado = destaque_html(top, fotos_ok)
        chips = "".join(f'<a href="#{ancora(n)}">{e(n)} <span>{len(lst)}</span></a>' for n, lst in grupos)
        nav = (f'<nav class="cats" aria-label="Busca e categorias"><div class="in">{BUSCA_CAMPO}'
               f'<div class="chips">{chips}<a class="sug" href="lista-escolar/">Lista escolar</a><a class="sug" href="#sugira">Sugerir produto</a></div></div></nav>')
        podio = podio_html(por_desc[1:4], fotos_ok) if len(ofertas) >= 5 else ""
        secoes = []
        for n, lst in grupos:
            a = ancora(n)
            ctrl = ('' if len(lst) < 2 else
                    f'<div class="ctrl" data-trilho="tr-{a}"><button type="button" data-ant aria-label="Ofertas anteriores de {e(n)}">←</button>'
                    f'<button type="button" data-prox aria-label="Próximas ofertas de {e(n)}">→</button></div>')
            com_foto = [o for o in lst if o["foto"] in fotos_ok]
            if len(lst) > 1 and com_foto:
                lst = [com_foto[0]] + [o for o in lst if o is not com_foto[0]]
            cards = "".join(card(o, fotos_ok) for o in lst)
            secoes.append(f'<section class="cat" id="{a}" aria-labelledby="h-{a}"><div class="in"><div class="cab"><h2 id="h-{a}">{e(n)}'
                          f'<span class="qtd">{len(lst)} {"oferta" if len(lst) == 1 else "ofertas"}</span></h2>{ctrl}</div></div>'
                          f'<div class="trilho" id="tr-{a}" tabindex="0" aria-label="Ofertas de {e(n)}">{cards}</div></section>')
        corpo = fita_html(por_desc) + nav + '<main id="ofertas">' + BUSCA_RES + podio + "".join(secoes) + "</main>" + TRILHO_JS + BUSCA_JS
        acoes = '<div class="acoes"><a class="bt lima" href="#ofertas">Ver as ofertas ↓</a><a class="bt contorno" href="#sugira">Sugerir um produto</a></div>'
    else:
        numeros, lado = "", f'<div class="owl" style="max-width:320px;margin:auto">{OWL_CLARA}</div>'
        corpo = f"""<main id="ofertas" class="vazio">{OWL}<h2>A coruja está de olho</h2>
<p>Nenhuma oferta ativa agora. As próximas aparecem aqui assim que eu conferir. Siga o canal do WhatsApp para receber primeiro.</p>
<a class="bt escuro" href="{CANAL}" rel="noopener" target="_blank">Entrar no canal ↗</a></main>"""
        acoes = f'<div class="acoes"><a class="bt lima" href="{CANAL}" rel="noopener" target="_blank">Entrar no canal ↗</a><a class="bt contorno" href="#sugira">Sugerir um produto</a></div>'
    favicon = "data:image/svg+xml," + OWL.replace('aria-hidden="true" ', "").replace("#", "%23").replace('"', "'")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Achados da Coruja · Vigia de Preço</title>
<meta name="description" content="As promoções que a coruja do Vigia de Preço conferiu, por categoria, com link direto para a loja.">
<meta property="og:title" content="Achados da Coruja · Vigia de Preço">
<meta property="og:description" content="Só preço que caiu de verdade. Vigiou, comprou!">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#1E0619">
<link rel="icon" href="{favicon}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Inter+Tight:wght@800;900&family=Fraunces:ital,opsz,wght@1,9..144,400;1,9..144,500&display=swap" rel="stylesheet">
<style>{CSS}</style></head>
<body>
<a class="pular" href="#ofertas">Pular para as ofertas</a>
<header class="hero"><span class="grao" aria-hidden="true"></span><div class="in">
<div class="barra"><a class="marca" href="./"><span class="owl">{OWL_LUPA}</span><span class="nome">Vigia <em>de</em> Preço</span></a>
<nav class="redes" aria-label="Redes da coruja">{redes_html()}</nav></div>
<div class="palco entra"><div class="chamada">{bf}
<h1>Achados <em>da Coruja</em></h1>
<p class="intro">Só entra aqui o que eu vigiei e vi cair de verdade. Toque na oferta e vá direto pra loja.</p>
{numeros}{acoes}</div>
{lado}</div></div></header>
{corpo}
{escolar_html()}
{sugestao_html(form)}
<footer class="rodape"><div class="in"><div class="assina-bloco"><span class="owlr">{OWL_LUPA}</span><p class="assina">Vigiou, <em>comprou.</em></p></div><nav class="redes" aria-label="Redes da coruja no rodapé">{redes_html()}</nav></div>
<p class="miudo in">Links de afiliado: posso ganhar comissão, sem custo extra pra você. Como associado da Amazon, ganho com compras qualificadas. · <a href="avisos.html">Avisos e como comparo os preços</a> · Atualizada em {atual}.</p></footer>
</body></html>
"""


def avisos_html(agora):
    atual = agora.astimezone(BRT).strftime("%d/%m, %Hh%M")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Avisos · Achados da Coruja</title><meta name="robots" content="noindex"><meta name="theme-color" content="#F6F1E9">
<style>body{{font-family:Inter,system-ui,sans-serif;background:#F6F1E9;color:#4A3A47;margin:0;line-height:1.6;font-size:15px}}
main{{max-width:640px;margin:0 auto;padding:40px 20px 64px}}h1{{font-size:20px;color:#2D0A27;margin:0 0 16px}}p{{margin:0 0 12px}}
a{{color:#2D0A27}}</style></head><body><main>
<p><a href="./">← Voltar para os achados</a></p>
<h1>Avisos e como comparo os preços</h1>
<p>Alguns links são de afiliado: se você comprar por eles, posso ganhar uma comissão, sem custo extra pra você. Como associado da Amazon, ganho com compras qualificadas.</p>
<p>“Costuma custar” é a mediana do preço à vista do mesmo produto em outras lojas que conferi. “Já custou” é o maior preço à vista que registrei para o produto desde que comecei a vigiá-lo. Preços sem frete, conferidos na data indicada em cada oferta (nas ofertas da Amazon, também na hora); podem mudar a qualquer momento. Confira na loja antes de comprar.</p>
<p>As sugestões enviadas pelo formulário ficam guardadas numa planilha do Google, usadas só para escolher produtos para vigiar. Não peço dados pessoais.</p>
<p>Atualizada em {atual}.</p>
</main></body></html>
"""


def nao_encontrada_html():
    """404.html (04/12/2026): a Cloudflare Pages serve esta página para qualquer endereço que não existe.
    Motivo: quem acabou de sugerir abre /minha/<código>/ antes da atualização seguinte do site (12h e 22h),
    quando a área ainda não foi gerada; antes, caía na página inicial e parecia que o link não funcionava.
    05/12/2026 (pedido da usuária: "melhore o design dessa página, está fora do nosso padrão"): mesmo visual
    da página /lista-escolar/ (topo noite, marca, cartão creme, passos com bolinha lima, botões em pílula)."""
    from listas import CSS_ENVIO
    favicon = "data:image/svg+xml," + OWL.replace('aria-hidden="true" ', "").replace("#", "%23").replace('"', "'")
    css = CSS_ENVIO + """
.hero{min-height:100vh;min-height:100dvh}
.passos li.feito:before{content:"✓"}
.passos li.feito span{color:var(--creme)}
.passos li.agora:before{background:transparent;color:var(--lima);box-shadow:inset 0 0 0 2px var(--lima)}
.cartao .owl-g{width:96px}
.cartao p{color:var(--texto)}
.cartao .acoes{display:grid;gap:10px}
.cartao .acoes .bt{width:100%}
.lk{background:#fff;border:1.5px solid rgba(45,10,39,.18);border-radius:14px;padding:13px 15px;word-break:break-all;font-weight:700;font-size:15px}
.pend-t{margin-top:28px;font-size:14px;font-weight:600;color:var(--claro)}
.pend{list-style:none;display:grid;gap:8px;margin-top:10px}
.pend li{background:rgba(246,241,233,.07);border:1px solid rgba(246,241,233,.14);border-radius:14px;padding:12px 14px;color:var(--creme);font-weight:600;font-size:15px;display:grid;gap:2px}
.pend li small{color:var(--claro);font-weight:400;font-size:13px}
.oculto{display:none!important}
"""
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Achados da Coruja</title><meta name="robots" content="noindex"><meta name="theme-color" content="#1E0619"><link rel="icon" href="{favicon}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Inter+Tight:wght@900&family=Fraunces:ital,opsz,wght@1,9..144,400;1,9..144,500&display=swap" rel="stylesheet">
<style>{css}</style></head><body>
<header class="hero"><div class="in">
<div class="barra"><a class="marca" href="/"><span class="owl">{OWL_LUPA}</span>Vigia <em>de</em> Preço</a><a class="voltar" href="/" data-voltar>← Ver os achados</a></div>
<div class="palco">
<div id="lista" class="oculto"><h1>Sua lista está <em>a caminho</em></h1>
<p class="intro">Recebi sua lista. A comparação aparece neste endereço na próxima atualização do site, por volta das 12h e das 22h (horário de Brasília). Os preços chegam em até 1 dia.</p>
<ol class="passos"><li class="feito"><span><b>Lista recebida</b></span></li><li class="agora"><span><b>A coruja separa os itens</b> e pesquisa cada um nas lojas</span></li><li><span><b>A comparação aparece aqui</b>: a loja mais barata e o carrinho montado</span></li></ol></div>
<div id="minha" class="oculto"><h1>Sua página está <em>a caminho</em></h1>
<p class="intro">Recebi sua sugestão. A página com os seus pedidos fica pronta neste endereço na próxima atualização do site, por volta das 12h e das 22h (horário de Brasília).</p>
<ol class="passos"><li class="feito"><span><b>Sugestão recebida</b></span></li><li class="agora"><span><b>A coruja confere</b> o produto e começa a vigiar</span></li><li><span><b>Seus pedidos aparecem aqui</b>, com o preço de cada um</span></li></ol><div id="pend" class="oculto"><p class="pend-t">Seus pedidos</p><ul class="pend"></ul></div></div>
<div id="outra"><h1>Página <em>não encontrada</em></h1>
<p class="intro">Este endereço não existe ou saiu do ar. As ofertas mudam ao longo do dia.</p></div>
<div class="cartao">
<div class="owl-g">{OWL_ETIQUETA}</div>
<div id="c-link" class="oculto" style="display:grid;gap:12px"><h2>Guarde este link</h2>
<p class="lk" id="end"></p>
<div class="acoes"><button class="bt esc" type="button" data-copiar>Copiar link</button>
<p class="status" data-status role="status" aria-live="polite"></p></div>
<p>Volte depois desse horário. O link não tem seu nome e é a única forma de entrar.</p>
<div class="acoes"><a class="bt contorno" href="/" data-outro>Ver os achados</a></div></div>
<div id="c-outra" style="display:grid;gap:12px"><h2>Volte para os achados</h2>
<p>Só entra lá o que a coruja vigiou e viu cair de verdade.</p>
<div class="acoes"><a class="bt lima" href="/">Ver os achados de agora</a><a class="bt contorno" href="/lista-escolar/">Comparar minha lista escolar</a></div></div>
</div></div></div></header>
<script>(function(){{var p=location.pathname,l=p.match(/^\/lista\/([a-z2-9]{{10}})\/?$/),m=p.match(/^\/minha\/([a-z2-9]{{10}})\/?$/);if(!l&&!m)return;
var $=function(s){{return document.getElementById(s)}};$("outra").classList.add("oculto");$("c-outra").classList.add("oculto");$("c-link").classList.remove("oculto");
$(l?"lista":"minha").classList.remove("oculto");var url=location.host+(l?"/lista/"+l[1]:"/minha/"+m[1])+"/";$("end").textContent=url;
document.title=(l?"Sua lista está a caminho":"Sua página está a caminho")+" · Achados da Coruja";
if(m){{try{{var pd=JSON.parse(localStorage.getItem("coruja.pedidos")||"[]"),ul=document.querySelector(".pend");pd.forEach(function(x){{if(!x||!x.l)return;var d="";try{{d=new URL(x.l).hostname.replace(/^www\./,"")}}catch(e){{}}
var li=document.createElement("li");li.textContent=x.p||("Produto da "+d);var sm=document.createElement("small");sm.textContent="Primeira conferência em breve";li.appendChild(sm);ul.appendChild(li)}});if(ul.children.length)$("pend").classList.remove("oculto")}}catch(e){{}}}}
if(l){{var o=document.querySelector("[data-outro]");o.href="/lista-escolar/";o.textContent="Mandar outra lista";var v=document.querySelector("[data-voltar]");v.href="/lista-escolar/";v.textContent="← Lista escolar"}}
var st=document.querySelector("[data-status]");document.querySelector("[data-copiar]").onclick=function(){{var t="https://"+url;
(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(function(){{st.textContent="Link copiado. Guarde: é a única forma de voltar aqui."}},function(){{st.textContent="Não deu para copiar sozinho. Copie o link acima."}})}}}})()</script></body></html>
"""


def preparar_fotos(ofertas, pasta_fotos, saida, extras=()):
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
    for f in extras:   # fotos dos produtos das áreas de quem sugere: "item-<itemId>"
        if f in disponiveis and f not in usados:
            nome = f + disponiveis[f].suffix.lower()
            shutil.copyfile(disponiveis[f], destino / nome)
            usados[f] = nome
    for p in destino.iterdir():
        if p.is_file() and p.name not in usados.values():
            p.unlink()
    return usados


def carregar_form():
    cfg = AQUI / "config.json"
    if cfg.exists():
        return json.loads(cfg.read_text(encoding="utf-8")).get("sugestao")
    return None


def carregar_form_lista():
    cfg = AQUI / "config.json"
    if cfg.exists():
        return json.loads(cfg.read_text(encoding="utf-8")).get("lista")
    return None


def gerar(docs, pasta_fotos, saida, agora, form=None, dados_areas=None, form_lista=None):
    ofertas = selecionar(docs, agora)
    Path(saida).mkdir(parents=True, exist_ok=True)
    ids_area = sorted({d["id"] for d in (dados_areas or {}).get("items") or []})
    fotos_ok = preparar_fotos(ofertas, pasta_fotos, saida, ["item-" + i for i in ids_area])
    import areas
    codigos = areas.gerar_areas(dados_areas, saida, agora, {i: fotos_ok["item-" + i] for i in ids_area if "item-" + i in fotos_ok})
    import listas
    cod_listas = listas.gerar_listas(dados_areas, saida, agora, form_lista)
    listas.gerar_envio(form_lista, saida, agora)
    paginas_areas = sorted((p.parent.name, p.read_text(encoding="utf-8")) for p in (Path(saida) / "minha").glob("*/index.html"))
    # páginas das listas sem a linha "Atualizada em" (muda a cada execução), para o hash só mudar com os dados
    paginas_listas = sorted((p.parent.name, re.sub(r"Atualizada em [^.<]*", "", p.read_text(encoding="utf-8"))) for p in (Path(saida) / "lista").glob("*/index.html"))
    html_ = pagina(ofertas, agora, fotos_ok, form)
    (Path(saida) / "index.html").write_text(html_, encoding="utf-8")
    (Path(saida) / "avisos.html").write_text(avisos_html(agora), encoding="utf-8")
    (Path(saida) / "404.html").write_text(nao_encontrada_html(), encoding="utf-8")
    base = json.dumps([{k: o[k] for k in ("id", "preco", "foto", "link", "titulo", "noArAte", "rotulo", "categoria", "conferido")} for o in ofertas]
                      + [{"form": form}, {"fotos": sorted(fotos_ok.values())}, {"layout": hashlib.sha1(Path(__file__).read_bytes()).hexdigest()},
                         {"areas": hashlib.sha1(json.dumps(paginas_areas).encode()).hexdigest()},
                         {"listas": hashlib.sha1(json.dumps(paginas_listas).encode()).hexdigest()}, {"formLista": form_lista},
                         {"geradorListas": hashlib.sha1((AQUI / "listas.py").read_bytes() + (AQUI / "ler_arquivo.js").read_bytes()).hexdigest()}], sort_keys=True)
    return {
        "ofertas": [f'{o["categoria"]} · {o["titulo"]} · {brl(o["preco"])} na {o["loja"]}' for o in ofertas],
        "ids": [o["id"] for o in ofertas],
        "fotos_faltando": sorted({o["foto"] for o in ofertas if o["foto"] and o["foto"] not in fotos_ok}),
        "areas": codigos,
        "listas": cod_listas,
        "hash": hashlib.sha1(base.encode()).hexdigest(),
    }


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(0)
    docs = json.load(open(sys.argv[1], encoding="utf-8"))
    agora = iso(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] else datetime.now(timezone.utc)
    dados_areas = json.load(open(sys.argv[5], encoding="utf-8")) if len(sys.argv) > 5 else None
    resumo = gerar(docs, sys.argv[2], sys.argv[3], agora, carregar_form(), dados_areas, carregar_form_lista())
    print(json.dumps(resumo, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
