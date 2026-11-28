# P0 · rodada da noite de 28/11/2026 às 18h34 (Brasília)

Robô identificado (`Mozilla/5.0 (compatible; VigiaDePrecoBot/0.1; +https://github.com/ovigiadepreco/vigia-publico)`), sem login. Preço certo = até 15% da referência de 27–28/11.

## Critério de pronto

- **Esta rodada:** 2 de 10 lojas principais com todos os links certos (meta: 7).
- **Últimas 3 rodadas seguidas:** ainda faltam rodadas (2 de 3).
- **IA por foto:** melhor modelo `nvidia/nemotron-3.5-super-vl:free` acertou 1 de 9 (meta: 7 de 10).

## Lojas principais

| Loja | Resultado | Produto | Preço lido | Referência | Dif. | Como leu / por que falhou |
| --- | --- | --- | --- | --- | --- | --- |
| Magazine Luiza | sem preço | Samsung Galaxy S25 FE 256 GB | — | R$ 3.689,10 | — | recusado (HTTP 403) |
| Magazine Luiza | sem preço | Escova Secadora Britânia BEC02PR | — | R$ 94,91 | — | recusado (HTTP 403) |
| Magazine Luiza | sem preço | Truss Uso Obrigatório 260 ml | — | R$ 92,99 | — | recusado (HTTP 403) |
| Beleza na Web | sem preço | Neostrata Minesol Oil Control FPS 70 40 g | — | R$ 52,99 | — | falha de conexão: demorou mais de 40 s (2 tentativas) |
| Beleza na Web | sem preço | Wella Ultimate Luxe Oil 100 ml | — | R$ 149,90 | — | falha de conexão: demorou mais de 40 s (2 tentativas) |
| Drogasil | sem preço | Neutrogena Sun Fresh FPS 70 200 ml | — | R$ 62,59 | — | recusado (HTTP 403) |
| Drogasil | sem preço | ISDIN Micellar Solution 400 ml | — | R$ 105,90 | — | recusado (HTTP 403) |
| Droga Raia | sem preço | ISDIN Micellar Solution 400 ml | — | R$ 105,90 | — | recusado (HTTP 403) |
| Droga Raia | sem preço | Nivea Med Repair FPS 15 4,8 g | — | R$ 15,99 | — | recusado (HTTP 403) |
| Pague Menos | certo | Bioré Óleo Demaquilante 150 ml | R$ 41,99 | R$ 41,99 | +0,0% | API pública VTEX |
| Pague Menos | certo | La Roche-Posay Hyalu B5 Olhos 15 ml | R$ 220,99 | R$ 220,99 | +0,0% | API pública VTEX |
| Panvel | sem preço | Neostrata Minesol Oil Control FPS 70 40 g | — | R$ 67,90 | — | recusado (HTTP 403) |
| Panvel | sem preço | Bioré Óleo Demaquilante 150 ml | — | R$ 55,99 | — | recusado (HTTP 403) |
| Época Cosméticos | sem preço | L'Oréal Absolut Repair Molecular Leave-in 100 ml | — | R$ 245,00 | — | recusado (HTTP 429) |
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
| Wella (site oficial) | certo | R$ 151,90 | R$ 151,90 | API pública VTEX (2 variações; usada: Óleo Wella Professionals Ultimate Luxe Oil 100ml) |
| Britânia (site oficial) | certo | R$ 99,90 | R$ 99,90 | API pública VTEX |
| The North Face (site oficial) | certo | R$ 449,00 | R$ 449,00 | API pública VTEX (4 variações; usada: M) |
| Osklen (site oficial) | certo | R$ 647,00 | R$ 647,00 | API pública VTEX (4 variações; usada: Canvas ag sneaker masc - areia - 42) |
| Insider (site oficial) | certo | R$ 409,45 | R$ 409,45 | Shopify (.js público) |
| Becava (site oficial) | certo | R$ 172,00 | R$ 172,00 | Shopify (.js público) |

