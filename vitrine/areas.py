#!/usr/bin/env python3
"""Área de quem sugere (03/12/2026, pedido da usuária): cada pessoa que sugere um produto pelo formulário
do site recebe um link secreto, achadosdacoruja.pages.dev/minha/<código>/, onde vê os produtos que pediu:
preço de hoje, média de 12 meses, menor preço já visto, gráfico dos últimos 12 meses e o preço em cada loja.

Entrada (dados do banco do Vigia, juntados pela tarefa da vitrine num único JSON):
  {"sugestoes": [{"id", "data": {codigo, produto, link, em, status, itemIds}}],
   "items":     [{"id", "data": {...documento de items...}}],
   "history":   [{"id": "<itemId>_<AAAA-MM>", "data": {"obs": {...}}}]}

Regras:
- O código tem 10 caracteres de [a-z2-9]; outro formato é ignorado (o código vira nome de pasta).
- Sugestão `analise` aparece como "Em análise"; `recusada` como "Não entrou na lista por enquanto";
  `vigiando` mostra os itens de `itemIds` (o casal escolhe o produto; a rotina nunca liga sozinha).
- Item com nome começando por "[teste]" só aparece em código que também começa por "teste" (testes).
- Preço de cada loja: o menor preço da loja nas observações das últimas 36 h, sem as marcadas
  "conferir" e sem agregador (comparador não é loja). Gráfico: menor preço de cada mês, 12 meses,
  respeitando `historicoDesde`. Média e menor preço já visto vêm do resumo do item (media12m, minimoProprio).
- A página não tem nome, @ nem contato da pessoa e leva noindex; nenhum link público aponta para ela.
"""
import html, json, re
from urllib.parse import urlsplit, urlunsplit
from datetime import timedelta
from pathlib import Path

CODIGO = re.compile(r"^[a-z2-9]{10}$")
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _iso(s):
    from gerar_site import iso
    return iso(s)


def descricao(it):
    partes = [it.get("marca"), it.get("modelo"), it.get("tamanho") if it.get("tamanho") not in (None, "", "Não se aplica") else None,
              it.get("variacaoOutra"), it.get("voltagem")]
    vistos, out = set(), []
    for p in partes:
        p = (p or "").strip()
        if p and p.lower() not in vistos and p.lower() not in (it.get("nome") or "").lower():
            vistos.add(p.lower()); out.append(p)
    return " · ".join(out)


def observacoes(hist_docs, item_id, desde=None):
    obs = []
    for h in hist_docs:
        if not str(h.get("id", "")).startswith(item_id + "_"):
            continue
        for o in ((h.get("data") or {}).get("obs") or {}).values():
            if not isinstance(o, dict) or o.get("conferir") or o.get("fonte") == "agregador":
                continue
            try:
                d, p = _iso(o["data"]), float(o["preco"])
            except (KeyError, TypeError, ValueError):
                continue
            if p <= 0 or (desde and d < desde):
                continue
            obs.append({"data": d, "preco": p, "loja": o.get("loja") or "Loja", "link": o.get("link") or ""})
    return obs


AMAZON_TAG = "vigiadepre0e9-20"
ML_WORD, ML_TOOL = "mapr9806149", "98598675"
MAGALU_LOJA = "https://www.magazinevoce.com.br/magazinevigiadepreco"


def link_afiliado(url):
    """Link comissionado nas áreas de quem sugere (04/12/2026, pedido da usuária): quem vê a área não é o casal,
    então os links da Amazon, do Mercado Livre e da Magalu saem com a identificação de afiliada. Outras lojas e
    links que não são de produto voltam como vieram. Mesmas regras de divulgacao.py e link_magalu.py."""
    u = (url or "").strip()
    try:
        p = urlsplit(u)
    except ValueError:
        return u
    if p.scheme != "https":
        return u
    host = p.netloc.lower()
    if host == "amazon.com.br" or host.endswith(".amazon.com.br"):
        m = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", p.path)
        return f"https://www.amazon.com.br/dp/{m.group(1)}?tag={AMAZON_TAG}" if m else u
    if host == "mercadolivre.com.br" or host.endswith(".mercadolivre.com.br"):
        return urlunsplit(("https", p.netloc, p.path, f"matt_word={ML_WORD}&matt_tool={ML_TOOL}", ""))
    if host == "magazineluiza.com.br" or host.endswith(".magazineluiza.com.br"):
        if "/p/" not in p.path:
            return u
        return MAGALU_LOJA + (p.path if p.path.endswith("/") else p.path + "/")
    return u


