import json
import os
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import margem  # noqa: E402

SIMPLES = margem.canal_de_dict("simples", {"percentual": 10, "custo_fixo": 5})
FAIXAS = margem.canal_de_dict(
    "faixas",
    {"faixas": [{"ate": 79.99, "percentual": 20, "custo_fixo": 4}, {"ate": None, "percentual": 14, "custo_fixo": 20}]},
)


class CalculoTest(unittest.TestCase):
    def test_margem_basica(self):
        custos = margem.Custos(custo_produto=40, frete_vendedor=10, imposto_percentual=6, outros_custos=2)
        r = margem.calcular_margem(100, SIMPLES, custos)
        # tarifa 10 + 5 = 15; imposto 6; total 40 + 15 + 6 + 10 + 2 = 73
        self.assertEqual(r["tarifa_marketplace"], 15)
        self.assertEqual(r["imposto"], 6)
        self.assertEqual(r["lucro"], 27)
        self.assertEqual(r["margem_percentual"], 27)
        self.assertEqual(r["repasse_marketplace"], 75)
        self.assertEqual(r["retorno_sobre_custo_percentual"], 67.5)

    def test_faixa_pelo_preco(self):
        custos = margem.Custos(custo_produto=0)
        self.assertEqual(margem.calcular_margem(79.99, FAIXAS, custos)["faixa_aplicada"]["percentual"], 20)
        self.assertEqual(margem.calcular_margem(80, FAIXAS, custos)["faixa_aplicada"]["percentual"], 14)

    def test_preco_minimo_atinge_margem_e_centavo_abaixo_nao(self):
        for canal in (SIMPLES, FAIXAS):
            for alvo in (0, 10, 25):
                with self.subTest(canal=canal.nome, alvo=alvo):
                    custos = margem.Custos(custo_produto=35, frete_vendedor=8, imposto_percentual=4)
                    r = margem.preco_minimo(canal, custos, alvo)
                    self.assertTrue(r["possivel"])
                    p = r["preco_minimo"]
                    self.assertGreaterEqual(margem.lucro_exato(p, canal, custos) / p * 100, alvo - 1e-9)
                    q = round(p - 0.01, 2)
                    self.assertLess(margem.lucro_exato(q, canal, custos) / q * 100, alvo)
                    self.assertAlmostEqual(r["conferencia"]["lucro"], margem.lucro_exato(p, canal, custos), places=2)

    def test_preco_minimo_salto_de_faixa(self):
        # Na primeira faixa o custo não fecha até 79,99; o mínimo vira o início da segunda.
        custos = margem.Custos(custo_produto=60)
        r = margem.preco_minimo(FAIXAS, custos, 0)
        self.assertTrue(r["possivel"])
        self.assertGreater(r["preco_minimo"], 79.99)
        self.assertGreaterEqual(r["conferencia"]["lucro"], 0)

    def test_impossivel(self):
        r = margem.preco_minimo(SIMPLES, margem.Custos(custo_produto=10), margem_alvo=95)
        self.assertFalse(r["possivel"])

    def test_comparar(self):
        r = margem.comparar_canais(100, [SIMPLES, FAIXAS], margem.Custos(custo_produto=40))
        self.assertEqual(r["melhor_canal"], "simples")
        self.assertGreaterEqual(r["ranking"][0]["lucro"], r["ranking"][1]["lucro"])

    def test_entradas_invalidas(self):
        with self.assertRaises(margem.ErroEntrada):
            margem.calcular_margem(0, SIMPLES, margem.Custos(custo_produto=1))
        with self.assertRaises(margem.ErroEntrada):
            margem.custos_de_dict({"custo_produto": "abc"})
        with self.assertRaises(margem.ErroEntrada):
            margem.canal_de_dict("x", {"faixas": [{"ate": 100, "percentual": 10}, {"ate": 50, "percentual": 10}]})
        with self.assertRaises(margem.ErroEntrada):
            margem.resolver_canal("nao_existe", {})

    def test_campo_desconhecido_no_canal(self):
        with self.assertRaisesRegex(margem.ErroEntrada, "'custo_fxo'.*aceitos:.*custo_fixo"):
            margem.canal_de_dict("x", {"percentual": 10, "custo_fxo": 5})
        with self.assertRaisesRegex(margem.ErroEntrada, "faixa 1"):
            margem.canal_de_dict("x", {"faixas": [{"ate": None, "percentual": 10, "fixo": 5}]})
        margem.canal_de_dict("x", {"_nota": "comentário", "percentual": 10})

    def test_arquivo_exemplo_carrega(self):
        canais = margem.carregar_canais(os.path.join(RAIZ, "taxas.exemplo.json"))
        self.assertIn("mercadolivre_classico", canais)
        self.assertEqual(len(canais["shopee_exemplo"].faixas), 2)


class ProtocoloTest(unittest.TestCase):
    def conversar(self, mensagens, env=None):
        entrada = "\n".join(json.dumps(m) for m in mensagens) + "\n"
        proc = subprocess.run(
            [sys.executable, os.path.join(RAIZ, "server.py")],
            input=entrada, capture_output=True, text=True, timeout=10, cwd=RAIZ,
            env={**os.environ, **(env or {})},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [json.loads(l) for l in proc.stdout.splitlines() if l.strip()]

    def test_fluxo_completo(self):
        exemplo = os.path.join(RAIZ, "taxas.exemplo.json")
        respostas = self.conversar(
            [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "calcular_margem",
                            "arguments": {"preco_venda": 100, "canal": "mercadolivre_classico", "custo_produto": 50}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                 "params": {"name": "calcular_margem", "arguments": {"preco_venda": 100, "canal": "x", "custo_produto": 50}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "nao_existe", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 6, "method": "metodo/inexistente"},
            ],
            env={"MARGEM_TAXAS": exemplo},
        )
        por_id = {r["id"]: r for r in respostas}
        self.assertEqual(len(respostas), 6)  # a notificação não tem resposta
        self.assertEqual(por_id[1]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(por_id[2]["result"]["tools"]), 4)
        self.assertEqual(por_id[3]["result"]["structuredContent"]["lucro"], 38)
        self.assertTrue(por_id[4]["result"]["isError"])
        self.assertEqual(por_id[5]["error"]["code"], -32602)
        self.assertEqual(por_id[6]["error"]["code"], -32601)

    def test_campo_desconhecido_e_recusado(self):
        base = {"canal": {"percentual": 12}, "custo_produto": 52, "frete_vendedor": 18, "imposto_percentual": 6}
        pedidos = [
            ("preco_minimo", {**base, "margem_alvo": 30}),
            ("preco_minimo", {**base, "margem_percentual": 30}),
            ("calcular_margem", {**base, "preco_venda": 129.9, "frete": 18}),
            ("comparar_canais", {"preco_venda": 100, "canais": [{"percentual": 12, "taxa": 1}], "custo_produto": 50}),
            ("listar_canais", {"x": 1}),
        ]
        certo, *errados = self.conversar(
            [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": n, "arguments": a}}
             for i, (n, a) in enumerate(pedidos)]
        )
        self.assertEqual(certo["result"]["structuredContent"]["preco_minimo"], 134.62)
        for r, campo in zip(errados, ("margem_percentual", "frete", "taxa", "x")):
            with self.subTest(campo=campo):
                self.assertTrue(r["result"]["isError"])
                self.assertIn(f"'{campo}'", r["result"]["content"][0]["text"])
        self.assertIn("margem_alvo", errados[0]["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
