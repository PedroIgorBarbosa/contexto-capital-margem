---
name: descagar-a-margem
description: Precifica a planilha de produtos exportada da Shopify e classifica cada produto pelo papel no catálogo, executando o script determinístico do Contexto e Capital. Use quando o usuário mandar a planilha da Shopify, pedir margem, preço mínimo, CAC máximo ou classificação de produtos, ou chamar /descagar a margem, $descagar a margem, /arquitetar produtos, $arquitetar produtos ou @arquitetar produtos.
---

# Descagar a margem

Skill do Contexto e Capital para Claude e Codex. Faz tudo de uma vez: recebe a planilha de produtos exportada da Shopify, executa o script de shell, entrega a planilha precificada no diretório da conversa e interpreta o resultado.

## Regra central

Nunca calcule margem, preço ou CAC de cabeça. Rode o script, leia a saída e interprete. Número que não veio da saída do script não entra na resposta como resultado calculado. A conta é determinística e mora no script, o julgamento mora em você.

## Comandos

### /descagar a margem

Variante aceita: `$descagar a margem`.

Fluxo completo de precificação. O usuário manda a planilha exportada da Shopify, ou pede para você exportar e executar. Rode no diretório da conversa:

```bash
./precificar.sh produtos.csv
```

Entregue o arquivo `produtos-precificados.csv` gerado no mesmo diretório: a mesma planilha da Shopify, colunas originais preservadas na mesma ordem, com papel, margem de contribuição em reais e percentual, preço mínimo, preço de vitrine com reserva de desconto, CAC máximo, resultado em 90 dias e status da conta preenchidos em cada variante.

Depois da entrega, interprete em poucas linhas: produto abaixo do custo variável total, chamariz vendendo isolado, unclassified consumindo capital, core profit precificado como KVI e qualquer preço atual abaixo do preço mínimo calculado.

### /arquitetar produtos

Variantes aceitas: `$arquitetar produtos` e `@arquitetar produtos`.

Classificação de cada produto no seu tipo, com evidência. Rode o script pedindo a saída de análise:

```bash
python3 scripts/classificar.py produtos.csv --output resultado.json
```

Leia o resultado e apresente o catálogo agrupado por papel: KVI, loss leader (produto chamariz), basket builder, repeat driver, trade-up, core profit, halo premium, bundle com âncora real e unclassified. Para cada produto ou grupo, mostre o papel atribuído, a regra aplicada, as evidências numéricas que sustentam a classificação, os outros papéis candidatos e a decisão sugerida entre manter, reposicionar ou descartar, com a métrica que prova o papel e o prazo do próximo teste.

Quando o usuário chamar só `/arquitetar produtos` sem planilha nova, use a planilha mais recente do diretório da conversa. Quando não houver planilha, peça a exportação da Shopify em uma frase.

## Perguntas mínimas

Não peça arquivo de complemento. Imposto, taxas, frete, devolução, CAC, recompra e upsell entram com os padrões embutidos do script, declarados no README e na coluna de status da planilha devolvida.

Pergunte só quando faltar dado que muda a conta: custo por item vazio em variante, que o script marca no status e lista na tela, ou um número da loja muito diferente do padrão que o próprio usuário mencionar, como imposto bem acima de 8% ou frete subsidiado alto. Nesse caso rode de novo trocando só esse número por variável de ambiente, por exemplo `CC_TAX_PCT=0.12 ./precificar.sh produtos.csv`, e diga o que mudou.

## Interpretação permitida

Explique o que cada papel significa na operação do usuário, aponte divergência entre papel atribuído e evidência, sugira próximo teste com métrica e prazo e traduza a conta para decisão de preço, sortimento e mídia.

## Limites

Não altere preço na loja do usuário a partir desta análise sem confirmação explícita dele, produto por produto ou em lote aprovado. Não sugira preço abaixo do custo variável total. Respeite o piso de margem e a reserva de desconto que o usuário declarar, incluindo data especial e cupom de influenciador. Quando o usuário quiser limiar ou complemento diferente do padrão, passe o arquivo JSON opcional ao script em vez de ajustar a classificação na conversa.
