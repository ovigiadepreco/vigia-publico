"""Teste dos modelos gratuitos do OpenRouter na fase P0.

Cota grátis: 20 pedidos por minuto e 50 por dia na conta inteira.
Este teste gasta no máximo LIMITE_PEDIDOS e espera entre os pedidos.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
import unicodedata

import requests

API = "https://openrouter.ai/api/v1"
LIMITE_PEDIDOS = int(os.environ.get("IA_LIMITE", "30"))
PAUSA = 3.5  # segundos: fica abaixo de 20 por minuto
PREFERENCIA = ("gemma", "qwen", "llama", "mistral", "nemotron", "gemini", "kimi")


class Cota:
    def __init__(self, limite: int = LIMITE_PEDIDOS):
        self.usados = 0
        self.limite = limite
        self.esgotada = False

    def pode(self) -> bool:
        return not self.esgotada and self.usados < self.limite


def normalizar(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = s.replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def cabecalhos(chave: str) -> dict:
    return {
        "Authorization": f"Bearer {chave}",
        "HTTP-Referer": "https://github.com/ovigiadepreco/vigia-publico",
        "X-Title": "Vigia de Preco",
        "Content-Type": "application/json",
    }


def modelos_gratis_com_imagem(chave: str) -> list[dict]:
    r = requests.get(f"{API}/models", headers=cabecalhos(chave), timeout=30)
    r.raise_for_status()
    modelos = []
    for m in r.json().get("data", []):
        if not m.get("id", "").endswith(":free"):
            continue
        entrada = (m.get("architecture") or {}).get("input_modalities") or []
        if "image" in entrada:
            modelos.append({"id": m["id"], "nome": m.get("name"), "contexto": m.get("context_length")})

    def ordem(m):
        for i, p in enumerate(PREFERENCIA):
            if p in m["id"]:
                return i
        return len(PREFERENCIA)

    return sorted(modelos, key=ordem)


def perguntar(chave: str, modelo: str, conteudo, cota: Cota, max_tokens: int = 1500) -> dict:
    if not cota.pode():
        return {"ok": False, "erro": "cota do teste atingida"}
    cota.usados += 1
    t = time.time()
    try:
        r = requests.post(
            f"{API}/chat/completions",
            headers=cabecalhos(chave),
            json={
                "model": modelo,
                "messages": [{"role": "user", "content": conteudo}],
                "temperature": 0,
                "max_tokens": max_tokens,
            },
            timeout=90,
        )
    except requests.RequestException as e:
        time.sleep(PAUSA)
        return {"ok": False, "erro": f"{type(e).__name__}", "ms": int((time.time() - t) * 1000)}
    ms = int((time.time() - t) * 1000)
    time.sleep(PAUSA)
    if r.status_code == 429:
        corpo = r.text.lower()
        if "per-day" in corpo or "free-models-per-day" in corpo or "daily" in corpo:
            cota.esgotada = True
        return {"ok": False, "erro": "limite (429)", "ms": ms}
    if r.status_code != 200:
        return {"ok": False, "erro": f"HTTP {r.status_code}: {r.text[:160]}", "ms": ms}
    try:
        mensagem = r.json()["choices"][0]["message"]
    except (KeyError, IndexError, ValueError):
        return {"ok": False, "erro": "resposta sem texto", "ms": ms}
    texto = mensagem.get("content") or ""
    # Modelos que "pensam" às vezes deixam a resposta só no raciocínio.
    js = extrair_json(texto) or extrair_json(mensagem.get("reasoning") or mensagem.get("reasoning_content") or "")
    if not texto and not js:
        return {"ok": False, "erro": "resposta vazia", "ms": ms}
    return {"ok": True, "texto": texto, "json": js, "ms": ms}


def extrair_json(texto: str) -> dict | None:
    # Pega o último objeto JSON do texto (no raciocínio, a resposta vem no fim).
    for m in reversed(list(re.finditer(r"\{[^{}]*\}", texto or "", re.S))):
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            continue
    return None


def imagem_data_url(conteudo: bytes, tipo: str) -> str | None:
    if not conteudo or len(conteudo) > 4_000_000:
        return None
    tipo = (tipo or "image/jpeg").split(";")[0]
    if not tipo.startswith("image/"):
        return None
    return f"data:{tipo};base64,{base64.b64encode(conteudo).decode()}"


PROMPT_FOTO = (
    "Esta é a foto de um produto vendido no Brasil. Identifique o produto. "
    'Responda só com JSON, sem texto em volta, no formato {"marca": "<marca>", "modelo": "<modelo>", '
    '"nome": "<nome do produto>", "tamanho": "<tamanho ou volume>"}. Use null no que não souber.'
)

PROMPT_PAGINA = (
    "Abaixo está o texto de uma página de produto de uma loja brasileira. "
    "Qual é o preço à vista do produto principal, sem frete, em reais? "
    'Responda só com JSON, sem texto em volta, no formato {"preco": <número com ponto decimal>, "nome": "<nome do produto>"}. '
    "Use null se o preço não aparecer.\n\n---\n"
)


def acertou_foto(resposta: dict | None, esperado: dict) -> bool:
    if not resposta:
        return False
    tudo = normalizar(" ".join(str(resposta.get(k) or "") for k in ("marca", "modelo", "nome")))
    marca = normalizar(esperado["marca"])
    marca_ok = marca in tudo or marca.split(" ")[0] in tudo
    modelo_ok = any(normalizar(c) in tudo for c in esperado["chaves"])
    return marca_ok and modelo_ok


def testar_fotos(chave: str, modelos: list[dict], fotos: list[dict], cota: Cota, max_modelos: int = 3) -> list[dict]:
    resultados = []
    for modelo in modelos[:max_modelos]:
        linha = {"modelo": modelo["id"], "casos": []}
        for foto in fotos:
            if not cota.pode():
                break
            resp = perguntar(
                chave,
                modelo["id"],
                [
                    {"type": "text", "text": PROMPT_FOTO},
                    {"type": "image_url", "image_url": {"url": foto["data_url"]}},
                ],
                cota,
            )
            linha["casos"].append(
                {
                    "produto": foto["produto"],
                    "ok": resp.get("ok"),
                    "acertou": acertou_foto(resp.get("json"), foto["esperado"]) if resp.get("ok") else False,
                    "resposta": resp.get("json") or (resp.get("texto") or "")[:120],
                    "erro": resp.get("erro"),
                    "ms": resp.get("ms"),
                }
            )
            # Modelo fora do ar ou recusando: não gasta a cota com ele.
            erros = [c for c in linha["casos"] if not c["ok"]]
            if len(erros) >= 2 and len(erros) == len(linha["casos"]):
                linha["abandonado"] = "2 erros seguidos (modelo fora do ar ou no limite)"
                break
        resultados.append(linha)
    return resultados


def testar_paginas(chave: str, modelo: str, paginas: list[dict], cota: Cota) -> list[dict]:
    casos = []
    for p in paginas:
        if not cota.pode():
            break
        resp = perguntar(chave, modelo, PROMPT_PAGINA + p["texto"], cota, max_tokens=3000)
        preco_ia = None
        if resp.get("json"):
            try:
                preco_ia = float(resp["json"].get("preco")) if resp["json"].get("preco") is not None else None
            except (TypeError, ValueError):
                preco_ia = None
        certo = bool(preco_ia and p["preco"] and abs(preco_ia - p["preco"]) / p["preco"] <= 0.02)
        casos.append(
            {
                "loja": p["loja"],
                "produto": p["produto"],
                "preco_codigo": p["preco"],
                "preco_ia": preco_ia,
                "certo": certo,
                "erro": resp.get("erro"),
                "ms": resp.get("ms"),
            }
        )
    return casos


def chave_ambiente() -> str | None:
    return os.environ.get("OPENROUTER_API_KEY") or None
