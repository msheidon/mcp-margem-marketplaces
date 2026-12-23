#!/usr/bin/env python3
"""Servidor MCP (stdio) de margem por venda em marketplaces.

Sem dependências: implementa o protocolo MCP (JSON-RPC 2.0, uma mensagem
por linha) só com a biblioteca padrão. Rode com: python3 server.py
"""

from __future__ import annotations

import json
import sys
from typing import Any

import margem

NOME = "mcp-margem-marketplaces"
VERSAO = "0.1.1"
VERSOES_PROTOCOLO = ["2025-06-18", "2025-03-26", "2024-11-05"]

_CANAL = {
    "description": (
        "Nome de um canal do arquivo de taxas (MARGEM_TAXAS) ou um objeto com as taxas: "
        "{nome, percentual, custo_fixo} ou {nome, faixas: [{ate, percentual, custo_fixo}]}."
    ),
    "oneOf": [
        {"type": "string"},
        {
            "type": "object",
            "properties": {
                "nome": {"type": "string"},
                "percentual": {"type": "number", "description": "Tarifa em % sobre o preço."},
                "custo_fixo": {"type": "number", "description": "Valor fixo por venda, em R$."},
                "faixas": {
                    "type": "array",
                    "description": "Tarifas por faixa de preço, em ordem crescente. Última faixa com ate=null.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "ate": {"type": ["number", "null"]},
                            "percentual": {"type": "number"},
                            "custo_fixo": {"type": "number"},
                        },
                        "required": ["percentual"],
                    },
                },
            },
        },
    ],
}

_CUSTOS = {
    "custo_produto": {"type": "number", "description": "Custo do produto por unidade, em R$."},
    "frete_vendedor": {"type": "number", "description": "Parte do frete paga por você, em R$."},
    "imposto_percentual": {"type": "number", "description": "Imposto sobre a venda, em % (ex.: Simples)."},
    "outros_percentuais": {"type": "number", "description": "Outros custos em % do preço (anúncios, antecipação)."},
    "outros_custos": {"type": "number", "description": "Outros custos fixos por venda, em R$ (embalagem, etiqueta)."},
}

FERRAMENTAS = [
    {
        "name": "calcular_margem",
        "title": "Calcular margem de uma venda",
        "description": "Calcula tarifa do marketplace, lucro e margem de uma venda em um canal.",
        "inputSchema": {
            "type": "object",
            "properties": {"preco_venda": {"type": "number"}, "canal": _CANAL, **_CUSTOS},
            "required": ["preco_venda", "canal", "custo_produto"],
        },
    },
    {
        "name": "preco_minimo",
        "title": "Preço mínimo para uma margem",
        "description": "Menor preço de venda que atinge a margem desejada (0 = sem prejuízo) em um canal.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "canal": _CANAL,
                "margem_alvo": {"type": "number", "description": "Margem desejada em % do preço. Padrão 0."},
                **_CUSTOS,
            },
            "required": ["canal", "custo_produto"],
        },
    },
    {
        "name": "comparar_canais",
        "title": "Comparar canais",
        "description": "Compara lucro e margem do mesmo produto, pelo mesmo preço, em vários canais.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "preco_venda": {"type": "number"},
                "canais": {"type": "array", "items": _CANAL, "minItems": 1},
                **_CUSTOS,
            },
            "required": ["preco_venda", "canais", "custo_produto"],
        },
    },
    {
        "name": "listar_canais",
        "title": "Listar canais configurados",
        "description": "Mostra os canais do arquivo de taxas, com faixas, fonte e data de verificação.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

for _f in FERRAMENTAS:
    _f["inputSchema"]["additionalProperties"] = False
_ESQUEMAS = {f["name"]: f["inputSchema"] for f in FERRAMENTAS}


def _executar(nome: str, args: dict[str, Any]) -> Any:
    margem.conferir_campos(args, _ESQUEMAS[nome]["properties"], f"'{nome}'")
    canais = margem.carregar_canais()
    if nome == "listar_canais":
        return {
            "arquivo": "MARGEM_TAXAS não definido" if not canais else "ok",
            "canais": [
                {
                    "nome": c.nome,
                    "faixas": [vars(f) for f in c.faixas],
                    "fonte": c.fonte,
                    "verificado_em": c.verificado_em,
                    "observacao": c.observacao,
                }
                for c in canais.values()
            ],
        }
    custos = margem.custos_de_dict(args)
    if nome == "calcular_margem":
        canal = margem.resolver_canal(args.get("canal"), canais)
        return margem.calcular_margem(args.get("preco_venda"), canal, custos)
    if nome == "preco_minimo":
        canal = margem.resolver_canal(args.get("canal"), canais)
        return margem.preco_minimo(canal, custos, args.get("margem_alvo", 0))
    if nome == "comparar_canais":
        lista = args.get("canais")
        if not isinstance(lista, list) or not lista:
            raise margem.ErroEntrada("'canais' precisa ser uma lista com pelo menos um canal.")
        return margem.comparar_canais(
            args.get("preco_venda"), [margem.resolver_canal(c, canais) for c in lista], custos
        )
    raise KeyError(nome)


def tratar(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Responde uma mensagem JSON-RPC. Notificações (sem id) não têm resposta."""
    metodo = msg.get("method")
    id_ = msg.get("id")
    if id_ is None:
        return None

    def ok(resultado: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": id_, "result": resultado}

    def erro(codigo: int, texto: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": id_, "error": {"code": codigo, "message": texto}}

    if metodo == "initialize":
        pedida = (msg.get("params") or {}).get("protocolVersion")
        return ok(
            {
                "protocolVersion": pedida if pedida in VERSOES_PROTOCOLO else VERSOES_PROTOCOLO[0],
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": NOME, "version": VERSAO},
                "instructions": (
                    "Calcula margem real por venda em marketplaces. As taxas vêm do arquivo "
                    "MARGEM_TAXAS ou do próprio pedido; confira sempre as taxas vigentes no painel do vendedor."
                ),
            }
        )
    if metodo == "ping":
        return ok({})
    if metodo == "tools/list":
        return ok({"tools": FERRAMENTAS})
    if metodo == "tools/call":
        params = msg.get("params") or {}
        nome = params.get("name")
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            return erro(-32602, "'arguments' precisa ser um objeto.")
        if nome not in {f["name"] for f in FERRAMENTAS}:
            return erro(-32602, f"Ferramenta desconhecida: {nome}")
        try:
            resultado = _executar(nome, args)
        except margem.ErroEntrada as exc:
            return ok({"content": [{"type": "text", "text": str(exc)}], "isError": True})
        texto = json.dumps(resultado, ensure_ascii=False, indent=2)
        return ok({"content": [{"type": "text", "text": texto}], "structuredContent": resultado})
    return erro(-32601, f"Método não suportado: {metodo}")


def main() -> None:
    for linha in sys.stdin:
        linha = linha.strip()
        if not linha:
            continue
        try:
            msg = json.loads(linha)
        except json.JSONDecodeError:
            resposta: Any = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON inválido"}}
        else:
            if isinstance(msg, list):
                resposta = [r for r in (tratar(m) for m in msg if isinstance(m, dict)) if r] or None
            elif isinstance(msg, dict):
                resposta = tratar(msg)
            else:
                resposta = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Pedido inválido"}}
        if resposta is not None:
            sys.stdout.write(json.dumps(resposta, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
