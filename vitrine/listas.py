#!/usr/bin/env python3
"""Lista escolar no site (05/12/2026, pedido da usuária: "publique a lista escolar no site para uso de outras pessoas").

Quem visita achadosdacoruja.pages.dev/lista-escolar/ manda a lista de material (texto colado, PDF ou Word lido no
próprio aparelho, ou link de arquivo na nuvem). O navegador sorteia um código de 10 caracteres e a pessoa recebe o
link pessoal achadosdacoruja.pages.dev/lista/<código>/. A tarefa da vitrine separa os itens e grava a lista em
`listas-site` (banco do Vigia); a rodada das 7h45 e 20h45 pesquisa os preços (mesmo motor das listas do casal,
claude/escolar.py) e grava em `listas-site-precos`; este gerador monta a página de cada código.

Entrada (dentro do areas.json da tarefa da vitrine):
  "listasSite":       [{"id", "data": {codigo, nome, itens, linkArquivo, conferirItens, criadoEm, status}}]
  "listasSitePrecos": [{"id", "data": {atualizadoEm, itens: {<itemId>: {base, pesquisadoEm, precos, opcoes, nota, incompleto}}}}]
  "lojas":            o documento config/lojas (nome e carrinho de cada loja)

Regras:
- Código: 10 caracteres de [a-z2-9]; outro formato é ignorado (vira nome de pasta). Lista "[teste]" só em código "teste…".
- A página compara do mesmo jeito que a página do Vigia (claude/escolar.js): numa loja só (ordem justa: o que falta entra
  pelo menor preço das outras lojas) ou em até 2 a 5 lojas; materiais e livros separados; itens vêm marcados e podem ser
  desmarcados; escolha entre opções. Desmarcados, escolhas e o modo ficam só no navegador (localStorage), porque a página
  é estática. Escolha vale com o preço da própria opção.
- Links de afiliada (regra para outras pessoas): Amazon (dp com tag e carrinho por link com AssociateTag), Mercado Livre
  e Magalu comissionados (areas.link_afiliado). Carrinho por link: Amazon (ASIN) e lojas VTEX com `carrinho` em
  config/lojas (sku). Kalunga e as outras: item por item.
- A página não tem nome, @ nem contato, leva noindex e nenhum link público aponta para ela.
- Orçamentos de lojas sem site (05/12/2026, pedido da usuária): na própria página, a pessoa manda o orçamento de uma
  papelaria do bairro (texto colado, PDF ou Word lido no aparelho, ou link da foto na nuvem) pelo mesmo formulário das
  listas, com o nome "orçamento: <loja>" e o código da lista. A tarefa da vitrine (parte L) liga cada linha a um item e
  grava em `listas-site/<id>.orcamentos`. Cada orçamento vira a loja "orc-<id>": entra na comparação, sem link nem
  carrinho. Tirar um orçamento da conta fica só no navegador.
"""
import json, re, unicodedata
from datetime import datetime, timezone
from pathlib import Path

CODIGO = re.compile(r"^[a-z2-9]{10}$")
AMAZON_TAG = "vigiadepre0e9-20"
MAX_ITENS = 150
MAX_ORC = 8
ORC_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


def norm(s):   # igual ao norm() da página do Vigia e do motor escolar.py
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if not ("̀" <= c <= "ͯ")).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def base(it):
    return norm(" | ".join([it.get("descricao") or "", it.get("marca") or "", "exigida" if it.get("exigida") else "", it.get("escolha") or ""]))


def eh_livro(it):   # igual a escEhLivro()
    if it.get("tipo") == "livro":
        return True
    if it.get("tipo") == "material":
        return False
    d = str(it.get("descricao") or "")
    return bool(re.match(r"^\s*(livros?|paradid[aá]tico|dicion[aá]rio)\b", d, re.I) or re.search(r"\bisbn\b", d, re.I)
                or re.search(r"(^|\D)97[89](?:[-\s.]?\d){10}(?!\d)", d))


def incompleto(info):
    if not info or info.get("opcoes"):
        return False
    if "incompleto" in info:
        return bool(info["incompleto"])
    return len({p.get("loja") for p in info.get("precos") or []}) < 2


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def oferta(p):
    from areas import link_afiliado
    link = str(p.get("link") or "")
    o = {"l": p["loja"], "p": round(_num(p.get("preco")), 2), "e": max(1, int(_num(p.get("embalagem")) or 1)), "n": str(p.get("produto") or "")[:160],
         "u": link_afiliado(link) if link.startswith("https://") else ""}
    if re.fullmatch(r"[A-Z0-9]{10}", str(p.get("codigo") or "")):
        o["c"] = p["codigo"]
    elif p.get("loja") == "amazon":
        m = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", link)
        if m:
            o["c"] = m.group(1)
    if p.get("sku"):
        o["k"], o["s"] = str(p["sku"])[:40], str(p.get("seller") or "1")[:20]
    if p.get("marketplace"):
        o["m"] = str(p.get("vendedor") or "") or True
    return o


def orcamentos(l):
    """Orçamentos válidos da lista, do mais novo para o mais velho: [(id, {loja, data, obs})]."""
    out = []
    for oid, o in ((l or {}).get("orcamentos") or {}).items():
        if not isinstance(o, dict) or not str(o.get("loja") or "").strip() or not ORC_ID.match(str(oid)):
            continue
        data = str(o.get("data") or "")[:10]
        out.append((str(oid), {"loja": str(o["loja"]).strip()[:60], "data": data if re.fullmatch(r"\d{4}-\d{2}-\d{2}", data) else "",
                               "obs": str(o.get("obs") or "").strip()[:120], "itens": o.get("itens") if isinstance(o.get("itens"), dict) else {}}))
    out.sort(key=lambda x: (x[1]["data"], x[0]), reverse=True)
    return out[:MAX_ORC]


def ofertas_orc(it, orcs):
    out = []
    for oid, o in orcs:
        x = o["itens"].get(str(it.get("id")))
        if not isinstance(x, dict) or _num(x.get("total")) <= 0:
            continue
        out.append({"l": "orc-" + oid, "p": round(_num(x.get("total")), 2), "e": max(1, int(_num(x.get("qtd")) or _num(it.get("qtd")) or 1)),
                    "n": str(x.get("produto") or "").strip()[:160] or "Preço do orçamento", "u": ""})
    return out


def item(it, info, orcs=()):
    """Item pronto para a página: situação, ofertas e opções (como escSituacaoItem e escOfertas)."""
    x = {"id": str(it.get("id")), "q": max(1, int(_num(it.get("qtd")) or 1)), "d": str(it.get("descricao") or "")[:200],
         "mc": str(it.get("marca") or "")[:60], "ex": bool(it.get("exigida")), "lv": eh_livro(it)}
    precos = [p for p in (info or {}).get("precos") or [] if isinstance(p, dict) and p.get("loja") and _num(p.get("preco")) > 0]
    if info and info.get("opcoes") and not it.get("escolha"):
        x["s"] = "escolher"
        x["op"] = [{"d": str(o.get("descricao") or "")[:120], "n": str(o.get("nota") or "")[:80], "p": round(_num(o.get("preco")), 2), "l": o.get("loja") or "",
                    "e": max(1, int(_num(o.get("embalagem")) or 1)), "u": oferta({"loja": o.get("loja") or "x", "preco": 1, "link": o.get("link")})["u"]}
                   for o in info["opcoes"][:3] if isinstance(o, dict) and o.get("descricao")]
    elif not info or not info.get("pesquisadoEm") or base(it) != info.get("base"):
        x["s"] = "aguardando"
    elif not precos:
        x["s"] = "aguardando" if incompleto(info) else "semPreco"
    else:
        x["s"] = "ok"
        x["of"] = [oferta(p) for p in precos]
        if incompleto(info):
            x["inc"] = True
    if info and info.get("nota"):
        x["nt"] = str(info["nota"])[:140]
    q = ofertas_orc(it, orcs)
    if q:   # o orçamento põe o item na conta mesmo antes da pesquisa; o item vago continua pedindo a escolha
        x["s0"] = x["s"]
        if x["s"] == "ok":
            x["of"] = x["of"] + q
        else:
            x["s"], x["of"] = "ok", q
            x.pop("inc", None)
    return x


def lojas_info(cfg):
    out = {"oficial": {"nome": "Site oficial da marca"}}
    for l in (cfg or {}).get("lojas") or []:
        if not l.get("id"):
            continue
        c = dict(l.get("carrinho") or {}) if isinstance(l.get("carrinho"), dict) else None
        if c and c.get("tipo") == "amazon":
            c["tag"] = c.get("tag") or AMAZON_TAG   # para outras pessoas, o link da Amazon sempre com a etiqueta
        if c and c.get("tipo") not in ("amazon", "vtex"):
            c = None   # "claude" (Kalunga) só existe para o casal
        out[l["id"]] = {"nome": l.get("nome") or l["id"], **({"car": {k: c[k] for k in ("tipo", "url", "sc", "tag") if k in c}} if c else {})}
    return out


def montar(dados):
    """Devolve {codigo: dados da página}. Uma lista por código (a mais nova, se houver duas)."""
    precos = {d["id"]: d.get("data") or {} for d in dados.get("listasSitePrecos") or []}
    lojas = lojas_info(dados.get("lojas"))
    out = {}
    for d in sorted(dados.get("listasSite") or [], key=lambda d: str((d.get("data") or {}).get("criadoEm") or "")):
        l = d.get("data") or {}
        cod = str(l.get("codigo") or "").strip().lower()
        if not CODIGO.match(cod):
            continue
        nome = str(l.get("nome") or "").strip()[:80]
        if nome.startswith("[teste]") and not cod.startswith("teste"):
            continue
        pr = precos.get(d["id"]) or {}
        orcs = orcamentos(l)
        lj = dict(lojas)
        for oid, o in orcs:
            lj["orc-" + oid] = {"nome": o["loja"], "orc": {"data": o["data"], "obs": o["obs"]}}
        its = [item(it, (pr.get("itens") or {}).get(str(it.get("id"))), orcs) for it in (l.get("itens") or [])[:MAX_ITENS]
               if it and it.get("id") and str(it.get("descricao") or "").strip()]
        la = l.get("linkArquivo") or {}
        out[cod] = {"codigo": cod, "nome": nome, "itens": its, "lojas": lj, "orcs": ["orc-" + oid for oid, _ in orcs], "atualizadoEm": pr.get("atualizadoEm") or "",
                    "criadoEm": l.get("criadoEm") or "", "link": la.get("status") or "", "motivo": str(la.get("motivo") or "")[:200],
                    "conferir": bool(l.get("conferirItens")), "comprada": l.get("status") == "comprada"}
    return out


