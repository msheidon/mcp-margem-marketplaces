# mcp-margem-marketplaces

> **Este projeto mudou de endereço.** O servidor agora faz parte do [gestor-marketplace](https://github.com/msheidon/gestor-marketplace), que também analisa relatórios de vendas. Este repositório não recebe mais atualizações.

Servidor MCP que mostra quanto sobra de verdade em cada venda no Mercado Livre, na Shopee ou em qualquer marketplace: tarifa, frete, imposto, anúncios e custo do produto, num só cálculo. Funciona com o Claude e com qualquer cliente MCP.

- **Sem dependências:** só Python 3.10+, nada para instalar.
- **Suas taxas, não as nossas:** as tarifas mudam por categoria, tipo de anúncio e perfil do vendedor. Você define as suas em um arquivo JSON, com a fonte e a data em que conferiu, ou manda direto na pergunta.
- **Faixas de preço:** suporta tarifa diferente por faixa de preço (percentual + valor fixo por venda).

## Ferramentas

| Ferramenta | O que faz |
|---|---|
| `calcular_margem` | Tarifa do marketplace, repasse, lucro, margem e retorno sobre o custo de uma venda. |
| `preco_minimo` | Menor preço que atinge a margem que você quer (ou que só evita prejuízo), respeitando as faixas. |
| `comparar_canais` | Mesmo produto e mesmo preço em vários canais, do mais para o menos lucrativo. |
| `listar_canais` | Mostra os canais configurados, com fonte e data de verificação. |

Exemplos do que perguntar ao Claude:

- "Vendo um fone a R$ 129,90 que me custa R$ 52. Quanto sobra no Clássico e no Premium do Mercado Livre, com 6% de Simples e R$ 18 de frete?"
- "Qual o preço mínimo para ter 20% de margem na Shopee?"

## Instalação

1. Baixe este repositório.
2. Copie `taxas.exemplo.json` para `taxas.json` e ajuste com as tarifas do **seu** painel de vendedor. Os valores do exemplo são ilustrativos.
3. Conecte ao seu cliente MCP.

**Claude Code**

```bash
claude mcp add margem --env MARGEM_TAXAS=/caminho/taxas.json -- python3 /caminho/server.py
```

**Claude Desktop** (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "margem": {
      "command": "python3",
      "args": ["/caminho/server.py"],
      "env": { "MARGEM_TAXAS": "/caminho/taxas.json" }
    }
  }
}
```

Sem `MARGEM_TAXAS` o servidor também funciona: basta informar as taxas no pedido (`{"percentual": 12, "custo_fixo": 0}`).

## Arquivo de taxas

```json
{
  "canais": {
    "mercadolivre_classico": {
      "percentual": 12,
      "custo_fixo": 0,
      "fonte": "https://www.mercadolivre.com.br/ajuda/870",
      "verificado_em": "2026-12-02"
    },
    "minha_loja_shopee": {
      "faixas": [
        { "ate": 79.99, "percentual": 20, "custo_fixo": 4 },
        { "ate": null, "percentual": 14, "custo_fixo": 20 }
      ],
      "fonte": "Central do Vendedor",
      "verificado_em": "AAAA-MM-DD"
    }
  }
}
```

- `percentual`: tarifa em % sobre o preço de venda.
- `custo_fixo`: valor fixo por venda, em R$.
- `faixas`: tarifas por faixa de preço, em ordem crescente; `ate` é o preço máximo da faixa (inclusive) e a última faixa usa `null`.

> As tarifas acima são exemplos. Confira sempre os valores vigentes no painel do vendedor de cada marketplace antes de decidir preço.

## Como o cálculo é feito

```
tarifa  = preço × percentual da faixa + custo fixo da faixa
lucro   = preço − tarifa − imposto − outros % − frete do vendedor − outros custos − custo do produto
margem  = lucro ÷ preço
repasse = preço − tarifa − frete do vendedor
```

O preço mínimo é arredondado para cima no centavo, então sempre atinge a margem pedida.

## Testes

```bash
python3 -m unittest discover -s tests -v
```

## Contribuindo

Issues e pull requests são bem-vindos, principalmente:

- modelos de taxas de outros marketplaces (Amazon, Magalu, TikTok Shop), sempre com fonte e data;
- integração com APIs oficiais de frete e de tarifas.

## English

MCP server that computes the real per-sale margin on Brazilian marketplaces (Mercado Livre, Shopee and others): marketplace fees with price tiers, shipping, taxes, ads and product cost. Zero dependencies (Python 3.10+). Fees are user-configured in a JSON file with source and verification date. Tools: `calcular_margem`, `preco_minimo`, `comparar_canais`, `listar_canais`.

## Licença

MIT
