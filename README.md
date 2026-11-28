# Vigia de Preço

Versão pública do Vigia de Preço: qualquer pessoa cadastra produtos de lojas brasileiras e recebe um aviso quando o preço fica bom de verdade (pelo menos 10% abaixo da média de 12 meses, ou o menor preço já registrado).

Em construção. Fase atual: **P0 · prova de leitura**.

## P0 · prova de leitura

Antes de construir o site, a P0 mede se dá para ler os preços das lojas de graça, a partir de um servidor, sem login.

- `p0/casos.json`: links de teste e preços de referência.
- `p0/leitor.py`: leitores (API pública VTEX, Shopify, dados estruturados da página, Amazon).
- `p0/ia.py`: teste dos modelos gratuitos do OpenRouter (identificar produto por foto e ler preço de página).
- `p0/rodar.py`: roda tudo e grava o relatório em `relatorios/p0/` (o mais recente em `relatorios/p0/ultimo.md`).
- A rodada roda sozinha às 7h45 e às 20h45 (Brasília) pelo GitHub Actions. A IA só é testada quando alguém pede (ou num envio com `[ia]` na mensagem), para não gastar a cota grátis do dia.

**Pronto quando:** pelo menos 7 das 10 lojas principais com o preço certo em 3 rodadas seguidas, e pelo menos 1 modelo grátis acertando marca e modelo em 7 de 10 fotos.

O robô se identifica como `VigiaDePrecoBot`, lê só páginas públicas, duas vezes por dia, com pausa entre pedidos à mesma loja.