CSS = """*{box-sizing:border-box;margin:0;padding:0;min-width:0}
:root{--ameixa:#2D0A27;--noite:#1E0619;--lima:#D4EE1A;--lilas:#E9B8FF;--creme:#F6F1E9;--creme2:#EDE4D6;--texto:#4A3A47;--suave:#6E5A69;--claro:#D9CCD5;--linha:rgba(45,10,39,.12);--ambar:#B86E00;
--serif:"Fraunces",Georgia,serif;--disp:"Inter Tight",Inter,system-ui,sans-serif}
html{background:var(--noite)}
body{font:16px/1.5 Inter,system-ui,sans-serif;color:var(--ameixa);background:var(--creme);overflow-x:clip;-webkit-font-smoothing:antialiased}
em{font-family:var(--serif);font-style:italic;font-weight:500}
.in{max-width:880px;margin:0 auto;padding:0 20px}
.hero{background:var(--noite);color:var(--creme);padding:20px 0 36px}
.marca{display:inline-flex;align-items:center;gap:10px;font-family:var(--disp);font-weight:900;font-size:20px;letter-spacing:-.03em;color:var(--creme);text-decoration:none}
.marca em{color:var(--lilas);font-weight:400}.marca .owl{width:44px}.marca svg{width:100%;height:auto;display:block}
h1{font-family:var(--disp);font-weight:900;font-size:clamp(40px,8vw,64px);line-height:.95;letter-spacing:-.04em;margin-top:28px}
h1 em{color:var(--lilas);font-weight:400}
.nomel{font-size:20px;font-weight:700;margin-top:14px}
.st{color:var(--claro);margin-top:4px;font-size:15px}
.acoes{display:flex;flex-wrap:wrap;gap:10px;margin-top:22px}
.bt{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:48px;padding:0 22px;border-radius:999px;font:700 15px Inter,sans-serif;border:0;cursor:pointer;text-decoration:none;text-align:center}
.bt.lima{background:var(--lima);color:var(--ameixa)}
.bt.cont{background:transparent;color:var(--creme);border:1px solid rgba(246,241,233,.3)}
.bt.esc{background:var(--ameixa);color:var(--creme);width:100%}
.bt.claro{background:#fff;color:var(--ameixa);border:1px solid var(--linha);width:100%}
.bt svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
:focus-visible{outline:2px solid var(--ameixa);outline-offset:3px}.hero :focus-visible,.total :focus-visible{outline-color:var(--lima)}
main{padding:24px 0 8px;display:grid;gap:24px}
h2{font-family:var(--disp);font-weight:900;font-size:22px;letter-spacing:-.02em;line-height:1.15}
.leg{font-size:14px;color:var(--suave)}
.aviso{display:flex;gap:12px;align-items:flex-start;border:1.5px dashed var(--ambar);background:#FFF8EC;border-radius:16px;padding:14px 16px;font-size:15px;color:var(--texto)}
.aviso.erro{border-style:solid;border-color:#C2410C;background:#FFF1EC}
.aviso b{color:var(--ameixa)}.aviso a{color:var(--ameixa);font-weight:700}
.seg{display:flex;background:var(--creme2);border-radius:999px;padding:4px;gap:4px}
.seg button{flex:1;min-height:44px;border:0;border-radius:999px;background:transparent;font:600 15px Inter,sans-serif;color:var(--texto);cursor:pointer;padding:0 12px}
.seg button[aria-pressed=true]{background:var(--ameixa);color:var(--creme)}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chips button{min-height:44px;padding:0 16px;border-radius:999px;border:1px solid var(--linha);background:#fff;font:600 14px Inter,sans-serif;color:var(--ameixa);cursor:pointer}
.chips button[aria-pressed=true]{background:var(--lima);border-color:var(--lima)}
.bloco{display:grid;gap:10px}
.total{background:var(--ameixa);color:var(--creme);border-radius:24px;padding:22px 22px 24px;display:grid;gap:6px;position:relative;overflow:hidden;isolation:isolate}
.total:before{content:"";position:absolute;right:-90px;top:-90px;width:240px;height:240px;border-radius:50%;background:radial-gradient(closest-side,rgba(212,238,26,.25),rgba(212,238,26,0));z-index:-1}
.total small{font-size:14px;color:var(--claro);font-weight:600}
.total .big{font-family:var(--disp);font-weight:900;font-size:clamp(40px,9vw,56px);letter-spacing:-.03em;line-height:1;color:var(--lima)}
.total p{font-size:15px;color:var(--claro)}.total p b{color:var(--creme)}
.total .eco{color:var(--lima);font-weight:700}
.rank{list-style:none;display:grid;gap:8px}
.rk{display:flex;align-items:center;gap:12px;width:100%;min-height:60px;padding:10px 14px;border-radius:16px;background:#fff;border:1px solid var(--linha);font:inherit;color:inherit;text-align:left;cursor:pointer}
.rk.melhor{border:2px solid var(--ameixa)}
.rk.vazio{cursor:default;color:var(--suave)}
@media(hover:hover){.rk:not(.vazio):hover{background:#FDFBF7}}
.rk .g{flex:1;display:grid}.rk .g b{font-size:16px}
.tag{display:inline-block;margin-left:8px;background:var(--lima);color:var(--ameixa);font-size:12px;font-weight:700;padding:1px 8px;border-radius:999px;vertical-align:2px}
.rk .cmp{font-size:13px;color:var(--suave)}
.rk .cob{font-size:14px;font-weight:700;background:var(--creme);border-radius:8px;padding:2px 8px;white-space:nowrap}
.rk .v{font-family:var(--disp);font-weight:900;font-size:18px;white-space:nowrap;min-width:92px;text-align:right}
.rk .seta{width:18px;color:var(--suave)}
.loja{background:#fff;border:1px solid var(--linha);border-radius:20px;padding:16px;display:grid;gap:12px}
.loja-cab{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}.loja-cab b{font-size:18px}.loja-cab span{color:var(--suave);font-size:14px;flex:1}
.loja-cab .v{font-family:var(--disp);font-weight:900;font-size:20px;color:var(--ameixa);flex:none}
.nota{font-size:14px;color:var(--suave)}
.ofs{list-style:none;display:grid}
.of{display:flex;gap:12px;align-items:flex-start;padding:12px 0;border-top:1px solid var(--linha)}
.of .ck{flex:none;width:44px;height:44px;display:grid;place-items:center;margin:-10px -6px -10px -10px}
.of .ck input{width:22px;height:22px;accent-color:var(--ameixa);cursor:pointer}
.of .tx{flex:1;display:grid;gap:2px}.of .tx b{font-size:15px;line-height:1.35}.of .tx span{font-size:13px;color:var(--suave);line-height:1.4}
.of .pr{display:grid;justify-items:end;gap:2px;text-align:right}.of .pr b{font-family:var(--disp);font-weight:900;font-size:17px;white-space:nowrap}
.of .pr span{font-size:13px;color:var(--suave);white-space:nowrap}.of .pr a{font-size:14px;font-weight:700;color:var(--ameixa);min-height:24px}
.of.fora .tx,.of.fora .pr b{opacity:.45}
.of.falta .tx b{text-decoration:line-through;color:var(--suave);font-weight:500}.of.falta .pr b{color:var(--suave)}
.of .ck.sem{visibility:hidden}
.caixa{background:var(--creme2);border-radius:20px;padding:16px;display:grid;gap:4px}
.caixa .ofs .of:first-child{border-top:0}
.escolha{border:1.5px dashed var(--ambar);border-radius:20px;padding:16px;display:grid;gap:14px;background:#FFFCF5}
.escolha h2{color:var(--ambar)}
.op-it{display:grid;gap:8px}.op-it>b{font-size:15px}
.op{display:flex;gap:10px;align-items:center;width:100%;min-height:56px;padding:10px 14px;border-radius:14px;border:1px solid var(--linha);background:#fff;font:inherit;color:inherit;text-align:left;cursor:pointer}
.op[aria-pressed=true]{border:2px solid var(--ameixa);background:#F3FAD0}
.op .g{flex:1;display:grid}.op .g b{font-size:15px}.op .g span{font-size:13px;color:var(--suave)}.op .p{font-size:14px;white-space:nowrap}
.todos summary{cursor:pointer;font-family:var(--disp);font-weight:900;font-size:20px;min-height:44px;display:flex;align-items:center}
.todos ol{padding-left:22px;font-size:15px;display:grid;gap:4px;margin-top:8px}
.car-link input{width:100%;font:inherit;font-size:14px;padding:12px;border-radius:12px;border:1px solid var(--linha);background:var(--creme)}
.fim{background:var(--creme2);border-radius:16px;padding:16px 18px;font-size:14px;color:var(--texto);margin:8px 0 48px}
.fim a{color:var(--ameixa)}
.vazio{background:#fff;border:1px solid var(--linha);border-radius:20px;padding:24px;display:grid;gap:8px;justify-items:start}
.vazio .owl{width:72px}.vazio .owl svg{width:100%;height:auto}
dialog{border:0;padding:0;background:transparent;width:min(640px,100%);max-width:100%;max-height:92vh;margin:auto auto 0;color:inherit}
@media(min-width:700px){dialog{margin:auto}}
dialog::backdrop{background:rgba(30,6,25,.55)}
.folha{background:var(--creme);border-radius:20px 20px 0 0;padding:18px 16px 24px;max-height:92vh;overflow:auto;display:grid;gap:12px}
@media(min-width:700px){.folha{border-radius:20px}}
.folha-cab{display:flex;align-items:center;gap:8px}.folha-cab h2{flex:1;font-size:19px}
.fechar{width:44px;height:44px;border-radius:50%;border:1px solid var(--linha);background:#fff;font-size:22px;cursor:pointer;color:var(--ameixa)}
.snack{position:fixed;left:50%;bottom:20px;transform:translateX(-50%);background:var(--ameixa);color:var(--creme);padding:12px 18px;border-radius:14px;font-size:14px;max-width:calc(100% - 32px);z-index:9}
.tag.orc{background:transparent;border:1px solid var(--linha);color:var(--suave)}
.velho{color:var(--ambar);font-weight:700}
.orcs{display:grid;gap:12px;margin-top:24px}
.orc-l{cursor:default;flex-wrap:wrap}.orc-l .mini{flex-basis:100%}@media(min-width:700px){.orc-l .mini{flex-basis:auto}}.orc-l.fora .g,.orc-l.fora .v,.orc-l.fora .cob{opacity:.5}
.mini{min-height:44px;padding:0 14px;border-radius:999px;border:1px solid var(--linha);background:var(--creme);font:600 14px Inter,sans-serif;color:var(--ameixa);cursor:pointer}
.envs{list-style:none;display:grid;gap:8px}.env{display:grid;gap:2px;border:1.5px dashed var(--ambar);background:#FFF8EC;border-radius:16px;padding:12px 14px;font-size:14px;color:var(--texto)}.env b{color:var(--ameixa);font-size:15px}
.mandar{background:#fff;border:1px solid var(--linha);border-radius:20px;padding:6px 16px}
.mandar summary{list-style:none;cursor:pointer;min-height:52px;display:flex;align-items:center;gap:8px;font:700 16px Inter,sans-serif}.mandar summary::-webkit-details-marker{display:none}
.mandar summary:after{content:"+";margin-left:auto;font-size:24px;font-weight:400}.mandar[open] summary:after{content:"–"}
.mandar form{display:grid;gap:14px;padding:4px 0 16px}
.campo{display:grid;gap:6px}.campo label,.campo .rot{font-size:15px;font-weight:700}.dica{font-size:14px;color:var(--suave)}
.mandar input:not([type=file]):not([type=hidden]),.mandar textarea{font:inherit;font-size:16px;color:var(--ameixa);background:#fff;border:1.5px solid rgba(45,10,39,.18);border-radius:14px;padding:12px 14px;min-height:50px;width:100%}
.mandar textarea{min-height:160px;resize:vertical}
.mandar input:focus,.mandar textarea:focus{outline:none;border-color:var(--ameixa);box-shadow:0 0 0 4px rgba(212,238,26,.45)}
.arq{display:grid;gap:8px;justify-items:start;border:1.5px dashed rgba(45,10,39,.3);border-radius:16px;padding:16px}.arq p{font-size:14px;color:var(--suave)}
.bt.contorno{background:#fff;color:var(--ameixa);border:1.5px solid var(--ameixa)}
.stt{font-size:15px;font-weight:600}.stt:empty{display:none}
.oculto{display:none!important}
@media (prefers-reduced-motion:no-preference){.total,.loja{animation:sobe .25s ease-out}@keyframes sobe{from{opacity:0;transform:translateY(4px)}}}

/* busca (05/12/2026, pedido da usuária): barra fixa no alto ao rolar; o resultado mostra cada item com o preço em cada loja */
.busca-l{position:sticky;top:0;z-index:5;background:rgba(246,241,233,.9);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid var(--linha)}
.busca-l .in{padding-top:10px;padding-bottom:10px}
.busca{position:relative}
.busca svg{position:absolute;left:16px;top:50%;width:20px;height:20px;margin-top:-10px;fill:none;stroke:var(--suave);stroke-width:2;stroke-linecap:round;pointer-events:none}
.busca input{width:100%;height:44px;border-radius:999px;border:1px solid var(--linha);background:#fff;font:500 16px Inter,system-ui,sans-serif;color:var(--ameixa);padding:0 48px 0 46px;-webkit-appearance:none;appearance:none}
.busca input::placeholder{color:var(--suave)}.busca input::-webkit-search-cancel-button{display:none}
.busca input:focus{outline:2px solid var(--ameixa);outline-offset:1px;border-color:transparent}
.busca .limpa{position:absolute;right:4px;top:4px;width:36px;height:36px;border-radius:50%;border:0;background:var(--creme2);color:var(--ameixa);font-size:20px;line-height:1;cursor:pointer}
.busca-res{padding-top:24px;padding-bottom:8px;display:grid;gap:16px}
.busca-res .lk{background:none;border:0;font:inherit;font-weight:700;color:var(--ameixa);text-decoration:underline;text-underline-offset:3px;cursor:pointer;min-height:44px;padding:0 4px}
.res{background:#fff;border:1px solid var(--linha);border-radius:20px;padding:16px}
.res>b{font-size:16px;line-height:1.35;display:block}.res>.leg{display:block;margin-top:2px}
.res .ofs{margin-top:8px}
.buscando main#app,.buscando .orcs{display:none}
"""

