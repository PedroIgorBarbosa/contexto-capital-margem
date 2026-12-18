import csv
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from classificar import DEFAULT_CONFIG, process  # noqa: E402

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "produtos.csv"


class TestArtigo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(EXAMPLE, newline="", encoding="utf-8") as handle:
            cls.rows = list(csv.DictReader(handle))
        cls.result = {item["sku"]: item for item in process(cls.rows, dict(DEFAULT_CONFIG))}

    def test_valores_do_artigo(self):
        item = self.result["EXEMPLO-ARTIGO"]
        self.assertEqual(item["contribution"], 48.70)
        self.assertEqual(item["max_cac"], 64.06)
        self.assertEqual(item["min_price"], 89.34)
        self.assertEqual(item["shelf_price_with_discount_reserve"], 99.27)

    def test_papeis_do_exemplo(self):
        expected = {
            "KVI-001": "kvi",
            "CHAMARIZ-001": "loss_leader",
            "CESTA-001": "basket_builder",
            "RECOMPRA-001": "repeat_driver",
            "SUBIDA-001": "trade_up",
            "LUCRO-001": "core_profit",
            "HALO-001": "halo_premium",
            "BUNDLE-001": "bundle",
            "ZUMBI-001": "unclassified",
        }
        for sku, role in expected.items():
            self.assertEqual(self.result[sku]["role"], role, sku)

    def test_determinismo(self):
        again = process(self.rows, dict(DEFAULT_CONFIG))
        self.assertEqual(again, list(self.result.values()))


if __name__ == "__main__":
    unittest.main()


class TestShopify(unittest.TestCase):
    def test_csv_shopify_com_complemento(self):
        import json
        from classificar import is_shopify, map_shopify
        base = Path(__file__).resolve().parents[1] / "examples"
        with open(base / "shopify-produtos.csv", newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            headers = reader.fieldnames
            rows = list(reader)
        self.assertTrue(is_shopify(headers))
        complement = json.loads((base / "complemento.json").read_text(encoding="utf-8"))
        mapped = map_shopify(rows, complement)
        # Linha de imagem extra ignorada, título carregado para a variante seguinte
        self.assertEqual(len(mapped), 7)
        cafe = [r for r in mapped if r["sku"] == "RECOMPRA-500"][0]
        self.assertEqual(cafe["name"], "Café especial - 500g")
        result = {item["sku"]: item for item in process(mapped, dict(DEFAULT_CONFIG))}
        self.assertEqual(result["EXEMPLO-ARTIGO"]["contribution"], 48.70)
        self.assertEqual(result["EXEMPLO-ARTIGO"]["max_cac"], 64.06)
        self.assertEqual(result["KVI-001"]["role"], "kvi")
        self.assertEqual(result["CHAMARIZ-001"]["role"], "loss_leader")


class TestPlanilha(unittest.TestCase):
    def test_mesma_planilha_precificada(self):
        import json, tempfile
        from classificar import complement_with_defaults, map_shopify, write_planilha
        base = Path(__file__).resolve().parents[1] / "examples"
        with open(base / "shopify-produtos.csv", newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle); headers = reader.fieldnames; raw = list(reader)
        complement = complement_with_defaults(json.loads((base / "complemento.json").read_text(encoding="utf-8")))
        mapped = map_shopify(raw, complement)
        results = process(mapped, dict(DEFAULT_CONFIG))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "produtos-precificados.csv"
            write_planilha(headers, raw, mapped, results, out)
            with open(out, newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle); fields = reader.fieldnames; rows = list(reader)
        self.assertEqual(fields[:len(headers)], headers)
        self.assertIn("CC Papel", fields)
        first = rows[0]
        self.assertEqual(first["CC Margem contribuicao R$"], "48.70")
        self.assertEqual(first["CC Preco minimo R$"], "89.34")
        self.assertEqual(first["CC CAC maximo R$"], "64.06")
        image_row = [r for r in rows if not r.get("SKU")][0]
        self.assertEqual(image_row["CC Papel"], "")


class TestSkill(unittest.TestCase):
    def test_comandos_da_skill(self):
        base = Path(__file__).resolve().parents[1]
        skill = (base / "skill" / "SKILL.md").read_text(encoding="utf-8")
        for command in ["/descagar a margem", "$descagar a margem",
                        "/arquitetar produtos", "$arquitetar produtos",
                        "@arquitetar produtos", "./precificar.sh"]:
            self.assertIn(command, skill)
        self.assertTrue((base / "skill" / "commands" / "descagar-a-margem.md").exists())
        self.assertTrue((base / "skill" / "commands" / "arquitetar-produtos.md").exists())
        self.assertTrue((base / "precificar.sh").exists())
