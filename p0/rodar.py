"""Rodada de teste da fase P0: lê os links de casos.json e grava o relatório.

Uso: python p0/rodar.py [--ia]
Sem --ia, só lê preços (as rodadas agendadas não gastam a cota grátis de IA).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import ia  # noqa: E402
import leitor  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "relatorios" / "p0"
HISTORICO = PASTA / "historico.json"
BRT = timezone(timedelta(hours=-3))
TOLERANCIA = 0.15  # preço lido até 15% longe da referência conta como certo
PAUSA_MESMA_LOJA = 2.0


def brl(v) -> str:
    if v is None:
        return "—"
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def rodada_nome(agora: datetime) -> str:
    return "manhã" if agora.hour < 14 else "noite"


def avaliar(link: dict, r: dict) -> str:
    if not r.get("preco"):
        return "sem preço"
    if link.get("ref") is None:
        return "lido (sem referência)"
    dif = abs(r["preco"] - link["ref"]) / link["ref"]
    return "certo" if dif <= TOLERANCIA else "conferir"


def ler_links(casos: dict) -> list[dict]:
    saida = []
    ultima_loja_em: dict[str, float] = {}
    for link in casos["links"]:
        espera = PAUSA_MESMA_LOJA - (time.time() - ultima_loja_em.get(link["loja"], 0))
        if espera > 0:
            time.sleep(espera)
        r = leitor.ler(link["url"])
        ultima_loja_em[link["loja"]] = time.time()
        r["avaliacao"] = avaliar(link, r)
        if r.get("preco") and link.get("ref"):
            r["diferenca"] = round((r["preco"] - link["ref"]) / link["ref"] * 100, 1)
        saida.append({**link, "resultado": r})
        print(f"{link['loja']:<32} {r['avaliacao']:<22} {brl(r.get('preco')):>14}  {r.get('metodo') or r.get('falha')}")
    return saida


def lojas_ok(lidos: list[dict], lojas: list[str]) -> dict[str, bool]:
    ok = {}
    for loja in lojas:
        da_loja = [x for x in lidos if x["loja"] == loja]
        ok[loja] = bool(da_loja) and all(x["resultado"]["avaliacao"] == "certo" for x in da_loja)
    return ok


def baixar_fotos(lidos: list[dict], casos: dict, maximo: int = 10) -> list[dict]:
    fotos, vistos = [], set()
    ordem = {p: i for i, p in enumerate(casos["ia_produtos_foto"])}
    candidatos = sorted(
        [x for x in lidos if x["produto"] in ordem and x["resultado"].get("imagem")],
        key=lambda x: ordem[x["produto"]],
    )
    for x in candidatos:
        if x["produto"] in vistos or len(fotos) >= maximo:
            continue
        url = x["resultado"]["imagem"]
        if url.startswith("//"):
            url = "https:" + url
        if url.startswith("http://"):
            url = "https://" + url[len("http://"):]
        time.sleep(3)  # os servidores de imagem limitam pedidos seguidos (429)
        resp = leitor.baixar(url)
        if resp["status"] == 429:
            time.sleep(10)
            resp = leitor.baixar(url)
        data_url = ia.imagem_data_url(resp["conteudo"], resp["tipo"]) if resp["status"] == 200 else None
        # Nem todo modelo grátis aceita o endereço da foto: sem download, a foto fica de fora.
        if not data_url:
            continue
        envio = data_url
        vistos.add(x["produto"])
        fotos.append({
            "produto": x["produto"], "loja": x["loja"], "data_url": envio,
            "como": "foto baixada" if data_url else f"endereço da foto (download: {resp['status'] or resp['erro']}, {resp['tipo'][:20]})",
            "esperado": casos["produtos"][x["produto"]],
        })
    return fotos


def teste_ia(lidos: list[dict], casos: dict) -> dict:
    chave = ia.chave_ambiente()
    if not chave:
        return {"pulado": "sem a chave OPENROUTER_API_KEY"}
    cota = ia.Cota()
    try:
        modelos = ia.modelos_gratis_com_imagem(chave)
    except Exception as e:  # noqa: BLE001
        return {"pulado": f"não consegui listar os modelos: {type(e).__name__}"}
    fotos = baixar_fotos(lidos, casos)
    fotos_res = ia.testar_fotos(chave, modelos, fotos, cota) if fotos and modelos else []
    melhor = None
    for linha in fotos_res:
        linha["acertos"] = sum(1 for c in linha["casos"] if c["acertou"])
        if melhor is None or linha["acertos"] > melhor["acertos"]:
            melhor = linha
    paginas = [
        {"loja": x["loja"], "produto": x["produto"], "preco": x["resultado"]["preco"], "texto": x["resultado"]["texto"]}
        for x in lidos
        if x["resultado"].get("preco") and x["resultado"].get("texto") and "R$" in x["resultado"]["texto"]
    ][:5]
    paginas_res = ia.testar_paginas(chave, melhor["modelo"], paginas, cota) if melhor and paginas else []
    return {
        "modelos_disponiveis": [m["id"] for m in modelos],
        "fotos_testadas": len(fotos),
        "fotos_origem": [{"produto": f["produto"], "loja": f["loja"], "como": f["como"]} for f in fotos],
        "fotos": fotos_res,
        "melhor_modelo": melhor["modelo"] if melhor else None,
        "paginas": paginas_res,
        "pedidos_usados": cota.usados,
        "cota_esgotada": cota.esgotada,
    }


def consecutivas(historico: list[dict], lojas: list[str], n: int = 3) -> dict[str, bool]:
    ultimas = historico[-n:]
    if len(ultimas) < n:
        return {}
    return {loja: all(r["lojas_ok"].get(loja) for r in ultimas) for loja in lojas}


def relatorio_md(agora, lidos, casos, ok, consec, ml_api, promobit, res_ia, historico, contar=True) -> str:
    principais = casos["lojas_principais"]
    linhas = []
    w = linhas.append
    w(f"# P0 · rodada da {rodada_nome(agora)} de {agora:%d/%m/%Y às %Hh%M} (Brasília)")
    w("")
    w("_Rodada de teste do código: não conta para as 3 rodadas seguidas._" if not contar else "_Rodada agendada: conta para as 3 rodadas seguidas._")
    w("")
    w(f"Robô identificado (`{leitor.UA}`), sem login. Preço certo = até {int(TOLERANCIA*100)}% da referência de 27–28/11.")
    w("")
    w("## Critério de pronto")
    w("")
    n_ok = sum(ok.values())
    w(f"- **Esta rodada:** {n_ok} de {len(principais)} lojas principais com todos os links certos (meta: 7).")
    if consec:
        n_c = sum(consec.values())
        w(f"- **Últimas 3 rodadas seguidas:** {n_c} de {len(principais)} lojas certas nas três ({'✅ cumpre' if n_c >= 7 else '❌ ainda não'}).")
    else:
        w(f"- **Últimas 3 rodadas seguidas:** ainda faltam rodadas agendadas ({len(historico)} de 3).")
    if res_ia and not res_ia.get("pulado") and res_ia.get("melhor_modelo"):
        melhor = next(l for l in res_ia["fotos"] if l["modelo"] == res_ia["melhor_modelo"])
        w(f"- **IA por foto:** melhor modelo `{melhor['modelo']}` acertou {melhor['acertos']} de {len(melhor['casos'])} (meta: 7 de 10).")
    w("")
    w("## Lojas principais")
    w("")
    w("| Loja | Resultado | Produto | Preço lido | Referência | Dif. | Como leu / por que falhou |")
    w("| --- | --- | --- | --- | --- | --- | --- |")
    for x in lidos:
        if x.get("extra") or x.get("grupo"):
            continue
        r = x["resultado"]
        dif = f"{r['diferenca']:+.1f}%".replace(".", ",") if r.get("diferenca") is not None else "—"
        w(f"| {x['loja']} | {r['avaliacao']} | {casos['produtos'][x['produto']]['nome']} | {brl(r.get('preco'))} | {brl(x.get('ref'))} | {dif} | {r.get('metodo') or r.get('falha')} |")
    w("")
    w("## Sites oficiais e lojas extras (não contam na meta)")
    w("")
    w("| Loja | Resultado | Preço lido | Referência | Como leu / por que falhou |")
    w("| --- | --- | --- | --- | --- |")
    for x in lidos:
        if not x.get("extra"):
            continue
        r = x["resultado"]
        w(f"| {x['loja']} | {r['avaliacao']} | {brl(r.get('preco'))} | {brl(x.get('ref'))} | {r.get('metodo') or r.get('falha')} |")
    w("")
    w("## Amazon e Mercado Livre (sem API)")
    w("")
    w("| Loja | Resultado | Produto | Preço lido | Referência | Como leu / por que falhou |")
    w("| --- | --- | --- | --- | --- | --- |")
    for x in lidos:
        if x.get("grupo") != "amazon_ml":
            continue
        r = x["resultado"]
        w(f"| {x['loja']} | {r['avaliacao']} | {casos['produtos'][x['produto']]['nome']} | {brl(r.get('preco'))} | {brl(x.get('ref'))} | {r.get('metodo') or r.get('falha')} |")
    for a in ml_api:
        w(f"| Mercado Livre (API sem token) | {'ok' if not a['falha'] else 'falhou'} | `{a['url'].split('.com')[1]}` | — | — | {a.get('resumo') or a['falha']} |")
    w("")
    w("## Promobit")
    w("")
    for p in promobit:
        if p["falha"]:
            diag = f" · diagnóstico: {json.dumps(p['diagnostico'], ensure_ascii=False)[:400]}" if p.get("diagnostico") else ""
            w(f"- **{p['termo']}:** {p['falha']} (HTTP {p['status']}){diag}")
        else:
            ofertas = "; ".join(f"{o['titulo']} · {brl(o['preco'])} na {o['loja']}" for o in p["ofertas"][:3])
            w(f"- **{p['termo']}:** {len(p['ofertas'])} ofertas lidas. {ofertas}")
    w("")
    if res_ia:
        w("## IA gratuita (OpenRouter)")
        w("")
        if res_ia.get("pulado"):
            w(f"Pulado: {res_ia['pulado']}.")
        else:
            w(f"Modelos grátis com leitura de imagem hoje: {len(res_ia['modelos_disponiveis'])} ({', '.join('`'+m+'`' for m in res_ia['modelos_disponiveis'][:8])}). Pedidos usados: {res_ia['pedidos_usados']} de 50 do dia{' (cota do dia esgotou)' if res_ia['cota_esgotada'] else ''}.")
            w("")
            w("As fotos são as fotos das próprias lojas (mais limpas que foto de celular). O teste com fotos de pessoas fica para a P3.")
            w("")
            if res_ia.get("fotos_origem"):
                w("Fotos usadas: " + "; ".join(f"{casos['produtos'][f['produto']]['nome']} ({f['loja']}, {f['como']})" for f in res_ia["fotos_origem"]) + ".")
                w("")
            for linha in res_ia["fotos"]:
                w(f"**`{linha['modelo']}`: {linha.get('acertos', 0)} de {len(linha['casos'])} fotos certas**{' · ' + linha['abandonado'] if linha.get('abandonado') else ''}")
                w("")
                w("| Produto | Acertou | Resposta | Tempo |")
                w("| --- | --- | --- | --- |")
                for c in linha["casos"]:
                    resp = c["erro"] or json.dumps(c["resposta"], ensure_ascii=False)[:110]
                    w(f"| {casos['produtos'][c['produto']]['nome']} | {'sim' if c['acertou'] else 'não'} | {resp.replace('|', '/')} | {(c['ms'] or 0)/1000:.1f} s |")
                w("")
            if res_ia.get("paginas"):
                w(f"**Leitura de página com `{res_ia['melhor_modelo']}`** (preço da IA contra o do código, até 2%):")
                w("")
                w("| Loja | Produto | Código | IA | Certo |")
                w("| --- | --- | --- | --- | --- |")
                for c in res_ia["paginas"]:
                    w(f"| {c['loja']} | {casos['produtos'][c['produto']]['nome']} | {brl(c['preco_codigo'])} | {brl(c['preco_ia']) if c['preco_ia'] else (c['erro'] or '—')} | {'sim' if c['certo'] else 'não'} |")
                w("")
    return "\n".join(linhas) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ia", default="false")
    ap.add_argument("--contar", default="true", help="false nas rodadas de teste do código (não entram nas 3 seguidas)")
    args = ap.parse_args()
    com_ia = str(args.ia).lower() in ("1", "true", "sim", "yes")
    contar = str(args.contar).lower() in ("1", "true", "sim", "yes")

    casos = json.loads((Path(__file__).parent / "casos.json").read_text(encoding="utf-8"))
    agora = datetime.now(BRT)
    lidos = ler_links(casos)
    ok = lojas_ok(lidos, casos["lojas_principais"])
    ml_api = [leitor.ler_json(u) for u in casos["mercadolivre_api_sem_token"]]
    promobit = [leitor.ler_promobit(t) for t in casos["promobit"]]
    res_ia = teste_ia(lidos, casos) if com_ia else None

    PASTA.mkdir(parents=True, exist_ok=True)
    historico = json.loads(HISTORICO.read_text(encoding="utf-8")) if HISTORICO.exists() else []
    if contar:
        historico.append({"em": agora.isoformat(timespec="minutes"), "rodada": rodada_nome(agora), "lojas_ok": ok})
        HISTORICO.write_text(json.dumps(historico, ensure_ascii=False, indent=1), encoding="utf-8")
    consec = consecutivas(historico, casos["lojas_principais"])

    nome = f"{agora:%Y-%m-%d-%H%M}"
    md = relatorio_md(agora, lidos, casos, ok, consec, ml_api, promobit, res_ia, historico, contar)
    (PASTA / f"{nome}.md").write_text(md, encoding="utf-8")
    (PASTA / "ultimo.md").write_text(md, encoding="utf-8")
    bruto = {
        "em": agora.isoformat(),
        "links": [{k: v for k, v in x.items() if k != "resultado"} | {"resultado": {k: v for k, v in x["resultado"].items() if k != "texto"}} for x in lidos],
        "mercadolivre_api": ml_api,
        "promobit": promobit,
        "ia": res_ia,
    }
    (PASTA / f"{nome}.json").write_text(json.dumps(bruto, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(md)


if __name__ == "__main__":
    main()