JS = r"""(function(){
const D=JSON.parse(document.getElementById("dados").textContent),L=D.lojas||{};
const K="coruja.lista."+D.codigo;let E={};try{E=JSON.parse(localStorage.getItem(K)||"{}")||{}}catch(x){}
E.des=E.des||{};E.esc=E.esc||{};E.oc=E.oc||{};E.modo=E.modo==="varias"?"varias":"uma";E.max=[2,3,4,5].includes(E.max)?E.max:2;
const salva=()=>{try{localStorage.setItem(K,JSON.stringify(E))}catch(x){}};
try{const a=JSON.parse(localStorage.getItem("coruja.listas")||"[]");if(Array.isArray(a)&&!a.some(x=>x&&x.c===D.codigo)){a.push({c:D.codigo,n:D.nome||"",em:new Date().toISOString()});localStorage.setItem("coruja.listas",JSON.stringify(a.slice(-20)))}}catch(x){}
const brl=v=>"R$ "+(+v).toFixed(2).replace(".",",").replace(/\B(?=(\d{3})+(?!\d))/g,".");
const esc=s=>String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const nome=id=>(L[id]&&L[id].nome)||id,curta=id=>nome(id).replace(/\.com(\.br)?$/i,"").replace(/^Magazine Luiza$/,"Magalu");
const compras=(q,e)=>Math.ceil(Math.max(1,q)/Math.max(1,e));
const r2=v=>Math.round(v*100)/100;
const PARTES=[["materiais","Materiais escolares"],["livros","Livros escolares"]];
const partes=()=>PARTES.map(([k,n])=>({k,n,its:D.itens.filter(i=>(k==="livros")===!!i.lv)})).filter(p=>p.its.length);
// item com a escolha feita neste navegador: entra com o preço e a loja da própria opção
// orçamento tirado da conta neste navegador: as ofertas dele somem; sem outra oferta, o item volta à situação de antes
const efetivo=it=>{if(it.s==="ok"){const of=(it.of||[]).filter(x=>!E.oc[x.l]);it=of.length?{...it,of}:{...it,s:it.s0||"aguardando",of:[]}}
 const o=(it.op||[]).find(x=>x.d===E.esc[it.id]);if(!o||!(o.p>0)||!o.l)return it;const po={l:o.l,p:o.p,e:o.e||1,n:o.d+" · preço da opção",u:o.u||""};
 return it.s==="escolher"?{...it,s:"ok",escolhido:o.d,of:[po]}:it.s==="ok"?{...it,escolhido:o.d,of:[...it.of,po]}:it};
const ehOrc=id=>!!(L[id]&&L[id].orc),tagOrc=id=>ehOrc(id)?'<span class="tag orc">orçamento</span>':"";
const dataBR=d=>/^\d{4}-\d{2}-\d{2}$/.test(d||"")?d.slice(8,10)+"/"+d.slice(5,7)+"/"+d.slice(0,4):"";
const velho=d=>/^\d{4}-\d{2}-\d{2}$/.test(d||"")&&(Date.now()-Date.parse(d+"T12:00:00-03:00"))/864e5>30;
const ofertas=it=>{const m={};for(const p of it.of||[]){const c=compras(it.q,p.e),custo=r2(c*p.p);if(!m[p.l]||custo<m[p.l].custo)m[p.l]={...p,compras:c,custo}}return m};
const combos=(ids,k)=>{const out=[],cur=[];(function rec(i){if(cur.length===k){out.push(cur.slice());return}for(let j=i;j<ids.length;j++){cur.push(ids[j]);rec(j+1);cur.pop()}})(0);return out};
function comparar(itens,modo,max){
 const com=[],pend=[];for(const it0 of itens){const it=efetivo(it0);if(it.s==="ok")com.push({it,of:ofertas(it),fora:!!E.des[it.id]});else pend.push(it)}
 const lojas=[...new Set(com.flatMap(x=>Object.keys(x.of)))].sort();
 const montar=sel=>{const por={};let total=0;const faltam=[];
  for(const x of com){let b=null;for(const l of sel){const o=x.of[l];if(o&&(!b||o.custo<b.custo||(o.custo===b.custo&&l<b.l)))b=o}
   if(!b){faltam.push(x.it);continue}(por[b.l]=por[b.l]||{loja:b.l,linhas:[],sub:0}).linhas.push({it:x.it,o:b,fora:x.fora});
   if(x.fora)continue;por[b.l].sub=r2(por[b.l].sub+b.custo);total=r2(total+b.custo)}
  return{lojas:Object.values(por).sort((a,b)=>b.sub-a.sub||a.loja.localeCompare(b.loja)),total,cob:com.length-faltam.length,faltam}};
 const base={n:itens.length,com:com.length,pend};
 const menor=com.map(x=>x.fora?0:Math.min(...Object.values(x.of).map(o=>o.custo)));
 const ranking=lojas.map(l=>{const r=montar([l]);let c=0;com.forEach((x,i)=>{if(!x.of[l])c+=menor[i]});r.compl=r2(c);r.cmp=r2(r.total+r.compl);r.id=l;return r})
  .sort((a,b)=>a.cmp-b.cmp||b.cob-a.cob||a.id.localeCompare(b.id));
 if(modo==="uma")return{...base,ranking,melhor:ranking[0]||null};
 let cand=lojas;if(cand.length>12)cand=cand.map(l=>[l,com.filter(x=>x.of[l]).length]).sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).slice(0,12).map(x=>x[0]).sort();
 let m=null;for(let k=1;k<=Math.min(max,cand.length);k++)for(const sel of combos(cand,k)){const r=montar(sel),n=r.lojas.length;
  if(!m||r.cob>m.cob||(r.cob===m.cob&&(r.total<m.total-.004||(Math.abs(r.total-m.total)<.005&&n<m.lojas.length))))m=r}
 const umaSo=ranking.slice().sort((a,b)=>b.cob-a.cob||a.total-b.total)[0]||null;
 return{...base,ranking,melhor:m,umaSo}}
function carrinho(lj,sel){const c=L[lj]&&L[lj].car;if(!c)return null;const ok=sel.filter(x=>c.tipo==="amazon"?/^[A-Z0-9]{10}$/.test(x.o.c||""):!!x.o.k);if(!ok.length)return{c,ok,url:null};
 const url=c.tipo==="amazon"?c.url+"?AssociateTag="+encodeURIComponent(c.tag)+"&"+ok.map((x,i)=>`ASIN.${i+1}=${encodeURIComponent(x.o.c)}&Quantity.${i+1}=${x.o.compras}`).join("&")
  :c.url+"?sc="+encodeURIComponent(c.sc||1)+"&"+ok.map(x=>`sku=${encodeURIComponent(x.o.k)}&qty=${x.o.compras}&seller=${encodeURIComponent(x.o.s||"1")}`).join("&");
 return{c,ok,url}}
const CAR='<svg viewBox="0 0 24 24"><circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2 2h3l2.7 12.4a2 2 0 0 0 2 1.6h7.8a2 2 0 0 0 2-1.6L21 6H6"/></svg>',COP='<svg viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
const qd=it=>(it.q>1?it.q+"× ":"")+esc(it.d);
const linhaOf=x=>{const o=x.o;return`<li class="of ${x.fora?"fora":""}"><label class="ck" title="Entra na compra"><input type="checkbox" data-sel="${esc(x.it.id)}" ${x.fora?"":"checked"} aria-label="Comprar ${esc(x.it.d)}"></label>
 <span class="tx"><b>${qd(x.it)}</b><span>${esc(o.n)}${o.e>1&&!ehOrc(o.l)?" · embalagem com "+o.e:""}${o.m?" · Marketplace"+(o.m!==true?", "+esc(o.m):""):""}</span></span>
 <span class="pr"><b>${brl(o.custo)}</b>${o.compras>1?`<span>${o.compras} × ${brl(o.p)}</span>`:""}${/^https:\/\//.test(o.u||"")?`<a href="${esc(o.u)}" target="_blank" rel="noopener sponsored">Ver ↗</a>`:""}</span></li>`};
const linhaFalta=(it,m)=>`<li class="of falta"><span class="ck sem"></span><span class="tx"><b>${qd(it)}</b><span>${esc(m)}</span></span><span class="pr"><b>—</b></span></li>`;
function blocoLoja(g,faltam){const sel=g.linhas.filter(x=>!x.fora),car=carrinho(g.loja,sel),c=curta(g.loja);let t;
 if(ehOrc(g.loja)){const o=L[g.loja].orc;t=`<p class="nota">Loja sem site: preços do orçamento de ${esc(dataBR(o.data)||"data não informada")}${o.obs?" · "+esc(o.obs):""}. Não tem carrinho nem link: leve a lista à loja ou fale com ela.${velho(o.data)?' <b class="velho">O orçamento tem mais de 30 dias: confirme os preços.</b>':""}</p>`}
 else if(car&&car.url)t=`<a class="bt esc" href="${esc(car.url)}" target="_blank" rel="noopener sponsored">${CAR}Montar o carrinho na ${esc(c)} ↗</a>
  <button class="bt claro" type="button" data-copiar="${esc(car.url)}">${COP}Copiar link do carrinho</button><div class="car-link oculto"><input readonly value="${esc(car.url)}" aria-label="Link do carrinho"></div>
  <p class="nota">${car.ok.length} ${car.ok.length===1?"item vai":"itens vão"} de uma vez.${sel.length>car.ok.length?` Os outros ${sel.length-car.ok.length} você abre um por um, abaixo.`:""} No celular, o app da ${esc(c)} ignora o link e abre o carrinho antigo: copie o link e cole na barra de endereço do navegador (Safari ou Chrome).${car.c.tipo==="amazon"?' A Amazon pode pedir para entrar e mostra uma tela para confirmar: toque em "Adicionar ao carrinho".':""} Os itens se somam ao que já estiver no carrinho. Confira antes de pagar.</p>`;
 else if(car)t=`<p class="nota">Esta loja aceita carrinho por link, mas ainda não temos o código dos produtos. Abra cada item abaixo.</p>`;
 else t=`<p class="nota">A ${esc(c)} não aceita montar o carrinho por link. Abra cada item abaixo.</p>`;
 const n=g.linhas.length,d=n-sel.length;
 return`<section class="loja"><div class="loja-cab"><b>${esc(nome(g.loja))}${tagOrc(g.loja)}</b><span>· ${faltam.length?`${n} de ${n+faltam.length} itens`:`${n} ${n===1?"item":"itens"}`}${d?`, ${d} ${d===1?"desmarcado":"desmarcados"}`:""}</span><span class="v">${brl(g.sub)}</span></div>
 ${t}<ul class="ofs">${g.linhas.map(linhaOf).join("")}${faltam.map(it=>linhaFalta(it,"Não tem nesta loja")).join("")}</ul></section>`}
const box=document.getElementById("app"),dlg=document.getElementById("folha"),fol=document.getElementById("folha-c");
let parte=E.parte;
function pinta(){
 const ps=partes();if(!ps.some(p=>p.k===parte))parte=ps[0]?ps[0].k:"materiais";
 const its=ps.length>1?ps.find(p=>p.k===parte).its:D.itens,n=its.length;
 let h="";
 if(D.link==="pendente")h+=`<div class="aviso"><span><b>Lendo o arquivo do seu link.</b> Os itens aparecem aqui na próxima atualização, em até 1 dia.</span></div>`;
 else if(D.link==="erro")h+=`<div class="aviso erro"><span><b>Não deu para ler o arquivo do link.</b> ${esc(D.motivo||"Confira se o link está aberto para qualquer pessoa.")} <a href="../../lista-escolar/">Mandar de novo</a></span></div>`;
 if(!D.itens.length){box.innerHTML=h+(D.link?"":`<div class="vazio"><b>Não achei itens de material nesta lista.</b><span class="leg">Mande de novo, com um item por linha.</span><a class="bt esc" style="width:auto" href="../../lista-escolar/">Mandar a lista de novo</a></div>`);return}
 if(D.conferir)h+=`<div class="aviso"><span><b>A coruja separou ${D.itens.length} itens da sua lista.</b> Confira em "Itens da lista", no fim da página. Se faltar algo, <a href="../../lista-escolar/">mande a lista de novo</a>.</span></div>`;
 const nInc=its.filter(i=>i.inc||i.s==="aguardando").length;
 if(ps.length>1)h+=`<div class="bloco"><div class="seg" role="group" aria-label="Parte da lista">${ps.map(p=>`<button type="button" data-parte="${p.k}" aria-pressed="${p.k===parte}">${esc(p.n.split(" ")[0])} (${p.its.length})</button>`).join("")}</div>
  <p class="leg">A coruja separou livros e materiais: cada parte tem a sua comparação de lojas.</p></div>`;
 if(nInc&&D.atualizadoEm)h+=`<div class="aviso"><span><b>${nInc===1?"1 item ainda não foi pesquisado":nInc+" itens ainda não foram pesquisados"} em todas as lojas.</b> A próxima atualização completa; os totais podem baixar.</span></div>`;
 const r=comparar(its,E.modo,E.max);
 h+=`<section class="bloco"><h2>Como comprar${ps.length>1?" · "+esc(ps.find(p=>p.k===parte).n.toLowerCase()):""}</h2>
  <div class="seg" role="group" aria-label="Como comprar"><button type="button" data-modo="uma" aria-pressed="${E.modo==="uma"}">Tudo numa loja só</button><button type="button" data-modo="varias" aria-pressed="${E.modo==="varias"}">Em várias lojas</button></div>
  ${E.modo==="varias"?`<div class="chips" role="group" aria-label="No máximo quantas lojas">${[2,3,4,5].map(k=>`<button type="button" data-max="${k}" aria-pressed="${E.max===k}">Até ${k} lojas</button>`).join("")}</div>`:""}
  <p class="leg">Totais sem frete: cada loja cobra o seu.</p></section>`;
 const esco=its.filter(i=>i.op&&i.op.length&&(i.s==="escolher"||i.s0==="escolher"));
 if(esco.length)h+=`<section class="escolha"><h2>Escolha o produto (${esco.length})</h2><p class="leg" style="margin-top:-8px">A lista não diz exatamente qual comprar. Toque na opção que a escola pede; ela entra na conta com o preço da opção.</p>
  ${esco.map(it=>`<div class="op-it"><b>${qd(it)}</b>${it.nt?`<span class="leg">${esc(it.nt)}</span>`:""}${(it.op||[]).map(o=>`<button type="button" class="op" data-item="${esc(it.id)}" data-opcao="${esc(o.d)}" aria-pressed="${E.esc[it.id]===o.d}"><span class="g"><b>${esc(o.d)}</b>${o.n?`<span>${esc(o.n)}</span>`:""}</span>${o.p>0?`<span class="p">a partir de <b>${brl(o.p)}</b></span>`:""}</button>`).join("")}</div>`).join("")}</section>`;
 if(!r.com)h+=`<div class="vazio"><span class="owl">${document.getElementById("owl").innerHTML}</span><b>A coruja está pesquisando os preços.</b><span class="leg">Os ${n} itens são procurados na Kalunga, Magazine Luiza, Casas Bahia, Amazon, Mercado Livre e livrarias. A comparação aparece aqui em até 1 dia; a página é atualizada por volta das 12h e das 22h.</span></div>`;
 else if(E.modo==="uma"){const m=r.melhor;
  h+=`<section class="total" aria-live="polite"><small>Mais barato numa loja só</small><span class="big">${brl(m.total)}</span>
   <p>na <b>${esc(nome(m.id))}</b> · ${m.cob===r.com?`todos os ${m.cob} itens com preço`:`${m.cob} de ${r.com} itens; faltam ${m.faltam.length}`}</p>${m.compl>0?`<p>O que falta sai por mais ${brl(m.compl)} em outras lojas: <b>${brl(m.cmp)}</b> a lista toda.</p>`:""}</section>
   <section class="bloco"><h2>Lojas pesquisadas (${r.ranking.length})</h2><p class="leg">Itens achados de ${n} e o total na loja. A ordem soma o que falta pelo menor preço das outras lojas, para comparar a lista inteira. Toque para ver os itens.</p>
   <ul class="rank">${r.ranking.map((x,i)=>`<li><button type="button" class="rk ${i?"":"melhor"}" data-ver="${esc(x.id)}" aria-label="${esc(nome(x.id))}: ${x.cob} de ${n} itens, ${brl(x.total)}"><span class="g"><b>${esc(nome(x.id))}${tagOrc(x.id)}${i?"":'<span class="tag">mais barata</span>'}</b>${x.compl>0?`<span class="cmp">+ ${brl(x.compl)} do que falta</span>`:""}</span><span class="cob">${x.cob}/${n}</span><span class="v">${brl(x.total)}</span><svg class="seta" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 6l6 6-6 6"/></svg></button></li>`).join("")}</ul></section>
   <section class="bloco"><h2>Itens na ${esc(curta(m.id))}</h2>${blocoLoja(m.lojas[0],m.faltam)}</section>`}
 else{const m=r.melhor,u=r.umaSo,eco=u&&u.cob===m.cob?r2(u.total-m.total):0;
  h+=`<section class="total" aria-live="polite"><small>Mais barato em até ${E.max} lojas</small><span class="big">${brl(m.total)}</span>
   <p>em ${m.lojas.length} ${m.lojas.length===1?"loja":"lojas"} · ${m.cob===r.com?`todos os ${m.cob} itens com preço`:`${m.cob} de ${r.com} itens`}</p>
   ${eco>0?`<p class="eco">${brl(eco)} a menos que tudo na ${esc(curta(u.id))} (${brl(u.total)})</p>`:u&&m.lojas.length===1?"<p>Dividir não compensa: uma loja só já é o mais barato.</p>":""}</section>
   ${m.lojas.map(g=>blocoLoja(g,[])).join("")}
   ${m.faltam.length?`<section class="caixa"><h2>Fora destas lojas (${m.faltam.length})</h2><ul class="ofs">${m.faltam.map(it=>linhaFalta(it,"Não tem nas lojas escolhidas")).join("")}</ul></section>`:""}`}
 const ag=r.pend.filter(i=>i.s==="aguardando"),sem=r.pend.filter(i=>i.s==="semPreco");
 if(ag.length&&r.com)h+=`<section class="caixa"><h2>Ainda não pesquisados (${ag.length})</h2><ul class="ofs">${ag.map(it=>linhaFalta(it,"Pesquisa na próxima atualização")).join("")}</ul></section>`;
 if(sem.length)h+=`<section class="caixa"><h2>Sem preço em nenhuma loja (${sem.length})</h2><ul class="ofs">${sem.map(it=>linhaFalta(it,it.nt||"Nenhuma loja tem")).join("")}</ul></section>`;
 h+=`<details class="todos"><summary>Itens da lista (${D.itens.length})</summary><ol>${D.itens.map(i=>`<li>${i.q}× ${esc(i.d)}${i.mc?` · ${esc(i.mc)}${i.ex?" (exigida)":""}`:""}</li>`).join("")}</ol></details>`;
 box.innerHTML=h;pintaOrc()}
// orçamentos de lojas sem site (05/12/2026): lista dos que já entraram, os enviados deste navegador e o formulário (fixo no HTML)
const KO="coruja.orc."+D.codigo;
function enviados(){let a=[];try{a=JSON.parse(localStorage.getItem(KO)||"[]")}catch(x){}const ns=(D.orcs||[]).map(id=>nome(id).toLowerCase());
 return(Array.isArray(a)?a:[]).filter(x=>x&&x.loja&&Date.now()-Date.parse(x.em)<3*864e5&&!ns.includes(String(x.loja).toLowerCase()))}
function pintaOrc(){const el=document.getElementById("orc-lista");if(!el)return;const os=D.orcs||[],N=D.itens.length;
 const lin=os.map(id=>{let k=0,t=0;for(const it of D.itens){const o=(it.of||[]).find(x=>x.l===id);if(o){k++;t+=compras(it.q,o.e)*o.p}}const o=L[id].orc,fo=!!E.oc[id];
  return`<li class="rk orc-l ${fo?"fora":""}"><span class="g"><b>${esc(nome(id))}</b><span class="cmp">Orçamento de ${esc(dataBR(o.data)||"—")}${velho(o.data)?' · <span class="velho">mais de 30 dias</span>':""}${fo?" · fora da conta":""}${!k&&o.obs?" · "+esc(o.obs):""}</span></span><span class="cob">${k}/${N}</span><span class="v">${brl(r2(t))}</span>
  <button type="button" class="mini" data-oc="${esc(id)}" aria-pressed="${!fo}">${fo?"Voltar a contar":"Tirar da conta"}</button></li>`});
 const env=enviados().map(x=>`<li class="env"><b>${esc(x.loja)}</b><span>Enviado em ${esc(new Date(x.em).toLocaleString("pt-BR",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"}))}. A coruja lê o orçamento na próxima atualização (por volta das 12h e das 22h) e a loja aparece aqui.</span></li>`);
 el.innerHTML=`<p class="leg">${os.length?"Cada orçamento entra na comparação como mais uma loja. Não quer contar com um deles? Tire da conta: fica salvo só neste navegador.":"Pegou orçamento numa papelaria do bairro ou numa loja sem site? Mande pra coruja e a loja entra na comparação, ao lado das lojas on-line."}</p>
 ${lin.length?`<ul class="rank">${lin.join("")}</ul>`:""}${env.length?`<ul class="envs">${env.join("")}</ul>`:""}`;
 const h=document.getElementById("orc-h");if(h)h.textContent="Orçamentos de lojas sem site"+(os.length?` (${os.length})`:"")}
(function(){const f=document.querySelector("[data-orc]");if(!f)return;const st=f.querySelector("[data-st]"),tx=f.querySelector("#oc-texto"),lk=f.querySelector("#oc-link"),lj=f.querySelector("#oc-loja");let modo="colar";
 const NUV=["drive.google.com","docs.google.com","1drv.ms","onedrive.live.com","sharepoint.com","dropbox.com","icloud.com"];
 const nuvem=t=>{try{const u=new URL(String(t||"").trim());if(u.protocol!=="https:")return null;const h=u.hostname.toLowerCase();return NUV.some(d=>h===d||h.endsWith("."+d))?u.href:null}catch(e){return null}};
 const mostra=m=>{modo=m;f.querySelectorAll("[data-om]").forEach(b=>b.setAttribute("aria-pressed",b.dataset.om===m));f.querySelectorAll("[data-op]").forEach(p=>p.classList.toggle("oculto",p.dataset.op!==m))};
 f.querySelectorAll("[data-om]").forEach(b=>b.addEventListener("click",()=>mostra(b.dataset.om)));
 const fi=f.querySelector("#oc-arq"),fs=f.querySelector("[data-arq-st]");f.querySelector("[data-escolher]").addEventListener("click",()=>fi.click());
 fi.addEventListener("change",async()=>{const a=fi.files&&fi.files[0];fi.value="";if(!a)return;fs.textContent="Lendo o arquivo…";
  try{const r=await escLerArquivo(a);if(r.erro){fs.textContent=r.erro.replace("da lista","do orçamento");return}
   if(r.fotos||!r.texto){fs.textContent="Este PDF é uma imagem digitalizada e não dá para ler aqui. Coloque o arquivo no Google Drive e cole o link em “Foto ou link”.";return}
   tx.value=r.texto.slice(0,12000);mostra("colar");fs.textContent="";const dc=f.querySelector('[data-op="colar"] .dica');if(dc)dc.textContent="Li o arquivo "+a.name+": o texto está abaixo, uma linha por item. Confira e toque em “Mandar o orçamento pra coruja”.";st.textContent="";tx.focus()}catch(e){fs.textContent="Não deu para ler o arquivo. Tente de novo ou cole o texto."}});
 f.addEventListener("submit",ev=>{ev.preventDefault();const loja=lj.value.trim().replace(/\s+/g," ").slice(0,60);
  if(loja.length<2){st.textContent="Escreva o nome da loja.";lj.focus();return}
  if(modo==="link"){const u=nuvem(lk.value);if(!u){st.textContent="Cole um link do Google Drive, OneDrive, Dropbox ou iCloud.";lk.focus();return}lk.value=u;tx.value=""}
  else{if(tx.value.replace(/\s/g,"").length<8){st.textContent="Cole o orçamento ou escolha o arquivo.";mostra("colar");tx.focus();return}lk.value=""}
  f.querySelector("[data-nome]").value="orçamento: "+loja;const b=f.querySelector("button[type=submit]");b.disabled=true;st.textContent="Enviando…";
  fetch(f.action,{method:"POST",mode:"no-cors",body:new FormData(f)}).then(()=>{
   try{const a=enviados();a.push({loja,em:new Date().toISOString()});localStorage.setItem(KO,JSON.stringify(a.slice(-10)))}catch(x){}
   tx.value="";lk.value="";lj.value="";b.disabled=false;st.textContent=`Orçamento recebido! A ${loja} entra na comparação depois da próxima atualização da página.`;pintaOrc()})
  .catch(()=>{b.disabled=false;st.textContent="Não consegui enviar agora. O que você colou continua aqui; tente de novo em instantes."})})})();
let snT;const snack=t=>{let s=document.querySelector(".snack");if(!s){s=document.createElement("div");s.className="snack";s.setAttribute("role","status");document.body.appendChild(s)}s.textContent=t;clearTimeout(snT);snT=setTimeout(()=>s.remove(),3500)};
async function copia(t){try{await navigator.clipboard.writeText(t);return true}catch(x){}try{const a=document.createElement("textarea");a.value=t;a.style.position="fixed";a.style.opacity="0";document.body.appendChild(a);a.select();const ok=document.execCommand("copy");a.remove();return ok}catch(x){return false}}
let volta=null;
document.addEventListener("click",async e=>{const t=e.target.closest("button");if(!t)return;
 if(t.dataset.oc){if(E.oc[t.dataset.oc])delete E.oc[t.dataset.oc];else E.oc[t.dataset.oc]=true;salva();pinta();snack(E.oc[t.dataset.oc]?"Orçamento fora da conta neste navegador.":"Orçamento de volta à conta.");return}
 if(t.dataset.parte){parte=E.parte=t.dataset.parte;salva();pinta();return}
 if(t.dataset.modo){E.modo=t.dataset.modo;salva();pinta();return}
 if(t.dataset.max){E.max=+t.dataset.max;salva();pinta();return}
 if(t.dataset.opcao){E.esc[t.dataset.item]=E.esc[t.dataset.item]===t.dataset.opcao?undefined:t.dataset.opcao;salva();pinta();snack(E.esc[t.dataset.item]?"Escolha salva neste navegador.":"Escolha desfeita.");return}
 if(t.dataset.ver){const ps=partes(),its=ps.length>1?ps.find(p=>p.k===parte).its:D.itens,r=comparar(its,"uma"),x=r.ranking.find(z=>z.id===t.dataset.ver);if(!x)return;volta=t;
  fol.innerHTML=`<div class="folha-cab"><h2>${esc(nome(x.id))} · ${brl(x.total)}</h2><button class="fechar" type="button" data-fechar aria-label="Fechar">×</button></div>${blocoLoja(x.lojas[0],x.faltam)}`;
  dlg.showModal?dlg.showModal():dlg.setAttribute("open","");return}
 if("fechar" in t.dataset){dlg.close();return}
 if(t.dataset.copiar){const ok=await copia(t.dataset.copiar);snack(ok?"Link copiado. Cole na barra de endereço do navegador, não no app.":"Não deu para copiar sozinho. Copie o link abaixo.");
  const b=t.parentElement.querySelector(".car-link");if(b){b.classList.remove("oculto");const i=b.querySelector("input");i.focus();i.select()}return}
 if("meuLink" in t.dataset){const ok=await copia(location.href.split("#")[0]);snack(ok?"Link copiado. Guarde: é a única forma de voltar aqui.":"Copie o endereço da barra do navegador.");return}});
document.addEventListener("change",e=>{const c=e.target.closest("[data-sel]");if(!c)return;if(c.checked)delete E.des[c.dataset.sel];else E.des[c.dataset.sel]=true;salva();
 const ab=dlg.open&&fol.querySelector("[data-fechar]");pinta();if(ab){const id=volta&&volta.dataset.ver;const ps=partes(),its=ps.length>1?ps.find(p=>p.k===parte).its:D.itens,x=comparar(its,"uma").ranking.find(z=>z.id===id);
 if(x)fol.innerHTML=`<div class="folha-cab"><h2>${esc(nome(x.id))} · ${brl(x.total)}</h2><button class="fechar" type="button" data-fechar aria-label="Fechar">×</button></div>${blocoLoja(x.lojas[0],x.faltam)}`}});
dlg.addEventListener("click",e=>{if(e.target===dlg)dlg.close()});dlg.addEventListener("close",()=>{if(volta&&document.body.contains(volta))volta.focus()});
pinta();
// busca (05/12/2026): sem diferenciar acento nem maiúscula; procura na descrição, na marca e no nome do produto em cada loja
(function(){const i=document.getElementById("busca"),rs=document.getElementById("busca-res");if(!i||!rs)return;const lp=document.querySelector("[data-limpa]");
 const nb=t=>String(t||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
 const res=it0=>{const it=efetivo(it0),of=Object.values(ofertas(it)).sort((a,b)=>a.custo-b.custo||a.l.localeCompare(b.l));
  const st=it.s==="ok"?"":it.s==="escolher"?"A lista não diz qual comprar: escolha a opção em “Escolha o produto”.":it.s==="semPreco"?(it.nt||"Nenhuma loja tem"):"Pesquisa na próxima atualização";
  return`<article class="res"><b>${qd(it)}</b>${it.mc?`<span class="leg">Marca ${esc(it.mc)}${it.ex?" (exigida)":""}</span>`:""}${E.des[it.id]?'<span class="leg">Desmarcado: fora da compra neste navegador.</span>':""}
  ${of.length?`<ul class="ofs">${of.map((o,j)=>`<li class="of"><span class="tx"><b>${esc(nome(o.l))}${tagOrc(o.l)}${j||of.length<2?"":'<span class="tag">mais barata</span>'}</b><span>${esc(o.n||(ehOrc(o.l)?"Preço do orçamento":""))}${o.e>1&&!ehOrc(o.l)?" · embalagem com "+o.e:""}</span></span>
   <span class="pr"><b>${brl(o.custo)}</b>${o.compras>1?`<span>${o.compras} × ${brl(o.p)}</span>`:""}${/^https:\/\//.test(o.u||"")?`<a href="${esc(o.u)}" target="_blank" rel="noopener sponsored">Ver ↗</a>`:""}</span></li>`).join("")}</ul>`:`<p class="leg" style="margin-top:6px">${esc(st)}</p>`}</article>`};
 const filtra=()=>{const t=nb(i.value),ps=t?t.split(" "):[];document.body.classList.toggle("buscando",!!t);lp.classList.toggle("oculto",!i.value);
  if(!t){rs.classList.add("oculto");rs.innerHTML="";return}
  const its=D.itens.filter(it=>{const b=nb([it.d,it.mc,...(it.of||[]).map(o=>o.n),...(it.op||[]).map(o=>o.d)].join(" "));return ps.every(p=>(" "+b).includes(" "+p))});
  const q=esc(i.value.trim());
  rs.innerHTML=its.length?`<p role="status"><b>${its.length} ${its.length===1?"item":"itens"}</b> com “${q}” <button type="button" class="lk" data-limpar>Limpar busca</button></p><p class="leg" style="margin-top:-8px">O preço de cada loja, do mais barato ao mais caro, para a quantidade da lista. Sem frete.</p>${its.map(res).join("")}`
   :`<div class="vazio" role="status"><b>Nenhum item da lista com “${q}”.</b><span class="leg">A busca procura no começo das palavras: tente “cad” para caderno. Limpe a busca para ver a lista inteira.</span><button type="button" class="bt esc" style="width:auto" data-limpar>Limpar busca</button></div>`;
  rs.classList.remove("oculto")};
 const limpa=()=>{i.value="";filtra();i.focus()};
 i.addEventListener("input",filtra);lp.addEventListener("click",limpa);rs.addEventListener("click",e=>{if(e.target.closest("[data-limpar]"))limpa()});
 i.addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();i.blur()}else if(e.key==="Escape"&&i.value){e.preventDefault();limpa()}});
 try{const b=new URLSearchParams(location.search).get("busca");if(b){i.value=b.slice(0,60);filtra()}}catch(x){}})();
})();"""


