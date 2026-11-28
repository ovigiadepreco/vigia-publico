# P0 · rodada da noite de 28/11/2026 às 18h29 (Brasília)

Robô identificado (`Mozilla/5.0 (compatible; VigiaDePrecoBot/0.1; +https://github.com/ovigiadepreco/vigia-publico)`), sem login. Preço certo = até 15% da referência de 27–28/11.

## Critério de pronto

- **Esta rodada:** 3 de 10 lojas principais com todos os links certos (meta: 7).
- **Últimas 3 rodadas seguidas:** ainda faltam rodadas (1 de 3).
- **IA por foto:** melhor modelo `nvidia/nemotron-3.5-super-vl:free` acertou 1 de 3 (meta: 7 de 10).

## Lojas principais

| Loja | Resultado | Produto | Preço lido | Referência | Dif. | Como leu / por que falhou |
| --- | --- | --- | --- | --- | --- | --- |
| Magazine Luiza | sem preço | Samsung Galaxy S25 FE 256 GB | — | R$ 3.689,10 | — | recusado (HTTP 403) |
| Magazine Luiza | sem preço | Escova Secadora Britânia BEC02PR | — | R$ 94,91 | — | recusado (HTTP 403) |
| Magazine Luiza | sem preço | Truss Uso Obrigatório 260 ml | — | R$ 92,99 | — | recusado (HTTP 403) |
| Beleza na Web | sem preço | Neostrata Minesol Oil Control FPS 70 40 g | — | R$ 52,99 | — | falha de conexão: ReadTimeout: HTTPSConnectionPool(host='www.belezanaweb.com.br', port=443): Read timed out. (read timeout=25) |
| Beleza na Web | sem preço | Wella Ultimate Luxe Oil 100 ml | — | R$ 149,90 | — | falha de conexão: ReadTimeout: HTTPSConnectionPool(host='www.belezanaweb.com.br', port=443): Read timed out. (read timeout=25) |
| Drogasil | sem preço | Neutrogena Sun Fresh FPS 70 200 ml | — | R$ 62,59 | — | recusado (HTTP 403) |
| Drogasil | sem preço | ISDIN Micellar Solution 400 ml | — | R$ 105,90 | — | recusado (HTTP 403) |
| Droga Raia | sem preço | ISDIN Micellar Solution 400 ml | — | R$ 105,90 | — | recusado (HTTP 403) |
| Droga Raia | sem preço | Nivea Med Repair FPS 15 4,8 g | — | R$ 15,99 | — | recusado (HTTP 403) |
| Pague Menos | certo | Bioré Óleo Demaquilante 150 ml | R$ 41,99 | R$ 41,99 | +0,0% | API pública VTEX |
| Pague Menos | certo | La Roche-Posay Hyalu B5 Olhos 15 ml | R$ 220,99 | R$ 220,99 | +0,0% | API pública VTEX |
| Panvel | sem preço | Neostrata Minesol Oil Control FPS 70 40 g | — | R$ 67,90 | — | recusado (HTTP 403) |
| Panvel | sem preço | Bioré Óleo Demaquilante 150 ml | — | R$ 55,99 | — | recusado (HTTP 403) |
| Época Cosméticos | certo | L'Oréal Absolut Repair Molecular Leave-in 100 ml | R$ 257,90 | R$ 245,00 | +5,3% | metatag de preço |
| Época Cosméticos | certo | L'Oréal Absolut Repair Óleo 10 em 1 90 ml | R$ 191,90 | R$ 182,30 | +5,3% | metatag de preço |
| KaBuM! | certo | Samsung Galaxy S25 FE 256 GB | R$ 3.779,10 | R$ 3.779,10 | +0,0% | dados estruturados (JSON-LD) |
| Centauro | sem preço | Tênis Osklen Arpx Straps | — | R$ 554,30 | — | recusado (HTTP 403) |
| Casas Bahia | sem preço | Escova Secadora Britânia BEC02PR | — | R$ 89,91 | — | recusado (HTTP 403) |
| Casas Bahia | sem preço | L'Oréal Absolut Repair Óleo 10 em 1 90 ml | — | R$ 217,41 | — | recusado (HTTP 403) |

## Sites oficiais e lojas extras (não contam na meta)

| Loja | Resultado | Preço lido | Referência | Como leu / por que falhou |
| --- | --- | --- | --- | --- |
| Fast Shop | certo | R$ 99,90 | R$ 93,91 | API pública VTEX |
| Amo Beleza | conferir | R$ 189,90 | R$ 302,00 | API pública VTEX |
| Wella (site oficial) | conferir | R$ 76,90 | R$ 151,90 | API pública VTEX |
| Britânia (site oficial) | certo | R$ 99,90 | R$ 99,90 | API pública VTEX |
| The North Face (site oficial) | certo | R$ 449,00 | R$ 449,00 | API pública VTEX |
| Osklen (site oficial) | certo | R$ 647,00 | R$ 647,00 | API pública VTEX |
| Insider (site oficial) | certo | R$ 409,45 | R$ 409,45 | Shopify (.js público) |
| Becava (site oficial) | certo | R$ 172,00 | R$ 172,00 | Shopify (.js público) |