## Amazon e Mercado Livre (sem API)

| Loja | Resultado | Produto | Preço lido | Referência | Como leu / por que falhou |
| --- | --- | --- | --- | --- | --- |
| Amazon.com.br | conferir | L'Oréal Absolut Repair Óleo 10 em 1 90 ml | R$ 247,90 | R$ 129,90 | página da Amazon (preços na página: 129.90, 129.90, 129.90, 129.90, 247.90) |
| Amazon.com.br | conferir | Neutrogena Sun Fresh FPS 70 200 ml | R$ 268,55 | R$ 53,71 | página da Amazon (preços na página: 53.71, 268.55, 53.71, 53.71, 51.02, 255.10, 255.10, 53.71) |
| Amazon.com.br | conferir | Samsung Galaxy S25 FE 256 GB | R$ 5.499,00 | R$ 3.499,20 | página da Amazon (preços na página: 3419.05, 3599.00, 3599.00, 3073.09, 3599.00, 3599.00, 3073.09, 5499.00) |
| Mercado Livre | sem preço | Samsung Galaxy S25 FE 256 GB | — | — | pediu login |
| Mercado Livre (API sem token) | falhou | `/products/MLB66267122` | — | — | recusado (HTTP 401) |
| Mercado Livre (API sem token) | falhou | `/products/MLB66267122/items` | — | — | recusado (HTTP 403) |

## Promobit

- **Galaxy S25 FE:** nenhuma oferta reconhecida nos dados (HTTP 200) · diagnóstico: {"chaves_topo": ["searchContext"], "objetos_com_preco": []}
- **Neutrogena Sun Fresh:** nenhuma oferta reconhecida nos dados (HTTP 200) · diagnóstico: {"chaves_topo": ["searchContext"], "objetos_com_preco": []}
- **Wella Ultimate Luxe Oil:** nenhuma oferta reconhecida nos dados (HTTP 200) · diagnóstico: {"chaves_topo": ["searchContext"], "objetos_com_preco": []}

## IA gratuita (OpenRouter)

Modelos grátis com leitura de imagem hoje: 5 (`google/gemma-4-26b-a4b-it:free`, `google/gemma-4-31b-it:free`, `nvidia/nemotron-3.5-super-vl:free`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `particle-ai/particle-1:free`). Pedidos usados: 18 de 50 do dia.

As fotos são as fotos das próprias lojas (mais limpas que foto de celular). O teste com fotos de pessoas fica para a P3.

Fotos usadas: Samsung Galaxy S25 FE 256 GB (KaBuM!, foto baixada); Escova Secadora Britânia BEC02PR (Fast Shop, endereço da foto (download: 429, text/plain; charset=)); Wella Ultimate Luxe Oil 100 ml (Amo Beleza, endereço da foto (download: 429, text/plain; charset=)); Neutrogena Sun Fresh FPS 70 200 ml (Amazon.com.br, foto baixada); Bioré Óleo Demaquilante 150 ml (Pague Menos, endereço da foto (download: 429, text/plain; charset=)); La Roche-Posay Hyalu B5 Olhos 15 ml (Pague Menos, endereço da foto (download: 429, text/plain; charset=)); L'Oréal Absolut Repair Óleo 10 em 1 90 ml (Época Cosméticos, endereço da foto (download: 429, text/plain; charset=)); Fleece The North Face Glacier 1/4 Zip (The North Face (site oficial), endereço da foto (download: 429, text/plain; charset=)); Tênis Osklen Canvas AG Sneaker (Osklen (site oficial), endereço da foto (download: 429, text/plain; charset=)).

**`google/gemma-4-26b-a4b-it:free`: 0 de 2 fotos certas** · 2 erros seguidos (modelo fora do ar ou no limite)

| Produto | Acertou | Resposta | Tempo |
| --- | --- | --- | --- |
| Samsung Galaxy S25 FE 256 GB | não | limite (429) | 0.3 s |
| Escova Secadora Britânia BEC02PR | não | limite (429) | 0.9 s |