def _quando(s):
    from gerar_site import BRT, iso
    try:
        return iso(s).astimezone(BRT).strftime("%d/%m, %Hh%M")
    except Exception:
        return ""


def form_orc(form, codigo):
    """Formulário de orçamento da página da lista: mesmo Google Forms das listas (nome "orçamento: <loja>")."""
    from gerar_site import e
    c = (form or {}).get("campos") or {}
    if not (form and form.get("acao") and all(c.get(k) for k in ("texto", "link", "nome", "codigo"))):
        return ""
    return f"""<details class="mandar"><summary><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 2h14v20l-2.5-1.5L14 22l-2-1.5-2 1.5-2.5-1.5L5 22z"/><path d="M9 7h6M9 11h6M9 15h4"/></svg>Mandar orçamento de loja</summary>
<form data-orc action="{e(form["acao"])}" method="POST" novalidate>
<div class="campo"><label for="oc-loja">Nome da loja</label><input id="oc-loja" maxlength="60" autocomplete="off" placeholder="Ex.: Papelaria Central"></div>
<div class="campo"><span class="rot" id="oc-como">Como você tem o orçamento?</span>
<div class="seg" role="group" aria-labelledby="oc-como"><button type="button" data-om="colar" aria-pressed="true">Colar o texto</button><button type="button" data-om="arquivo" aria-pressed="false">PDF ou Word</button><button type="button" data-om="link" aria-pressed="false">Foto ou link</button></div></div>
<div class="campo" data-op="colar"><label for="oc-texto">Cole o orçamento aqui</label><p class="dica">Do jeito que a loja mandou (WhatsApp, e-mail), com os preços.</p>
<textarea id="oc-texto" name="{e(c["texto"])}" maxlength="12000" placeholder="2 cadernos brochura 96 fls ... R$ 25,80&#10;Cola bastão 40 g ... R$ 6,50&#10;…"></textarea></div>
<div class="campo oculto" data-op="arquivo"><div class="arq"><button class="bt contorno" type="button" data-escolher>Escolher o arquivo</button><p>Aceita PDF e Word (.docx). O arquivo é lido no seu aparelho: só o texto vai pra coruja.</p><p class="stt" data-arq-st role="status" aria-live="polite"></p>
<input id="oc-arq" type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" class="oculto" tabindex="-1" aria-hidden="true"></div></div>
<div class="campo oculto" data-op="link"><label for="oc-link">Link da foto ou do arquivo na nuvem</label><p class="dica">Tirou foto do orçamento? Ponha no Google Drive, OneDrive, Dropbox ou iCloud, compartilhe como “qualquer pessoa com o link” e cole aqui.</p>
<input id="oc-link" name="{e(c["link"])}" type="url" inputmode="url" maxlength="500" placeholder="https://drive.google.com/…"></div>
<input type="hidden" name="{e(c["nome"])}" data-nome><input type="hidden" name="{e(c["codigo"])}" value="{e(codigo)}">
<button class="bt esc" type="submit">Mandar o orçamento pra coruja</button>
<p class="stt" data-st role="status" aria-live="polite"></p>
<p class="leg">A coruja lê o orçamento na próxima atualização (por volta das 12h e das 22h) e põe o preço em cada item da sua lista. Não peço nome, e-mail nem telefone.</p>
</form></details>"""