def lojas_hoje(obs, agora):
    recentes = [o for o in obs if agora - o["data"] <= timedelta(hours=36)]
    por = {}
    for o in recentes:
        k = o["loja"].strip().lower()
        if k not in por or o["preco"] < por[k]["preco"]:
            por[k] = o
    lst = sorted(por.values(), key=lambda o: o["preco"])
    ult = max((o["data"] for o in recentes), default=None)
    return [{"loja": o["loja"], "preco": round(o["preco"], 2), "link": link_afiliado(o["link"]) if o["link"].startswith("https://") else ""} for o in lst], ult


def serie_12m(obs, agora):
    from gerar_site import BRT
    a = agora.astimezone(BRT)
    meses = []
    for i in range(11, -1, -1):
        y, m = a.year, a.month - i
        while m <= 0:
            m += 12; y -= 1
        meses.append((y, m))
    mins = {}
    for o in obs:
        d = o["data"].astimezone(BRT)
        k = (d.year, d.month)
        if k in meses and (k not in mins or o["preco"] < mins[k]):
            mins[k] = o["preco"]
    return [{"mes": MESES[m - 1], "preco": round(mins[(y, m)], 2) if (y, m) in mins else None} for y, m in meses]


def produto(it_doc, hist_docs, agora):
    it, iid = it_doc.get("data") or {}, it_doc["id"]
    desde = _iso(it["historicoDesde"]) if it.get("historicoDesde") else None
    obs = observacoes(hist_docs, iid, desde)
    lojas, ult = lojas_hoje(obs, agora)
    st = it.get("status")
    estado = "pausado" if st in ("pausado", "comprado") else ("aguardando" if st == "aguardando" or not lojas else "vigiando")
    media, minimo = it.get("media12m"), it.get("minimoProprio")
    hoje = lojas[0]["preco"] if lojas else None
    promo = bool(hoje and media and hoje <= media * 0.9)
    recorde = bool(hoje and minimo and hoje <= minimo)
    from gerar_site import BRT
    return {"id": iid, "estado": estado, "nome": it.get("nome") or "Produto", "desc": descricao(it), "categoria": it.get("categoria") or "",
            "hoje": hoje, "media": round(media, 2) if media else None, "minimo": round(minimo, 2) if minimo else None,
            "promo": promo, "recorde": recorde, "lojas": lojas, "serie": serie_12m(obs, agora),
            "conferido": ult.astimezone(BRT).strftime("%d/%m às %Hh%M") if ult else "", "foto": foto_loja(it.get("fotoUrl"))}


def foto_loja(u):
    """Endereço da foto do produto na página da loja (05/12/2026), usado quando não há foto da vitrine. Só https, sem aspas nem espaços."""
    u = (u or "").strip()
    return u if re.fullmatch(r"https://[^\s\"'<>]{8,500}", u) else None


def nome_sugestao(sd):
    """Nome de uma sugestão sem item: a descrição; sem ela (opcional desde 04/12/2026), a loja do link."""
    p = (sd.get("produto") or "").strip()
    if p:
        return p
    m = re.match(r"https?://(?:www\.)?([^/?#]+)", (sd.get("link") or "").strip())
    return f"Produto da {m.group(1)}" if m else "Produto sugerido"


def montar(dados, agora):
    """Devolve {codigo: [entradas]}; cada entrada é um produto ou uma sugestão sem item."""
    items = {d["id"]: d for d in dados.get("items") or []}
    hist = dados.get("history") or []
    areas = {}
    for s in dados.get("sugestoes") or []:
        sd = s.get("data") or {}
        cod = str(sd.get("codigo") or "").strip().lower()
        if not CODIGO.match(cod):
            continue
        teste = cod.startswith("teste")
        lst = areas.setdefault(cod, [])
        st = sd.get("status") or "analise"
        ids = [i for i in (sd.get("itemIds") or []) if i in items]
        if st == "vigiando" and ids:
            for iid in ids:
                nome = (items[iid].get("data") or {}).get("nome") or ""
                if nome.startswith("[teste]") and not teste:
                    continue
                if not any(x.get("id") == iid for x in lst):
                    lst.append(produto(items[iid], hist, agora))
        else:
            lst.append({"id": s["id"], "estado": "recusada" if st == "recusada" else "analise",
                        "nome": nome_sugestao(sd)[:140], "em": sd.get("em") or ""})
    return {c: v for c, v in areas.items() if v}


