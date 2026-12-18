# Margem e classificação de produtos

Ferramenta determinística do [Contexto e Capital](https://contextoecapital.com) para calcular margem de contribuição, preço mínimo, preço de vitrine com reserva de desconto e CAC máximo, e classificar cada produto pelo papel dele no catálogo: KVI, loss leader (produto chamariz), basket builder, repeat driver, trade-up, core profit, halo premium, bundle com âncora real ou unclassified.

A conta roda em script local, em Python puro, sem dependência externa e sem enviar dado da sua loja para serviço nenhum. A mesma entrada produz sempre a mesma saída. Claude, Codex ou qualquer outra IA entra depois, lendo a saída pronta e interpretando o resultado, sem recalcular número na mão e sem gastar token com aritmética.

## Como rodar, do jeito fácil

Exporte os produtos da Shopify e rode um comando só:

```bash
./precificar.sh produtos.csv
```

O script devolve no mesmo diretório o arquivo `produtos-precificados.csv`: a mesma planilha exportada da Shopify, com as colunas originais preservadas na mesma ordem para conferir ou reimportar, e os campos precificados acrescentados no fim de cada linha de variante, papel no catálogo, margem de contribuição em reais e percentual, preço mínimo, preço de vitrine com reserva de desconto, CAC máximo, resultado em 90 dias e status da conta. Linha de imagem extra fica com os campos novos em branco.

Você também pode mandar a planilha para o Claude, o Codex ou outra IA com acesso ao terminal e pedir para ela executar o script e entregar a planilha precificada no diretório da conversa. A skill em `skill/SKILL.md` ensina esse fluxo.

Imposto, taxas, frete, devolução, CAC, recompra e upsell, que a Shopify não entrega, entram com padrões sensatos embutidos e declarados na coluna de status: embalagem de R$ 3, frete subsidiado de R$ 10, gateway de 4%, imposto de 8%, devolução de 3% com custo de R$ 30, chargeback de 1%, CAC de R$ 35, upsell de 15% com contribuição de R$ 25, recompra de 15% em 90 dias com contribuição de R$ 35, piso de margem de 25% e reserva de desconto de 10%. São ponto de partida para a primeira leitura. Quando um número da sua loja for muito diferente e mudar a conta, troque só ele por variável de ambiente, por exemplo `CC_TAX_PCT=0.12 ./precificar.sh produtos.csv`, ou use o arquivo de complemento opcional descrito adiante. A única pergunta que vale fazer antes de rodar é se o custo por item está preenchido nas variantes, porque sem custo a margem daquele produto não existe e ele sai marcado no status.

Uso avançado, saída em JSON ou CSV de análise:

```bash
python3 scripts/classificar.py examples/shopify-produtos.csv --complemento examples/complemento.json
python3 scripts/classificar.py sua-planilha.csv --format csv --output resultado.csv
python3 scripts/classificar.py sua-planilha.csv --config meus-limiares.json
```

## Comandos na IA

A skill em `skill/SKILL.md` funciona em Claude e Codex e faz tudo de uma vez, chamando o script e só interpretando a saída, sem recalcular número.

- `/descagar a margem` ou `$descagar a margem`: recebe a planilha da Shopify, executa o script de shell e entrega a planilha precificada no diretório da conversa, com interpretação curta do resultado.
- `/arquitetar produtos`, `$arquitetar produtos` ou `@arquitetar produtos`: classifica cada produto no seu tipo, KVI, loss leader, basket builder, repeat driver, trade-up, core profit, halo premium, bundle e unclassified, com regra aplicada, evidências, outros candidatos e decisão sugerida entre manter, reposicionar ou descartar.

Os modelos de comando em `skill/commands/` servem para registrar os dois comandos na ferramenta que você usa.

## Entrada principal: CSV exportado da Shopify

O formato principal de entrada é o CSV de produtos exportado da Shopify, o arquivo que o dono de loja já tem na mão. Para exportar: no admin da Shopify, abra Produtos, clique em Exportar, escolha todos os produtos ou os selecionados e baixe o arquivo CSV. Antes de exportar, confira se o custo por item está preenchido em cada variante, no campo de preço do produto, porque é dele que sai a margem. Variante sem custo por item entra na análise com dado faltando e cai em unclassified até o custo ser informado.

O script reconhece a exportação sozinho, nos cabeçalhos atuais e nos antigos, e mapeia título, variante, SKU, preço, preço de comparação, custo por item, estoque e peso direto do arquivo. Linha de imagem extra é ignorada e o título do produto é carregado para as variantes seguintes.

A Shopify não entrega imposto, taxas, frete subsidiado, devolução, chargeback, CAC, recompra, upsell e métricas de classificação. Esse complemento entra com os padrões embutidos descritos acima, sem arquivo nenhum na frente do usuário. Quem quiser precisão por produto pode usar o arquivo JSON opcional, com um bloco `padrao` para a loja inteira e ajustes `por_sku` onde o número muda, passado com `--complemento`. O exemplo em `examples/complemento.json` mostra o formato, `examples/shopify-produtos.csv` traz uma exportação fictícia no formato Shopify, com variantes e linha de imagem, e `examples/shopify-produtos-precificados.csv` mostra a mesma planilha devolvida com os campos precificados.

## Entrada genérica

CSV com uma linha por SKU. Colunas essenciais: `sku`, `price`, `product_cost`, `packaging`, `freight_subsidy`, `gateway_pct`, `marketplace_pct`, `tax_pct`, `return_rate`, `return_cost`, `chargeback_pct`. Percentuais em fração, com 0,08 representando 8%. O arquivo `examples/produtos.csv` traz dados fictícios com todas as colunas aceitas, incluindo CAC, upsell, recompra, anexação, buscas, comparações, estoque e giro por unidades vendidas.

Colunas que alimentam a classificação: `attach_rate`, `searches_period`, `comparison_count`, `price_vs_market_pct`, `new_customer_share`, `repeat_cycle_days`, `trade_up_rate`, `is_bundle`, `bundle_anchor_price`, `ticket_lift_pct`, `halo_effect_pct`, `units_sold_period`, `repurchase_rate_90d`.

## Saída

Para cada SKU: papel atribuído, regra aplicada, evidências numéricas da classificação, outros papéis candidatos, custo variável total, margem de contribuição em reais e percentual, resultado do primeiro pedido depois do CAC, contribuição e resultado por cliente em 90 dias, CAC máximo para empatar, preço mínimo pelo piso de margem e preço de vitrine com reserva de desconto.

## Regras de classificação

Cada papel tem regra explícita com limiar configurável em JSON. A ordem de prioridade é bundle, halo premium, loss leader, KVI, core profit, repeat driver, basket builder, trade-up e, sem nenhuma regra atendida, unclassified. Produto com dado essencial faltando cai em unclassified com a lista do que falta, em vez de receber papel chutado. Os limiares padrão são ponto de partida ilustrativo e devem ser calibrados com o histórico da sua loja.

## Testes

```bash
python3 -m unittest discover -s tests -v
```

Os testes conferem as fórmulas contra os valores do artigo do Contexto e Capital: contribuição de R$ 48,70, CAC máximo de R$ 64,06, preço mínimo de R$ 89,34 e preço de vitrine de R$ 99,27, além do papel de cada produto do exemplo e do determinismo da saída.

## Licença

MIT. Use, copie, adapte e distribua, mantendo o aviso de copyright.

## Contexto e Capital

Estratégia, marketing, impostos e gestão prática para quem já vende online e quer margem, caixa e crescimento sob controle: [contextoecapital.com](https://contextoecapital.com). A conta completa por trás desta ferramenta está no artigo [Como não cagar com a margem da sua loja online](https://contextoecapital.com/como-nao-cagar-margem-loja-online/).