**`google/gemma-4-31b-it:free`: 0 de 2 fotos certas** · 2 erros seguidos (modelo fora do ar ou no limite)

| Produto | Acertou | Resposta | Tempo |
| --- | --- | --- | --- |
| Samsung Galaxy S25 FE 256 GB | não | limite (429) | 0.1 s |
| Escova Secadora Britânia BEC02PR | não | limite (429) | 0.4 s |

**`nvidia/nemotron-3.5-super-vl:free`: 1 de 9 fotos certas**

| Produto | Acertou | Resposta | Tempo |
| --- | --- | --- | --- |
| Samsung Galaxy S25 FE 256 GB | não | {"marca": "Samsung", "modelo": "Galaxy S21 FE 5G", "nome": "Smartphone Samsung Galaxy S21 FE 5G", "tamanho": n | 8.6 s |
| Escova Secadora Britânia BEC02PR | não | HTTP 404: {"error":{"message":"No endpoints found that support image URLs","code":404,"metadata":{"routing_funnel":[{"step":"Initial Endpoints","endpoint_count":1}],"fail | 0.0 s |
| Wella Ultimate Luxe Oil 100 ml | não | HTTP 404: {"error":{"message":"No endpoints found that support image URLs","code":404,"metadata":{"routing_funnel":[{"step":"Initial Endpoints","endpoint_count":1}],"fail | 0.0 s |
| Neutrogena Sun Fresh FPS 70 200 ml | sim | {"marca": "Neutrogena", "modelo": "Sun Fresh", "nome": "Protetor Solar FPS 70", "tamanho": "200 mL"} | 6.6 s |
| Bioré Óleo Demaquilante 150 ml | não | HTTP 404: {"error":{"message":"No endpoints found that support image URLs","code":404,"metadata":{"routing_funnel":[{"step":"Initial Endpoints","endpoint_count":1}],"fail | 0.0 s |
| La Roche-Posay Hyalu B5 Olhos 15 ml | não | HTTP 404: {"error":{"message":"No endpoints found that support image URLs","code":404,"metadata":{"routing_funnel":[{"step":"Initial Endpoints","endpoint_count":1}],"fail | 0.0 s |
| L'Oréal Absolut Repair Óleo 10 em 1 90 ml | não | HTTP 404: {"error":{"message":"No endpoints found that support image URLs","code":404,"metadata":{"routing_funnel":[{"step":"Initial Endpoints","endpoint_count":1}],"fail | 0.1 s |
| Fleece The North Face Glacier 1/4 Zip | não | HTTP 404: {"error":{"message":"No endpoints found that support image URLs","code":404,"metadata":{"routing_funnel":[{"step":"Initial Endpoints","endpoint_count":1}],"fail | 0.0 s |
| Tênis Osklen Canvas AG Sneaker | não | HTTP 404: {"error":{"message":"No endpoints found that support image URLs","code":404,"metadata":{"routing_funnel":[{"step":"Initial Endpoints","endpoint_count":1}],"fail | 0.0 s |

**Leitura de página com `nvidia/nemotron-3.5-super-vl:free`** (preço da IA contra o do código, até 2%):

| Loja | Produto | Código | IA | Certo |
| --- | --- | --- | --- | --- |
| Época Cosméticos | L'Oréal Absolut Repair Óleo 10 em 1 90 ml | R$ 191,90 | resposta vazia | não |
| KaBuM! | Samsung Galaxy S25 FE 256 GB | R$ 3.779,10 | resposta vazia | não |
| Amazon.com.br | L'Oréal Absolut Repair Óleo 10 em 1 90 ml | R$ 247,90 | R$ 123,45 | não |
| Amazon.com.br | Neutrogena Sun Fresh FPS 70 200 ml | R$ 268,55 | R$ 123,45 | não |
| Amazon.com.br | Samsung Galaxy S25 FE 256 GB | R$ 5.499,00 | R$ 123,45 | não |