ICONES = {"analise": '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M16 16l4 4"/></svg>'}

CSS = """*{box-sizing:border-box;margin:0;padding:0;min-width:0}
:root{--ameixa:#2D0A27;--noite:#1E0619;--lima:#D4EE1A;--lilas:#E9B8FF;--creme:#F6F1E9;--creme2:#EDE4D6;--texto:#4A3A47;--suave:#6E5A69;--claro:#D9CCD5;--linha:rgba(45,10,39,.12);
--serif:"Fraunces",Georgia,serif;--disp:"Inter Tight",Inter,system-ui,sans-serif}
html{background:var(--noite)}
body{font:16px/1.5 Inter,system-ui,sans-serif;color:var(--ameixa);background:var(--creme);overflow-x:clip;-webkit-font-smoothing:antialiased}
em{font-family:var(--serif);font-style:italic;font-weight:500}
.in{max-width:880px;margin:0 auto;padding:0 20px}
.hero{background:var(--noite);color:var(--creme);padding:20px 0 40px}
.marca{display:inline-flex;align-items:center;gap:10px;font-family:var(--disp);font-weight:900;font-size:20px;letter-spacing:-.03em;color:var(--creme);text-decoration:none}
.marca em{color:var(--lilas);font-weight:400}.marca .owl{width:44px}.marca svg{width:100%;height:auto;display:block}
h1{font-family:var(--disp);font-weight:900;font-size:clamp(40px,8vw,64px);line-height:.95;letter-spacing:-.04em;margin-top:28px}
h1 em{display:block;color:var(--lilas);font-weight:400}
.intro{color:var(--claro);margin-top:16px;max-width:52ch}
.nums{display:flex;flex-wrap:wrap;gap:12px 28px;margin-top:24px}
.nums b{display:block;font-family:var(--disp);font-weight:900;font-size:30px;line-height:1}
.nums b.l{color:var(--lima)}.nums span{font-size:14px;color:var(--claro)}
.acoes{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}
.bt{display:inline-flex;align-items:center;gap:8px;min-height:48px;padding:0 22px;border-radius:999px;font:700 15px Inter,sans-serif;border:0;cursor:pointer;text-decoration:none}
.bt.lima{background:var(--lima);color:var(--ameixa)}
.bt.cont{background:transparent;color:var(--creme);border:1px solid rgba(246,241,233,.3)}
:focus-visible{outline:2px solid var(--ameixa);outline-offset:3px}.hero :focus-visible{outline-color:var(--lima)}
.linhas{list-style:none;background:#fff;border:1px solid var(--linha);border-radius:20px;overflow:hidden;margin:32px 0 16px}
.linhas li+li{border-top:1px solid var(--linha)}
.lin{display:flex;align-items:center;gap:14px;width:100%;min-height:120px;padding:14px 16px;background:none;border:0;font:inherit;color:inherit;text-align:left;cursor:pointer}
@media(hover:hover){.lin:hover{background:var(--creme)}}.lin:focus-visible{outline-offset:-4px}
.lin.parada{cursor:default}
.ft{flex:none;width:92px;height:92px;border-radius:14px;overflow:hidden;background:var(--tom,#F1E3F7);display:grid;place-items:center;position:relative}
.ft img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#fff}.ft .owl{width:62%;max-width:110px}.ft .owl svg{width:100%;height:auto;display:block}
.ft.tr{background:transparent;border:1.5px dashed var(--suave)}.ft.tr svg{width:36px;height:36px;stroke:var(--suave);fill:none;stroke-width:1.6}
.meio{flex:1;display:block}.nm{font-weight:700;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.mv{font-size:14px;color:var(--texto);margin-top:2px;line-height:1.4;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.lj{display:block;font-size:13px;color:var(--suave);margin-top:4px}
.pl{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;margin-top:8px}
.pr{font-family:var(--disp);font-weight:900;font-size:20px;white-space:nowrap}
.pos{font-size:13px;color:var(--suave);white-space:nowrap}
.pos.of{background:var(--lima);color:var(--ameixa);font-weight:700;padding:1px 8px;border-radius:6px}
.pos.rec{background:var(--lilas);color:var(--ameixa);font-weight:700;padding:1px 8px;border-radius:6px}
.pos.it{font-style:italic}
.dica-lista{font-size:14px;color:var(--suave)}
.vazio{background:#fff;border:1px solid var(--linha);border-radius:20px;padding:24px;margin:32px 0 16px}
dialog{border:0;padding:0;background:transparent;width:min(640px,100%);max-width:100%;max-height:92vh;margin:auto auto 0;color:inherit}
@media(min-width:700px){dialog{margin:auto}}
dialog::backdrop{background:rgba(30,6,25,.55)}
.card{background:#fff;border-radius:20px 20px 0 0;padding:20px;max-height:92vh;overflow:auto}
@media(min-width:700px){.card{border-radius:20px}}
.fechar{float:right;width:44px;height:44px;border-radius:50%;border:1px solid var(--linha);background:#fff;font-size:22px;cursor:pointer;margin:-6px -6px 0 8px;color:var(--ameixa)}
.topo{display:flex;gap:14px;align-items:flex-start}
@media(max-width:520px){.topo{flex-direction:column}.topo .ft{width:100%;height:160px}}
.chip{display:inline-block;font-size:13px;font-weight:600;padding:3px 10px;border-radius:999px;background:var(--creme2);color:var(--texto)}
.chip.promo{background:var(--lima);color:var(--ameixa)}.chip.rec{background:var(--lilas);color:var(--ameixa)}
.card h2{font-size:18px;line-height:1.3;margin-top:6px}
.card .det{font-size:14px;color:var(--suave)}
.preco{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 14px;margin-top:16px}
.preco b{font-family:var(--disp);font-weight:900;font-size:32px;letter-spacing:-.02em;white-space:nowrap}
.preco span{font-size:14px;color:var(--texto)}
.regua{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:14px}
.regua div{background:var(--creme);border-radius:12px;padding:10px 12px}
.regua small{display:block;font-size:13px;color:var(--suave)}.regua strong{font-size:16px;white-space:nowrap}
@media(max-width:520px){.regua{grid-template-columns:1fr 1fr}.regua div:last-child{grid-column:1/-1}}
.fig{position:relative;height:170px;margin-top:16px}.fig svg{position:absolute;inset:0;width:100%;height:100%}
.leg{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;color:var(--suave);margin-top:6px}
.leg i{display:inline-block;width:14px;height:0;border-top:2px solid var(--ameixa);vertical-align:middle;margin-right:6px}
.leg i.m{border-top:2px dashed var(--suave)}.leg i.p{width:8px;height:8px;border:0;border-radius:50%;background:#8A3FD1}
.sec{margin-top:16px;border-top:1px solid var(--linha);padding-top:12px;font-weight:600}
table{width:100%;border-collapse:collapse;font-size:15px;margin-top:4px}
th{text-align:left;font-size:13px;color:var(--suave);font-weight:600;padding:6px 0;border-bottom:1px solid var(--linha)}
td{padding:10px 0;border-bottom:1px solid var(--linha)}td.n,th.n{text-align:right;white-space:nowrap}
td a{color:var(--ameixa);font-weight:600;display:inline-block;min-height:24px}
tr.melhor td{font-weight:700}
.nota{font-size:13px;color:var(--suave);margin-top:10px}
.aviso{background:var(--creme2);border-radius:16px;padding:16px 18px;font-size:14px;color:var(--texto);margin:16px 0 48px}
.aviso a{color:var(--ameixa)}
/* busca (05/12/2026, pedido da usuária): aparece com 6 pedidos ou mais e filtra a lista na hora */
.busca{position:relative;margin-top:32px}
.busca svg{position:absolute;left:16px;top:50%;width:20px;height:20px;margin-top:-10px;fill:none;stroke:var(--suave);stroke-width:2;stroke-linecap:round;pointer-events:none}
.busca input{width:100%;height:44px;border-radius:999px;border:1px solid var(--linha);background:#fff;font:500 16px Inter,system-ui,sans-serif;color:var(--ameixa);padding:0 48px 0 46px;-webkit-appearance:none;appearance:none}
.busca input::placeholder{color:var(--suave)}.busca input::-webkit-search-cancel-button{display:none}
.busca input:focus{outline:2px solid var(--ameixa);outline-offset:1px;border-color:transparent}
.busca .limpa{position:absolute;right:4px;top:4px;width:36px;height:36px;border-radius:50%;border:0;background:var(--creme2);color:var(--ameixa);font-size:20px;line-height:1;cursor:pointer}
.busca:not(.oculto)~.linhas{margin-top:16px}
.busca-n{font-size:15px;color:var(--texto);margin-top:12px}.busca-n:empty{display:none}
.busca-n button{background:none;border:0;font:inherit;font-weight:700;color:var(--ameixa);text-decoration:underline;text-underline-offset:3px;cursor:pointer;min-height:44px;padding:0 4px}
.oculto{display:none!important}
"""