BUSCA_MIN = 6   # 05/12/2026: a busca só aparece em lista com 6 itens ou mais
BUSCA_L = ('<div class="busca-l"><div class="in"><div class="busca" role="search"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/></svg>'
           '<label class="oculto" for="busca">Buscar item da lista</label><input id="busca" type="search" placeholder="Buscar item da lista" autocomplete="off" enterkeyhint="search" maxlength="60">'
           '<button type="button" class="limpa oculto" data-limpa aria-label="Limpar a busca">×</button></div></div></div><div class="in busca-res oculto" id="busca-res" aria-live="polite"></div>')


def pagina(d, agora, form=None):
    from gerar_site import BRT, OWL, OWL_LUPA, e
    atual = agora.astimezone(BRT).strftime("%d/%m às %Hh%M")
    n = len(d["itens"])
    st = (f"{n} {'item' if n == 1 else 'itens'}" + (f" · preços de {_quando(d['atualizadoEm'])}" if d["atualizadoEm"] else (" · pesquisando os preços" if n else "")))
    dados = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    favicon = "data:image/svg+xml," + OWL.replace('aria-hidden="true" ', "").replace("#", "%23").replace('"', "'")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sua lista escolar · Achados da Coruja</title><meta name="robots" content="noindex,nofollow,noarchive"><meta name="referrer" content="no-referrer">