## Amazon e Mercado Livre (sem API)

| Loja | Resultado | Produto | Preço lido | Referência | Como leu / por que falhou |
| --- | --- | --- | --- | --- | --- |
| Amazon.com.br | conferir | L'Oréal Absolut Repair Óleo 10 em 1 90 ml | R$ 247,90 | R$ 129,90 | página da Amazon |
| Amazon.com.br | conferir | Neutrogena Sun Fresh FPS 70 200 ml | R$ 268,55 | R$ 53,71 | página da Amazon |
| Amazon.com.br | conferir | Samsung Galaxy S25 FE 256 GB | R$ 5.499,00 | R$ 3.499,20 | página da Amazon |
| Mercado Livre | sem preço | Samsung Galaxy S25 FE 256 GB | — | — | pediu login |
| Mercado Livre (API sem token) | falhou | `/products/MLB66267122` | — | — | recusado (HTTP 401) |
| Mercado Livre (API sem token) | falhou | `/products/MLB66267122/items` | — | — | recusado (HTTP 403) |

## Promobit

- **Galaxy S25 FE:** nenhuma oferta reconhecida nos dados (HTTP 200)
- **Neutrogena Sun Fresh:** nenhuma oferta reconhecida nos dados (HTTP 200)
- **Wella Ultimate Luxe Oil:** nenhuma oferta reconhecida nos dados (HTTP 200)

## IA gratuita (OpenRouter)

Modelos grátis com leitura de imagem hoje: 5 (`google/gemma-4-26b-a4b-it:free`, `google/gemma-4-31b-it:free`, `nvidia/nemotron-3.5-super-vl:free`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `particle-ai/particle-1:free`). Pedidos usados: 14 de 50 do dia.

As fotos são as fotos das próprias lojas (mais limpas que foto de celular). O teste com fotos de pessoas fica para a P3.

**`google/gemma-4-26b-a4b-it:free`: 0 de 3 fotos certas** · 3 erros seguidos

| Produto | Acertou | Resposta | Tempo |
| --- | --- | --- | --- |
| Samsung Galaxy S25 FE 256 GB | não | limite (429) | 0.2 s |
| Neutrogena Sun Fresh FPS 70 200 ml | não | limite (429) | 0.2 s |
| L'Oréal Absolut Repair Óleo 10 em 1 90 ml | não | limite (429) | 0.2 s |

**`google/gemma-4-31b-it:free`: 0 de 3 fotos certas** · 3 erros seguidos

| Produto | Acertou | Resposta | Tempo |
| --- | --- | --- | --- |
| Samsung Galaxy S25 FE 256 GB | não | limite (429) | 0.2 s |
| Neutrogena Sun Fresh FPS 70 200 ml | não | limite (429) | 0.2 s |
| L'Oréal Absolut Repair Óleo 10 em 1 90 ml | não | limite (429) | 0.2 s |

**`nvidia/nemotron-3.5-super-vl:free`: 1 de 3 fotos certas**

| Produto | Acertou | Resposta | Tempo |
| --- | --- | --- | --- |
| Samsung Galaxy S25 FE 256 GB | não | "" | 2.8 s |
| Neutrogena Sun Fresh FPS 70 200 ml | não | "" | 3.2 s |
| L'Oréal Absolut Repair Óleo 10 em 1 90 ml | sim | {"marca": "L'Oréal Professionnel", "modelo": "Série Expert", "nome": "Absolut Repair Oil", "tamanho": "90 ml"} | 17.6 s |

**Leitura de página com `nvidia/nemotron-3.5-super-vl:free`** (preço da IA contra o do código, até 2%):

| Loja | Produto | Código | IA | Certo |
| --- | --- | --- | --- | --- |
| Época Cosméticos | L'Oréal Absolut Repair Molecular Leave-in 100 ml | R$ 257,90 | — | não |
| Época Cosméticos | L'Oréal Absolut Repair Óleo 10 em 1 90 ml | R$ 191,90 | — | não |
| KaBuM! | Samsung Galaxy S25 FE 256 GB | R$ 3.779,10 | — | não |
| Amazon.com.br | L'Oréal Absolut Repair Óleo 10 em 1 90 ml | R$ 247,90 | — | não |
| Amazon.com.br | Neutrogena Sun Fresh FPS 70 200 ml | R$ 268,55 | — | não |