JS = r"""{
const D=JSON.parse(document.getElementById("dados").textContent);
const brl=v=>"R$ "+v.toFixed(2).replace(".",",").replace(/\B(?=(\d{3})+(?!\d))/g,".");
const esc=s=>String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const OWL=document.getElementById("owl").innerHTML,LUPA='<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M16 16l4 4"/></svg>';
const TONS=["#F1E3F7","#EEF4CE","#EAE7F3","#F6E6D8"];
const ft=(p,i)=>p.foto?`<span class="ft" style="--tom:${TONS[i%4]}"><span class="owl">${OWL}</span><img src="${esc(p.foto)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()"></span>`:`<span class="ft" style="--tom:${TONS[i%4]}"><span class="owl">${OWL}</span></span>`;
const dif=p=>p.hoje&&p.media?Math.round((1-p.hoje/p.media)*100):null;
const pos=p=>{if(p.estado==="analise")return'<span class="pos it">Em análise</span>';if(p.estado==="recusada")return'<span class="pos it">Não entrou na lista por enquanto</span>';
 if(p.estado==="pausado")return'<span class="pos">Vigia pausada</span>';if(p.estado==="aguardando")return'<span class="pos it">Primeira conferência em breve</span>';
 if(p.recorde)return'<span class="pos rec">Menor preço já visto</span>';const d=dif(p);if(d===null)return'<span class="pos">Juntando histórico</span>';
 return p.promo?`<span class="pos of">−${d}%</span>`:`<span class="pos">${d>=0?d+"% abaixo da média":Math.abs(d)+"% acima da média"}</span>`};
const lin=(p,i)=>{const sem=p.estado==="analise"||p.estado==="recusada";
 if(sem)return`<li><div class="lin parada"><span class="ft tr">${LUPA}</span><span class="meio"><span class="nm">${esc(p.nome)}</span><span class="mv">${p.estado==="analise"?"Recebi sua sugestão. Estou procurando o produto exato.":"Agradeço a sugestão. Se eu começar a vigiar, ele aparece aqui."}</span><span class="pl">${pos(p)}</span></span></div></li>`;
 const tem=p.hoje!=null;
 return`<li><button class="lin" type="button" data-i="${i}">${ft(p,i)}<span class="meio"><span class="nm">${esc(p.nome)}</span>${p.desc?`<span class="mv">${esc(p.desc)}</span>`:""}<span class="pl">${tem?`<span class="pr">${brl(p.hoje)}</span>`:""}${pos(p)}</span>${tem?`<span class="lj">na ${esc(p.lojas[0].loja)} · ${p.lojas.length} ${p.lojas.length==1?"loja":"lojas"}</span>`:""}</span></button></li>`};
const card=(p,i)=>{const d=dif(p),tem=p.hoje!=null;const chip=p.recorde?'<span class="chip rec">Menor preço já visto</span>':p.promo?`<span class="chip promo">${d}% abaixo da média</span>`:`<span class="chip">${p.estado==="pausado"?"Vigia pausada":"Vigiando"}</span>`;
 const ls=p.lojas.map((l,j)=>`<tr class="${j?"":"melhor"}"><td>${esc(l.loja)}</td><td class="n">${brl(l.preco)}</td><td class="n">${l.link?`<a href="${esc(l.link)}" rel="noopener nofollow" target="_blank">Ver ↗</a>`:""}</td></tr>`).join("");
 const tem12=p.serie.filter(s=>s.preco!=null).length>=2;
 return`<article class="card"><button class="fechar" type="button" aria-label="Fechar">×</button><div class="topo">${ft(p,i)}<div>${chip}<h2>${esc(p.nome)}</h2>${p.desc?`<p class="det">${esc(p.desc)}</p>`:""}</div></div>
 ${tem?`<div class="preco"><b>${brl(p.hoje)}</b><span>menor preço hoje, na ${esc(p.lojas[0].loja)}</span></div>`:`<p class="nota">Ainda sem preço conferido nas lojas. A coruja confere duas vezes por dia.</p>`}
 <div class="regua"><div><small>Média de 12 meses</small><strong>${p.media?brl(p.media):"—"}</strong></div><div><small>Menor já visto</small><strong>${p.minimo?brl(p.minimo):"—"}</strong></div><div><small>Hoje x média</small><strong>${d===null?"—":d>=0?d+"% abaixo":Math.abs(d)+"% acima"}</strong></div></div>
 ${tem12?`<div class="fig" data-i="${i}" role="img" aria-label="Menor preço de cada mês nos últimos 12 meses"><svg></svg></div><div class="leg"><span><i></i>menor preço de cada mês</span>${p.media?'<span><i class="m"></i>média</span>':""}<span><i class="p"></i>menor do período</span></div>`:'<p class="nota">O gráfico aparece quando houver preço de pelo menos 2 meses.</p>'}
 ${ls?`<p class="sec">Comparar ${p.lojas.length==1?"a loja":"as "+p.lojas.length+" lojas"}</p><table><thead><tr><th>Loja</th><th class="n">Preço hoje</th><th class="n"><span hidden>Link</span></th></tr></thead><tbody>${ls}</tbody></table>`:""}
 <p class="nota">${p.conferido?"Conferido em "+esc(p.conferido)+". ":""}Preço à vista, sem frete; vale o preço na loja na hora da compra. Lojas sem o produto ou esgotadas não aparecem.</p></article>`};
const P=D.itens;
const dom=u=>{try{return new URL(u).hostname.replace(/^www\./,"")}catch(e){return""}};
let PEND=[];try{const ls=JSON.parse(localStorage.getItem("coruja.pedidos")||"[]");const C=new Set(D.links||[]);
 PEND=ls.filter(x=>x&&x.l&&!C.has(x.l));localStorage.setItem("coruja.pedidos",JSON.stringify(PEND))}catch(e){}
const novo=x=>`<li><div class="lin parada"><span class="ft tr">${LUPA}</span><span class="meio"><span class="nm">${esc(x.p||("Produto da "+dom(x.l)))}</span><span class="mv">Pedido recebido. A coruja começa a vigiar e o preço aparece aqui na próxima atualização, por volta das 12h ou das 22h.</span><span class="pl"><span class="pos it">Primeira conferência em breve</span></span></span></div></li>`;
document.getElementById("lista").innerHTML=PEND.map(novo).join("")+P.map(lin).join("");
(function(){const ul=document.getElementById("lista"),lis=[...ul.children];if(lis.length<6)return;const bx=document.querySelector("[data-busca]"),i=bx.querySelector("input"),lp=bx.querySelector("[data-limpa]"),n=document.querySelector("[data-busca-n]");
 const nb=t=>String(t||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
 const tx=lis.map(li=>nb(li.textContent));bx.classList.remove("oculto");
 const filtra=()=>{const t=nb(i.value),ps=t?t.split(" "):[];let k=0;lis.forEach((li,j)=>{const ok=ps.every(p=>(" "+tx[j]).includes(" "+p));li.classList.toggle("oculto",!ok);if(ok)k++});
  ul.classList.toggle("oculto",!k);lp.classList.toggle("oculto",!i.value);const q=esc(i.value.trim());
  n.innerHTML=!t?"":k?`<b>${k} ${k===1?"pedido":"pedidos"}</b> com “${q}” <button type="button" data-limpar>Limpar busca</button>`:`Nenhum pedido com “${q}”. <button type="button" data-limpar>Limpar busca</button>`};
 const limpa=()=>{i.value="";filtra();i.focus()};i.addEventListener("input",filtra);lp.addEventListener("click",limpa);n.addEventListener("click",e=>{if(e.target.closest("[data-limpar]"))limpa()});
 i.addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();i.blur()}else if(e.key==="Escape"&&i.value){e.preventDefault();limpa()}});
 try{const b=new URLSearchParams(location.search).get("busca");if(b){i.value=b.slice(0,60);filtra()}}catch(x){}})();
if(PEND.length){const t=document.querySelector("[data-total]"),v=document.querySelector("[data-vig]");if(t){t.textContent=P.length+PEND.length;t.nextElementSibling.textContent="pedidos"}if(v)v.textContent=+v.textContent+PEND.length}
const desenha=f=>{const p=P[+f.dataset.i],s=f.querySelector("svg"),W=f.clientWidth,H=f.clientHeight;if(!W)return;
 const pts=p.serie.map((x,i)=>[i,x.preco]).filter(x=>x[1]!=null),vs=pts.map(x=>x[1]).concat(p.media?[p.media]:[]);
 const lo=Math.min(...vs)*0.95,hi=Math.max(...vs)*1.03,pl=8,pr=8,pt=10,pb=22,n=p.serie.length,x=i=>pl+i*(W-pl-pr)/(n-1),y=v=>pt+(hi-v)/(hi-lo||1)*(H-pt-pb);
 let t="";p.serie.forEach((m,i)=>{if(W<520&&i%2!==(n-1)%2)return;t+=`<text x="${x(i)}" y="${H-4}" font-size="12" text-anchor="${i==0?"start":i==n-1?"end":"middle"}" fill="#6E5A69">${m.mes}</text>`});
 const mi=pts.reduce((a,b)=>b[1]<a[1]?b:a),ul=pts[pts.length-1];
 s.innerHTML=(p.media?`<line x1="${pl}" x2="${W-pr}" y1="${y(p.media)}" y2="${y(p.media)}" stroke="#6E5A69" stroke-dasharray="4 4"/>`:"")+
 `<polyline points="${pts.map(q=>x(q[0])+","+y(q[1])).join(" ")}" fill="none" stroke="#2D0A27" stroke-width="2.5" stroke-linejoin="round"/>`+
 `<circle cx="${x(mi[0])}" cy="${y(mi[1])}" r="5" fill="#8A3FD1"/><circle cx="${x(ul[0])}" cy="${y(ul[1])}" r="5" fill="#D4EE1A" stroke="#2D0A27" stroke-width="2"/>${t}`};
const ro=new ResizeObserver(es=>es.forEach(e=>desenha(e.target)));
const dlg=document.getElementById("folha"),det=document.getElementById("det");let volta=null;
const abre=(i,b)=>{volta=b;det.innerHTML=card(P[i],i);if(dlg.showModal)dlg.showModal();else dlg.setAttribute("open","");
 det.querySelectorAll(".fig").forEach(f=>{ro.observe(f);desenha(f)});det.querySelector(".fechar").addEventListener("click",()=>dlg.close())};
dlg.addEventListener("click",e=>{if(e.target===dlg)dlg.close()});dlg.addEventListener("close",()=>{if(volta)volta.focus()});
document.querySelectorAll("button.lin").forEach(b=>b.addEventListener("click",()=>abre(+b.dataset.i,b)));
try{localStorage.setItem("coruja.codigo",D.codigo)}catch(e){}
document.querySelectorAll("[data-copiar]").forEach(b=>b.addEventListener("click",()=>{const o=b.textContent;
 Promise.resolve().then(()=>navigator.clipboard.writeText(location.href.split("#")[0])).then(()=>{b.textContent="Link copiado"},()=>{b.textContent="Copie o endereço da página"}).finally(()=>setTimeout(()=>b.textContent=o,2500))}));
}"""