<meta name="theme-color" content="#1E0619"><link rel="icon" href="{favicon}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Inter+Tight:wght@900&family=Fraunces:ital,opsz,wght@1,9..144,400;1,9..144,500&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<header class="hero"><div class="in">
<a class="marca" href="../../"><span class="owl">{OWL_LUPA}</span>Vigia <em>de</em> Preço</a>
<h1>Sua lista <em>escolar</em></h1>
{f'<p class="nomel">{e(d["nome"])}</p>' if d["nome"] else ""}<p class="st">{e(st)}</p>
<div class="acoes"><button class="bt lima" type="button" data-meu-link>Copiar meu link</button><a class="bt cont" href="../../lista-escolar/">Mandar outra lista</a></div>
</div></header>
{BUSCA_L if len(d["itens"]) >= BUSCA_MIN else ""}<main class="in" id="app"></main>
{f'<section class="in orcs" aria-labelledby="orc-h"><h2 id="orc-h">Orçamentos de lojas sem site</h2><div id="orc-lista"></div>{form_orc(form, d["codigo"])}</section>' if d["itens"] else ""}
<div class="in"><p class="fim"><b>Esta página é só sua.</b> Ela não tem seu nome nem contato e não aparece no Google, mas quem tiver o link consegue ver. Desmarcar itens e escolher opções fica salvo só neste navegador. Preços à vista, sem frete, conferidos nas lojas; podem mudar a qualquer momento: confira na loja antes de pagar. Links de afiliado: posso ganhar comissão, sem custo extra pra você. Como associado da Amazon, ganho com compras qualificadas. Atualizada em {atual}. <a href="../../avisos.html">Avisos</a></p></div>
<dialog id="folha" aria-label="Itens da loja"><div class="folha" id="folha-c"></div></dialog>
<template id="owl">{OWL}</template>
<script type="application/json" id="dados">{dados}</script>
{'<script src="../../lista-escolar/ler-arquivo.js"></script>' if form_orc(form, d["codigo"]) and d["itens"] else ""}<script>{JS}</script></body></html>
"""


def gerar_listas(dados, saida, agora, form=None):
    """Escreve saida/lista/<código>/index.html e apaga as pastas de códigos que não existem mais. Devolve os códigos."""
    paginas = montar(dados or {})
    base_ = Path(saida) / "lista"
    base_.mkdir(parents=True, exist_ok=True)
    for cod, d in paginas.items():
        p = base_ / cod
        p.mkdir(exist_ok=True)
        (p / "index.html").write_text(pagina(d, agora, form), encoding="utf-8")
    for p in base_.iterdir():
        if p.is_dir() and p.name not in paginas:
            for f in p.iterdir():
                f.unlink()
            p.rmdir()
    return sorted(paginas)


# ---------- página pública de envio: /lista-escolar/ ----------
NUVEM = ["drive.google.com", "docs.google.com", "1drv.ms", "onedrive.live.com", "sharepoint.com", "dropbox.com", "icloud.com"]

CSS_ENVIO = """*{box-sizing:border-box;margin:0;padding:0;min-width:0}
:root{--ameixa:#2D0A27;--noite:#1E0619;--lima:#D4EE1A;--lilas:#E9B8FF;--creme:#F6F1E9;--creme2:#EDE4D6;--texto:#4A3A47;--suave:#6E5A69;--claro:#D9CCD5;--linha:rgba(45,10,39,.12);
--serif:"Fraunces",Georgia,serif;--disp:"Inter Tight",Inter,system-ui,sans-serif}
html{background:var(--noite)}
body{font:16px/1.5 Inter,system-ui,sans-serif;color:var(--ameixa);background:var(--creme);overflow-x:clip;-webkit-font-smoothing:antialiased}
em{font-family:var(--serif);font-style:italic;font-weight:500}
.in{max-width:1120px;margin:0 auto;padding:0 20px}
.hero{background:var(--noite);color:var(--creme);padding:20px 0 56px;position:relative;overflow:hidden;isolation:isolate}
.hero:before{content:"";position:absolute;right:-180px;top:-120px;width:520px;height:520px;border-radius:50%;background:radial-gradient(closest-side,rgba(212,238,26,.18),rgba(212,238,26,0));z-index:-1}
.barra{display:flex;align-items:center;justify-content:space-between;gap:12px}
.marca{display:inline-flex;align-items:center;gap:10px;font-family:var(--disp);font-weight:900;font-size:20px;letter-spacing:-.03em;color:var(--creme);text-decoration:none}
.marca em{color:var(--lilas);font-weight:400}.marca .owl{width:48px}.marca svg{width:100%;height:auto;display:block}
.voltar{color:var(--claro);font-size:15px;font-weight:600;text-decoration:none;min-height:44px;display:inline-flex;align-items:center}
.palco{display:grid;gap:36px;margin-top:36px}
@media(min-width:940px){.palco{grid-template-columns:1fr 1.05fr;gap:56px;align-items:start}}
h1{font-family:var(--disp);font-weight:900;font-size:clamp(44px,7vw,76px);line-height:.92;letter-spacing:-.045em}
h1 em{display:block;color:var(--lilas);font-weight:400}
.intro{color:var(--claro);margin-top:18px;font-size:18px;max-width:46ch}
.passos{list-style:none;counter-reset:p;display:grid;gap:14px;margin-top:28px}
.passos li{counter-increment:p;display:flex;gap:14px;align-items:flex-start;color:var(--claro);font-size:16px}
.passos li:before{content:counter(p);flex:none;width:32px;height:32px;border-radius:50%;background:var(--lima);color:var(--ameixa);font:900 16px var(--disp);display:grid;place-items:center}
.passos b{color:var(--creme)}
.lojas{display:flex;flex-wrap:wrap;gap:8px;margin-top:26px}
.lojas span{font-size:13px;font-weight:600;color:var(--creme);border:1px solid rgba(246,241,233,.22);border-radius:999px;padding:5px 12px}
.cartao{background:var(--creme);color:var(--ameixa);border-radius:28px;padding:22px;display:grid;gap:18px;box-shadow:0 30px 60px -30px rgba(0,0,0,.6)}
@media(min-width:600px){.cartao{padding:30px}}
.cartao h2{font-family:var(--disp);font-weight:900;font-size:26px;letter-spacing:-.03em;line-height:1.1}
.seg{display:flex;background:var(--creme2);border-radius:16px;padding:4px;gap:4px}
.seg button{flex:1;min-height:48px;border:0;border-radius:12px;background:transparent;font:600 14px Inter,sans-serif;color:var(--texto);cursor:pointer;padding:4px 8px;line-height:1.2}
.seg button[aria-pressed=true]{background:#fff;color:var(--ameixa);box-shadow:0 1px 0 rgba(45,10,39,.12),0 0 0 1px var(--linha)}
.campo{display:grid;gap:8px}
label,.rot{font-size:15px;font-weight:700}
.dica{font-size:14px;color:var(--suave);margin-top:-4px}
input,textarea{font:inherit;font-size:16px;color:var(--ameixa);background:#fff;border:1.5px solid rgba(45,10,39,.18);border-radius:14px;padding:13px 15px;min-height:52px;width:100%}
textarea{min-height:200px;resize:vertical;line-height:1.45}
input:focus,textarea:focus{outline:none;border-color:var(--ameixa);box-shadow:0 0 0 4px rgba(212,238,26,.45)}
[aria-invalid=true]{border-color:#C2410C}
.erro-campo{font-size:14px;font-weight:600;color:#B42318}
.arq{display:grid;gap:10px;justify-items:start;border:1.5px dashed rgba(45,10,39,.3);border-radius:16px;padding:18px;background:#fff}
.arq p{font-size:14px;color:var(--suave)}
.bt{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:52px;padding:0 24px;border-radius:999px;font:700 16px Inter,sans-serif;border:0;cursor:pointer;text-decoration:none;text-align:center}
.bt svg{width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.bt.lima{background:var(--lima);color:var(--ameixa)}
.bt.esc{background:var(--ameixa);color:var(--creme)}
.bt.contorno{background:#fff;color:var(--ameixa);border:1.5px solid var(--ameixa);min-height:48px}
.cartao form>.bt{width:100%}
.status{font-size:15px;font-weight:600;min-height:1.5em}.status:empty{display:none}
.aviso{font-size:14px;color:var(--suave)}
:focus-visible{outline:2px solid var(--ameixa);outline-offset:3px}.hero :focus-visible{outline-color:var(--lima)}
.ok{background:var(--lima);border-radius:20px;padding:22px;display:grid;gap:12px}
.ok .t{font-family:var(--disp);font-weight:900;font-size:28px;letter-spacing:-.02em;line-height:1.05}
.ok .l{background:#fff;border-radius:12px;padding:12px 14px;word-break:break-all;font-weight:700}
.ok .l a{color:var(--ameixa)}
.ok .bt{width:100%}
.minhas{background:#fff;border:1px solid var(--linha);border-radius:16px;padding:14px 16px;display:grid;gap:6px}
.minhas b{font-size:15px}.minhas ul{list-style:none;display:grid;gap:2px}
.minhas a{color:var(--ameixa);font-weight:600;display:inline-flex;min-height:36px;align-items:center}
.como{padding:64px 0 24px}
.como h2{font-family:var(--disp);font-weight:900;font-size:clamp(30px,4vw,44px);letter-spacing:-.04em;line-height:1}
.como h2 em{color:#8A3FD1;font-weight:400}
.grade{display:grid;gap:14px;margin-top:28px}
@media(min-width:760px){.grade{grid-template-columns:repeat(2,1fr)}}
@media(min-width:1040px){.grade{grid-template-columns:repeat(4,1fr)}}
.grade div{background:#fff;border:1px solid var(--linha);border-radius:20px;padding:20px;display:grid;gap:6px;align-content:start}
.grade b{font-size:17px;line-height:1.25}.grade p{font-size:15px;color:var(--texto)}
.grade i{font-style:normal;display:grid;place-items:center;width:40px;height:40px;border-radius:12px;background:var(--lima);font:900 18px var(--disp);margin-bottom:6px}
.miudo{font-size:13px;color:var(--suave);padding:24px 20px 48px;max-width:1120px;margin:0 auto}
.miudo a{color:var(--ameixa)}
.oculto{display:none!important}
@media (prefers-reduced-motion:no-preference){.palco{animation:entra .5s ease-out}@keyframes entra{from{opacity:0;transform:translateY(8px)}}}
"""

JS_ENVIO = r"""(function(){
var f=document.querySelector("[data-lista]");if(!f)return;var st=f.querySelector("[data-status]"),ok=document.querySelector("[data-ok]");
var NUVEM=%NUVEM%,modo="colar",tx=f.querySelector("#ls-texto"),lk=f.querySelector("#ls-link"),ci=f.querySelector("[data-codigo]");
function url(c){return location.origin+"/lista/"+c+"/"}
function novo(){var a="23456789abcdefghjkmnpqrstuvwxyz",r=new Uint32Array(10),s="";crypto.getRandomValues(r);for(var i=0;i<10;i++)s+=a[r[i]%a.length];return s}
function nuvem(t){try{var u=new URL(String(t||"").trim());if(u.protocol!=="https:")return null;var h=u.hostname.toLowerCase();return NUVEM.some(function(d){return h===d||h.endsWith("."+d)})?u.href:null}catch(e){return null}}
function marca(el,ruim){var er=document.getElementById(el.id+"-erro");el.setAttribute("aria-invalid",ruim?"true":"false");if(er)er.classList.toggle("oculto",!ruim)}
function mostra(m){modo=m;f.querySelectorAll("[data-modo]").forEach(function(b){b.setAttribute("aria-pressed",b.dataset.modo===m)});
 f.querySelectorAll("[data-painel]").forEach(function(p){p.classList.toggle("oculto",p.dataset.painel!==m)})}
f.querySelectorAll("[data-modo]").forEach(function(b){b.addEventListener("click",function(){mostra(b.dataset.modo)})});
var fi=f.querySelector("#ls-arq"),fs=f.querySelector("[data-arq-status]");
f.querySelector("[data-escolher]").addEventListener("click",function(){fi.click()});
fi.addEventListener("change",async function(){var a=fi.files&&fi.files[0];fi.value="";if(!a)return;fs.textContent="Lendo o arquivo…";
 try{var r=await escLerArquivo(a);if(r.erro){fs.textContent=r.erro;return}
  if(r.fotos||!r.texto){fs.textContent="Este PDF é uma imagem digitalizada e não dá para ler aqui. Coloque o arquivo no Google Drive e cole o link na opção “Link da nuvem”.";return}
  tx.value=r.texto.slice(0,12000);mostra("colar");var n=r.texto.split(/\n/).filter(function(x){return x.trim()}).length;
  st.textContent="Li "+n+" linhas do arquivo. Confira o texto abaixo e mande.";tx.focus()}
 catch(e){fs.textContent="Não deu para ler o arquivo. Tente de novo ou cole o texto."}});
try{var ls=JSON.parse(localStorage.getItem("coruja.listas")||"[]").filter(function(x){return x&&/^[a-z2-9]{10}$/.test(x.c)});
 if(ls.length){var m=document.querySelector("[data-minhas]");m.querySelector("ul").innerHTML=ls.slice().reverse().map(function(x){var d=new Date(x.em);
  return'<li><a href="'+url(x.c)+'">'+(x.n?x.n.replace(/[&<>"]/g,""):"Lista de "+("0"+d.getDate()).slice(-2)+"/"+("0"+(d.getMonth()+1)).slice(-2))+" →</a></li>"}).join("");m.classList.remove("oculto")}}catch(e){}
f.addEventListener("submit",function(ev){ev.preventDefault();var erros=[];
 if(modo==="link"){var u=nuvem(lk.value);marca(lk,!u);if(!u)erros.push(lk);else lk.value=u;tx.value=""}
 else{var v=tx.value.trim(),ruim=v.replace(/\s/g,"").length<8;marca(tx,ruim);if(ruim)erros.push(tx);lk.value="";if(modo==="arquivo"&&ruim){mostra("colar")}}
 if(erros.length){st.textContent=modo==="link"?"Cole um link do Google Drive, OneDrive, Dropbox ou iCloud.":"Cole a lista ou escolha o arquivo.";erros[0].focus();return}
 var cod=novo();ci.value=cod;var b=f.querySelector("button[type=submit]"),t=setTimeout(function(){st.textContent="Enviando…"},300);b.disabled=true;
 fetch(f.action,{method:"POST",mode:"no-cors",body:new FormData(f)}).then(function(){clearTimeout(t);st.textContent="";
  try{var a=JSON.parse(localStorage.getItem("coruja.listas")||"[]");a.push({c:cod,n:(f.querySelector("#ls-nome").value||"").trim().slice(0,60),em:new Date().toISOString()});localStorage.setItem("coruja.listas",JSON.stringify(a.slice(-20)))}catch(e){}
  f.classList.add("oculto");var h2=document.querySelector(".cartao>h2");if(h2)h2.classList.add("oculto");var al=ok.querySelector("[data-meu-a]");al.href=url(cod);al.textContent=url(cod).replace(/^https?:\/\//,"");ok.classList.remove("oculto");
  ok.querySelector("[data-meu-copiar]").onclick=function(e){var bb=e.currentTarget,o=bb.textContent;Promise.resolve().then(function(){return navigator.clipboard.writeText(url(cod))}).then(function(){bb.textContent="Link copiado"},function(){bb.textContent="Copie o link acima"}).then(function(){setTimeout(function(){bb.textContent=o},2500)})};
  ok.focus()})
 .catch(function(){clearTimeout(t);st.textContent="Não consegui enviar agora. O que você colou continua aqui; tente de novo em instantes.";b.disabled=false})})})();"""


def pagina_envio(form, agora):
    """Página pública /lista-escolar/ com o formulário. `form` = config.json › "lista":
    {"acao": URL formResponse do Google Forms, "campos": {"texto", "link", "nome", "codigo"}}. Sem configuração, só o convite."""
    from gerar_site import BRT, OWL, OWL_LUPA, OWL_ETIQUETA, CANAL, ICONES, e
    atual = agora.astimezone(BRT).strftime("%d/%m, %Hh%M")
    favicon = "data:image/svg+xml," + OWL.replace('aria-hidden="true" ', "").replace("#", "%23").replace('"', "'")
    pronto = bool(form and form.get("acao") and all((form.get("campos") or {}).get(k) for k in ("texto", "link", "codigo")))
    if pronto:
        c = form["campos"]
        nome_in = (f'<div class="campo"><label for="ls-nome">Nome da lista <span style="font-weight:500;color:var(--suave)">(opcional)</span></label>'
                   f'<p class="dica" id="ls-nome-dica">Ex.: 3º ano 2027. Não precisa pôr o nome da criança.</p>'
                   f'<input id="ls-nome" name="{e(c["nome"])}" maxlength="60" autocomplete="off" aria-describedby="ls-nome-dica"></div>') if c.get("nome") else '<input id="ls-nome" type="hidden">'
        corpo = f"""<div class="cartao"><h2>Mande a sua lista</h2>
<div class="minhas oculto" data-minhas><b>Suas listas neste navegador</b><ul></ul></div>
<form data-lista action="{e(form["acao"])}" method="POST" novalidate>
<div class="campo"><span class="rot" id="ls-como">Como você tem a lista?</span>
<div class="seg" role="group" aria-labelledby="ls-como"><button type="button" data-modo="colar" aria-pressed="true">Colar o texto</button><button type="button" data-modo="arquivo" aria-pressed="false">PDF ou Word</button><button type="button" data-modo="link" aria-pressed="false">Link da nuvem</button></div></div>
<div class="campo" data-painel="colar"><label for="ls-texto">Cole a lista aqui</label><p class="dica" id="ls-texto-dica">Do jeito que a escola mandou, com as quantidades. Pode ter materiais e livros juntos.</p>
<textarea id="ls-texto" name="{e(c["texto"])}" maxlength="12000" placeholder="4 cadernos brochura capa dura 96 folhas&#10;1 caixa de lápis de cor 24 cores&#10;2 colas bastão 40 g&#10;…" aria-describedby="ls-texto-dica ls-texto-erro"></textarea>
<p class="erro-campo oculto" id="ls-texto-erro">Cole a lista de material, com um item por linha.</p></div>
<div class="campo oculto" data-painel="arquivo"><div class="arq"><button class="bt contorno" type="button" data-escolher><svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/></svg>Escolher o arquivo</button>
<p>Aceita PDF e Word (.docx). O arquivo é lido no seu aparelho e não é enviado: só o texto da lista vai pra coruja.</p><p class="status" data-arq-status role="status" aria-live="polite"></p>
<input id="ls-arq" type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" class="oculto" tabindex="-1" aria-hidden="true"></div></div>
<div class="campo oculto" data-painel="link"><label for="ls-link">Link do arquivo na nuvem</label><p class="dica" id="ls-link-dica">Google Drive, OneDrive, Dropbox ou iCloud, compartilhado como “qualquer pessoa com o link”. Serve também para a foto da lista.</p>
<input id="ls-link" name="{e(c["link"])}" type="url" inputmode="url" maxlength="500" placeholder="https://drive.google.com/…" aria-describedby="ls-link-dica ls-link-erro">
<p class="erro-campo oculto" id="ls-link-erro">Cole um link do Google Drive, OneDrive, Dropbox ou iCloud, começando com https://.</p></div>
{nome_in}
<input type="hidden" name="{e(c["codigo"])}" data-codigo>
<button class="bt lima" type="submit">Mandar a lista pra coruja</button>
<p class="status" data-status role="status" aria-live="polite"></p>
<p class="aviso">Não precisa de cadastro. Não peço nome, e-mail nem telefone.</p>
</form>
<div class="ok oculto" data-ok tabindex="-1"><p class="t">Lista recebida!</p>
<p>Este é o seu link. Nele aparece a comparação: onde a lista sai mais barata, loja por loja, e o carrinho montado quando a loja deixa.</p>
<p class="l"><a data-meu-a href="#"></a></p><button class="bt esc" type="button" data-meu-copiar>Copiar link</button>
<p>A coruja separa os itens e pesquisa os preços. A comparação fica pronta no seu link em até 1 dia (a página é atualizada por volta das 12h e das 22h). Guarde o link: ele não tem seu nome e é a única forma de entrar. Neste navegador ele fica salvo.</p>
<a class="bt esc" href="{CANAL}" rel="noopener" target="_blank">{ICONES["whatsapp"]}Seguir o canal da coruja no WhatsApp</a></div></div>"""
        scripts = '<script src="ler-arquivo.js"></script><script>' + JS_ENVIO.replace("%NUVEM%", json.dumps(NUVEM)) + "</script>"
    else:
        corpo = f'<div class="cartao"><h2>Em breve</h2><p>O envio de listas abre em instantes. Volte mais tarde.</p><div style="width:120px">{OWL_ETIQUETA}</div></div>'
        scripts = ""
    lojas = "".join(f"<span>{x}</span>" for x in ("Kalunga", "Magazine Luiza", "Casas Bahia", "Amazon", "Mercado Livre", "Livrarias"))
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lista de material escolar mais barata · Achados da Coruja</title>
<meta name="description" content="Mande a lista de material da escola e veja em qual loja ela sai mais barata: tudo numa loja só ou dividido, com o carrinho montado. Grátis, sem cadastro.">
<meta property="og:title" content="Lista escolar sem garimpo · Achados da Coruja"><meta property="og:description" content="A coruja pesquisa cada item da lista e mostra onde o pacote sai mais barato."><meta property="og:type" content="website">
<meta name="theme-color" content="#1E0619"><link rel="icon" href="{favicon}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Inter+Tight:wght@900&family=Fraunces:ital,opsz,wght@1,9..144,400;1,9..144,500&display=swap" rel="stylesheet">
<style>{CSS_ENVIO}</style></head><body>
<header class="hero"><div class="in">
<div class="barra"><a class="marca" href="../"><span class="owl">{OWL_LUPA}</span>Vigia <em>de</em> Preço</a><a class="voltar" href="../">← Ver os achados</a></div>
<div class="palco"><div>
<h1>Lista escolar <em>sem garimpo</em></h1>
<p class="intro">Mande a lista de material da escola. A coruja procura cada item nas lojas e mostra onde o pacote sai mais barato: tudo numa loja só ou dividido.</p>
<ol class="passos"><li><span><b>Mande a lista</b> do jeito que a escola entregou: texto, PDF, Word ou link.</span></li><li><span><b>A coruja pesquisa</b> cada item, inclusive os livros, pelo preço à vista e sem frete.</span></li><li><span><b>Você compara</b> no seu link: a loja mais barata, quanto economiza dividindo e o carrinho montado.</span></li></ol>
<div class="lojas" aria-label="Lojas pesquisadas">{lojas}</div></div>
{corpo}</div></div></header>
<section class="como in" aria-labelledby="como-h"><h2 id="como-h">Como a coruja <em>compara</em></h2>
<div class="grade"><div><i>1</i><b>Marca só quando a escola exige</b><p>Sem marca exigida, vale o mais barato que atende à descrição: número de folhas, tamanho, cores.</p></div>
<div><i>2</i><b>Na dúvida, você escolhe</b><p>Se a lista não diz exatamente o que comprar, a coruja traz 2 ou 3 opções para você escolher.</p></div>
<div><i>3</i><b>Uma loja ou várias</b><p>Veja o total em cada loja, com quantos itens ela tem, e quanto economiza dividindo em até 5 lojas.</p></div>
<div><i>4</i><b>Carrinho pronto</b><p>Na Amazon e nas lojas que aceitam, um botão põe todos os itens no carrinho. Nas outras, um link por item.</p></div></div></section>
<p class="miudo">Preços à vista, sem frete, conferidos nas lojas; podem mudar a qualquer momento. Links de afiliado: posso ganhar comissão, sem custo extra pra você. Como associado da Amazon, ganho com compras qualificadas. · <a href="../avisos.html">Avisos</a> · Atualizada em {atual}.</p>
{scripts}</body></html>
"""


def gerar_envio(form, saida, agora):
    d = Path(saida) / "lista-escolar"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(pagina_envio(form, agora), encoding="utf-8")
    (d / "ler-arquivo.js").write_text((Path(__file__).resolve().parent / "ler_arquivo.js").read_text(encoding="utf-8"), encoding="utf-8")