def pagina(codigo, itens, agora, links=()):
    from gerar_site import BRT, OWL, OWL_LUPA
    atual = agora.astimezone(BRT).strftime("%d/%m às %Hh%M")
    vig = [p for p in itens if p["estado"] in ("vigiando", "pausado", "aguardando")]
    promo = sum(1 for p in vig if p.get("promo") or p.get("recorde"))
    nums = (f'<div class="nums"><div><b data-total>{len(itens)}</b><span>{"pedido" if len(itens) == 1 else "pedidos"}</span></div>'
            f'<div><b data-vig>{len(vig)}</b><span>vigiando</span></div>'
            f'<div><b class="l">{promo}</b><span>em promoção agora</span></div></div>')
    dados = json.dumps({"codigo": codigo, "itens": itens, "links": list(links)}, ensure_ascii=False).replace("<", "\\u003c")
    favicon = "data:image/svg+xml," + OWL.replace('aria-hidden="true" ', "").replace("#", "%23").replace('"', "'")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Seus pedidos · Achados da Coruja</title><meta name="robots" content="noindex,nofollow,noarchive"><meta name="referrer" content="no-referrer">
<meta name="theme-color" content="#1E0619"><link rel="icon" href="{favicon}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Inter+Tight:wght@900&family=Fraunces:ital,opsz,wght@1,9..144,400;1,9..144,500&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<header class="hero"><div class="in">
<a class="marca" href="../../"><span class="owl">{OWL_LUPA}</span>Vigia <em>de</em> Preço</a>
<h1>Seus pedidos <em>pra coruja</em></h1>
<p class="intro">Os produtos que você sugeriu e que eu estou vigiando. Os preços são conferidos duas vezes por dia, sem frete, nas lojas brasileiras que eu acompanho.</p>
{nums}
<div class="acoes"><button class="bt lima" type="button" data-copiar>Copiar meu link</button><a class="bt cont" href="../../#sugira">Sugerir mais um</a></div>
</div></header>
<main class="in"><div class="busca oculto" role="search" data-busca><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/></svg><label class="oculto" for="busca">Buscar nos seus pedidos</label><input id="busca" type="search" placeholder="Buscar nos seus pedidos" autocomplete="off" enterkeyhint="search" maxlength="60"><button type="button" class="limpa oculto" data-limpa aria-label="Limpar a busca">×</button></div>
<p class="busca-n" role="status" aria-live="polite" data-busca-n></p><ul class="linhas" id="lista"></ul>
<p class="dica-lista">Toque num produto para ver o histórico e comparar as lojas.</p>
<p class="aviso"><b>Esta página é só sua.</b> Ela não tem seu nome nem contato e não aparece no Google, mas quem tiver o link consegue ver. Atualizada em {atual}. Alguns links podem ser de afiliado. <a href="../../avisos.html">Avisos</a></p>
<dialog id="folha" aria-label="Detalhe do produto"><div id="det"></div></dialog></main>
<template id="owl">{OWL}</template>
<script type="application/json" id="dados">{dados}</script>
<script>{JS}</script></body></html>
"""


def links_por_codigo(dados):
    """Links (como o visitante colou) das sugestões de cada código. A página usa para saber quais pedidos guardados no
    navegador ainda não chegaram (05/12/2026: o pedido aparece na hora, sem esperar a atualização do site)."""
    out = {}
    for s in (dados or {}).get("sugestoes") or []:
        sd = s.get("data") or {}
        cod = str(sd.get("codigo") or "").strip().lower()
        if CODIGO.match(cod) and sd.get("link"):
            out.setdefault(cod, []).append(str(sd["link"]).strip()[:500])
    return out


def gerar_areas(dados, saida, agora, fotos=None):
    """Escreve saida/minha/<código>/index.html (com noindex; sem robots.txt, para não anunciar a pasta). `fotos` = {itemId: "nome do arquivo em fotos/"}.
    Apaga as pastas de códigos que não existem mais. Devolve a lista de códigos gerados."""
    areas = montar(dados or {}, agora)
    links = links_por_codigo(dados)
    base = Path(saida) / "minha"
    base.mkdir(parents=True, exist_ok=True)
    for cod, itens in areas.items():
        for p in itens:
            if fotos and p["id"] in fotos:   # a foto da vitrine, guardada no site, vale mais que a da loja
                p["foto"] = "../../fotos/" + fotos[p["id"]]
        d = base / cod
        d.mkdir(exist_ok=True)
        (d / "index.html").write_text(pagina(cod, itens, agora, links.get(cod, [])), encoding="utf-8")
    for d in base.iterdir():
        if d.is_dir() and d.name not in areas:
            for f in d.iterdir():
                f.unlink()
            d.rmdir()
    return sorted(areas)
