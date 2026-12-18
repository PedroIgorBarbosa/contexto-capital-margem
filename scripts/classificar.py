#!/usr/bin/env python3
"""Calcula margem e classifica produtos por papel de precificação.

Determinístico: mesma entrada, mesma saída. Sem dependência externa.
Entrada: CSV com uma linha por SKU. Saída: JSON ou CSV com margem de
contribuição, preço mínimo, preço de vitrine, CAC máximo, papel,
regra aplicada e evidências numéricas da classificação.
"""
import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

DEFAULT_CONFIG = {
    "kvi_min_comparisons": 3,
    "kvi_max_price_vs_market_pct": 0.05,
    "kvi_max_margin_pct": 0.25,
    "kvi_min_searches": 1000,
    "loss_leader_max_margin_pct": 0.15,
    "loss_leader_min_attach_rate": 0.25,
    "loss_leader_min_repurchase_rate": 0.15,
    "loss_leader_min_new_customer_share": 0.50,
    "basket_min_attach_rate": 0.30,
    "basket_min_margin_pct": 0.40,
    "repeat_min_rate_90d": 0.25,
    "repeat_max_cycle_days": 90,
    "trade_up_min_rate": 0.15,
    "core_min_margin_pct": 0.40,
    "halo_min_price_multiple_of_median": 2.5,
    "halo_min_effect_pct": 0.05,
    "bundle_min_ticket_lift_pct": 0.20,
}

# Padrões embutidos para o uso fácil: o empreendedor só manda a planilha
# da Shopify. São ponto de partida sensato, declarados na saída e no README,
# e qualquer um pode ser trocado por variável de ambiente CC_<CAMPO> ou
# pelo arquivo de complemento opcional.
DEFAULT_COMPLEMENT = {
    "packaging": 3, "freight_subsidy": 10, "gateway_pct": 0.04,
    "marketplace_pct": 0, "tax_pct": 0.08, "return_rate": 0.03,
    "return_cost": 30, "chargeback_pct": 0.01, "cac": 35,
    "upsell_adoption": 0.15, "upsell_contribution": 25,
    "repurchase_rate_90d": 0.15, "repurchase_contribution": 35,
    "margin_floor_pct": 0.25, "discount_reserve_pct": 0.10,
    "units_sold_period": 100, "attach_rate": 0.10, "searches_period": 300,
    "comparison_count": 1, "price_vs_market_pct": 0.08,
    "new_customer_share": 0.40, "repeat_cycle_days": 60,
    "trade_up_rate": 0.03, "is_bundle": 0, "bundle_anchor_price": 0,
    "ticket_lift_pct": 0, "halo_effect_pct": 0,
}

PLANILHA_COLUMNS = [
    "CC Papel", "CC Margem contribuicao R$", "CC Margem %",
    "CC Preco minimo R$", "CC Preco vitrine com reserva R$",
    "CC CAC maximo R$", "CC Resultado 90 dias R$", "CC Status da conta",
]


def complement_with_defaults(complement):
    import os
    merged = dict(DEFAULT_COMPLEMENT)
    for key in list(merged):
        env = os.environ.get("CC_" + key.upper())
        if env not in (None, ""):
            merged[key] = float(env)
    merged.update(complement.get("padrao", {}))
    return {"padrao": merged, "por_sku": complement.get("por_sku", {})}


def write_planilha(headers, raw_rows, mapped, results, output_path):
    """Devolve a mesma planilha da Shopify com os campos precificados.

    Colunas originais preservadas na mesma ordem, campos calculados
    acrescentados no fim. Linha de imagem extra fica com os campos
    novos em branco.
    """
    by_sku = {item["sku"]: item for item in results}
    fields = list(headers) + [c for c in PLANILHA_COLUMNS if c not in headers]
    from io import StringIO
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    mapped_index = 0
    for raw in raw_rows:
        row = dict(raw)
        sku = first(raw, "SKU", "Variant SKU")
        price = first(raw, "Price", "Variant Price")
        if sku or price:
            item = results[mapped_index] if mapped_index < len(results) else by_sku.get(sku)
            mapped_index += 1
            if item:
                missing = item["evidence"].get("missing", []) if isinstance(item.get("evidence"), dict) else []
                row.update({
                    "CC Papel": item["role"],
                    "CC Margem contribuicao R$": f"{item['contribution']:.2f}",
                    "CC Margem %": f"{item['margin_pct'] * 100:.1f}",
                    "CC Preco minimo R$": "" if item["min_price"] is None else f"{item['min_price']:.2f}",
                    "CC Preco vitrine com reserva R$": "" if item["shelf_price_with_discount_reserve"] is None else f"{item['shelf_price_with_discount_reserve']:.2f}",
                    "CC CAC maximo R$": f"{item['max_cac']:.2f}",
                    "CC Resultado 90 dias R$": f"{item['result_90d']:.2f}",
                    "CC Status da conta": ("falta dado: " + ", ".join(missing)) if missing else "ok, com padroes embutidos onde a Shopify nao entrega",
                })
        writer.writerow(row)
    Path(output_path).write_text(buffer.getvalue(), encoding="utf-8")


ESSENTIAL = ["sku", "price", "product_cost", "packaging", "freight_subsidy",
             "gateway_pct", "marketplace_pct", "tax_pct", "return_rate",
             "return_cost", "chargeback_pct"]


def num(row, key, default=None):
    raw = row.get(key)
    if raw is None or str(raw).strip() == "":
        return default
    text = str(raw).strip().replace("R$", "").strip()
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")
    if text.endswith("%"):
        return float(text[:-1]) / 100
    return float(text)


def truthy(row, key):
    return str(row.get(key, "")).strip().lower() in {"1", "true", "sim", "yes", "s"}


def calculate(row):
    price = num(row, "price", 0)
    gateway = num(row, "gateway_pct", 0) * price
    commission = num(row, "marketplace_pct", 0) * price
    tax = num(row, "tax_pct", 0) * price
    return_provision = num(row, "return_rate", 0) * num(row, "return_cost", 0)
    chargeback = num(row, "chargeback_pct", 0) * price
    variable_cost = (num(row, "product_cost", 0) + num(row, "packaging", 0)
                     + num(row, "freight_subsidy", 0) + gateway + commission
                     + tax + return_provision + chargeback)
    contribution = price - variable_cost
    margin_pct = contribution / price if price else 0
    cac = num(row, "cac", 0)
    upsell_expected = num(row, "upsell_adoption", 0) * num(row, "upsell_contribution", 0)
    repurchase_expected = num(row, "repurchase_rate_90d", 0) * num(row, "repurchase_contribution", 0)
    contribution_90d = contribution + upsell_expected + repurchase_expected
    floor = num(row, "margin_floor_pct", 0.25)
    reserve = num(row, "discount_reserve_pct", 0)
    pct_costs = (num(row, "gateway_pct", 0) + num(row, "marketplace_pct", 0)
                 + num(row, "tax_pct", 0) + num(row, "chargeback_pct", 0))
    fixed_per_order = (num(row, "product_cost", 0) + num(row, "packaging", 0)
                       + num(row, "freight_subsidy", 0) + return_provision)
    denominator = 1 - pct_costs - floor
    min_price = fixed_per_order / denominator if denominator > 0 else None
    shelf_price = min_price / (1 - reserve) if min_price is not None and reserve < 1 else None
    return {
        "variable_cost": round(variable_cost, 2),
        "contribution": round(contribution, 2),
        "margin_pct": round(margin_pct, 4),
        "first_order_after_cac": round(contribution - cac, 2),
        "upsell_expected": round(upsell_expected, 2),
        "repurchase_expected": round(repurchase_expected, 2),
        "contribution_90d": round(contribution_90d, 2),
        "result_90d": round(contribution_90d - cac, 2),
        "max_cac": round(contribution_90d, 2),
        "min_price": round(min_price, 2) if min_price is not None else None,
        "shelf_price_with_discount_reserve": round(shelf_price, 2) if shelf_price is not None else None,
    }


def classify(row, calc, catalog, cfg):
    missing = [key for key in ESSENTIAL if row.get(key) in (None, "")]
    if missing:
        return "unclassified", "dados_essenciais_ausentes", {"missing": missing}
    price = num(row, "price", 0)
    margin = calc["margin_pct"]
    attach = num(row, "attach_rate", 0)
    repurchase = num(row, "repurchase_rate_90d", 0)
    candidates = []

    anchor = num(row, "bundle_anchor_price", 0)
    lift = num(row, "ticket_lift_pct", 0)
    if truthy(row, "is_bundle") and anchor > price and lift >= cfg["bundle_min_ticket_lift_pct"]:
        candidates.append(("bundle", "pacote_com_ancora_real_e_elevacao_de_ticket",
                           {"anchor_price": anchor, "price": price, "ticket_lift_pct": lift}))

    median_price = catalog["median_price"]
    halo_effect = num(row, "halo_effect_pct", 0)
    if median_price and price >= cfg["halo_min_price_multiple_of_median"] * median_price \
            and halo_effect >= cfg["halo_min_effect_pct"]:
        candidates.append(("halo_premium", "preco_topo_com_efeito_medido_nos_vizinhos",
                           {"price_multiple_of_median": round(price / median_price, 2),
                            "halo_effect_pct": halo_effect}))

    new_share = num(row, "new_customer_share", 0)
    if margin <= cfg["loss_leader_max_margin_pct"] and new_share >= cfg["loss_leader_min_new_customer_share"] \
            and (attach >= cfg["loss_leader_min_attach_rate"] or repurchase >= cfg["loss_leader_min_repurchase_rate"]):
        candidates.append(("loss_leader", "margem_fina_trazendo_cliente_novo_com_anexacao_ou_recompra",
                           {"margin_pct": margin, "new_customer_share": new_share,
                            "attach_rate": attach, "repurchase_rate_90d": repurchase}))

    comparisons = num(row, "comparison_count", 0)
    searches = num(row, "searches_period", 0)
    vs_market = abs(num(row, "price_vs_market_pct", 1))
    if comparisons >= cfg["kvi_min_comparisons"] and searches >= cfg["kvi_min_searches"] \
            and vs_market <= cfg["kvi_max_price_vs_market_pct"] and margin <= cfg["kvi_max_margin_pct"]:
        candidates.append(("kvi", "item_comparado_e_pesquisado_com_preco_alinhado",
                           {"comparison_count": comparisons, "searches_period": searches,
                            "price_vs_market_pct": num(row, "price_vs_market_pct", 0), "margin_pct": margin}))

    units = num(row, "units_sold_period", 0)
    contribution_total = calc["contribution"] * units
    if margin >= cfg["core_min_margin_pct"] and contribution_total >= catalog["contribution_total_p75"] \
            and contribution_total > 0:
        candidates.append(("core_profit", "margem_saudavel_com_contribuicao_total_relevante",
                           {"margin_pct": margin, "units_sold_period": units,
                            "contribution_total": round(contribution_total, 2),
                            "catalog_p75": round(catalog["contribution_total_p75"], 2)}))


    cycle = num(row, "repeat_cycle_days", 9999)
    if repurchase >= cfg["repeat_min_rate_90d"] and cycle <= cfg["repeat_max_cycle_days"]:
        candidates.append(("repeat_driver", "recompra_em_ciclo_previsivel",
                           {"repurchase_rate_90d": repurchase, "repeat_cycle_days": cycle}))

    if attach >= cfg["basket_min_attach_rate"] and margin >= cfg["basket_min_margin_pct"]:
        candidates.append(("basket_builder", "anexacao_alta_com_margem",
                           {"attach_rate": attach, "margin_pct": margin}))

    trade_up = num(row, "trade_up_rate", 0)
    if trade_up >= cfg["trade_up_min_rate"]:
        candidates.append(("trade_up", "migracao_para_faixa_superior",
                           {"trade_up_rate": trade_up}))

    if not candidates:
        return "unclassified", "nenhuma_regra_de_papel_atendida", {
            "margin_pct": margin, "attach_rate": attach,
            "repurchase_rate_90d": repurchase, "units_sold_period": units}
    role, rule, evidence = candidates[0]
    evidence = dict(evidence)
    evidence["other_candidates"] = [c[0] for c in candidates[1:]]
    return role, rule, evidence


SHOPIFY_MARKERS = {"Title", "Variant Price", "Variant SKU", "Cost per item", "URL handle", "Handle"}


def is_shopify(headers):
    return "Title" in headers and bool(SHOPIFY_MARKERS.intersection(headers)) and (
        "Variant Price" in headers or "Price" in headers)


def first(row, *keys):
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip() != "":
            return str(value).strip()
    return ""


def map_shopify(rows, complement):
    """Mapeia o CSV exportado da Shopify para o formato interno.

    Título, variante, SKU, preço, preço de comparação, custo por item,
    estoque e peso vêm da exportação. O complemento traz o que a Shopify
    não entrega: imposto, taxas, frete, devolução, CAC, recompra, upsell
    e métricas de classificação, como padrão da loja e ajuste por SKU.
    Linhas de imagem extra, sem SKU e sem preço, são ignoradas.
    """
    defaults = complement.get("padrao", {})
    per_sku = complement.get("por_sku", {})
    mapped = []
    current_title = ""
    current_handle = ""
    for row in rows:
        handle = first(row, "URL handle", "Handle")
        title = first(row, "Title")
        if title:
            current_title = title
            current_handle = handle
        elif handle and handle != current_handle:
            current_title = ""
            current_handle = handle
        sku = first(row, "SKU", "Variant SKU")
        price = first(row, "Price", "Variant Price")
        if not sku and not price:
            continue
        options = [first(row, f"Option{i} value", f"Option{i} Value") for i in (1, 2, 3)]
        variant = " / ".join(o for o in options if o and o != "Default Title")
        name = current_title + (f" - {variant}" if variant else "")
        item = {
            "sku": sku or handle,
            "name": name,
            "handle": handle,
            "vendor": first(row, "Vendor"),
            "type": first(row, "Type", "Product Category"),
            "tags": first(row, "Tags"),
            "status": first(row, "Status", "Published"),
            "price": price,
            "compare_at_price": first(row, "Compare-at price", "Variant Compare At Price", "Variant Compare-at Price"),
            "product_cost": first(row, "Cost per item", "Variant Cost"),
            "inventory_qty": first(row, "Variant Inventory Qty", "Inventory quantity"),
            "weight_grams": first(row, "Weight value (grams)", "Variant Grams"),
        }
        merged = dict(defaults)
        merged.update(per_sku.get(item["sku"], {}))
        for key, value in merged.items():
            item.setdefault(key, value)
            if item.get(key) in (None, ""):
                item[key] = value
        mapped.append(item)
    return mapped


def process(rows, cfg):
    calcs = [calculate(row) for row in rows]
    prices = [num(row, "price", 0) for row in rows if num(row, "price", 0)]
    totals = sorted(calc["contribution"] * num(row, "units_sold_period", 0)
                    for row, calc in zip(rows, calcs))
    p75 = totals[int(0.75 * (len(totals) - 1))] if totals else 0
    catalog = {"median_price": statistics.median(prices) if prices else 0,
               "contribution_total_p75": p75}
    output = []
    for row, calc in zip(rows, calcs):
        role, rule, evidence = classify(row, calc, catalog, cfg)
        output.append({
            "sku": row.get("sku", ""), "name": row.get("name", ""),
            "role": role, "rule": rule, "evidence": evidence, **calc,
            "decision_hint": "descartar_ou_testar_com_prazo" if role == "unclassified" else "manter_ou_reposicionar_pela_metrica_do_papel",
        })
    return output


def main():
    parser = argparse.ArgumentParser(description="Margem e classificação determinística de produtos")
    parser.add_argument("input", help="CSV de produtos")
    parser.add_argument("--config", help="JSON com limiares das regras")
    parser.add_argument("--complemento", help="JSON com imposto, taxas, frete, devolução, CAC, recompra e upsell")
    parser.add_argument("--planilha", action="store_true", help="Devolve a mesma planilha da Shopify com os campos precificados")
    parser.add_argument("--formato-entrada", choices=["auto", "shopify", "generico"], default="auto")
    parser.add_argument("--format", choices=["json", "csv"], default="json")
    parser.add_argument("--output", help="Arquivo de saída. Sem ele, imprime na tela")
    args = parser.parse_args()
    cfg = dict(DEFAULT_CONFIG)
    if args.config:
        cfg.update(json.loads(Path(args.config).read_text(encoding="utf-8")))
    complement = {}
    if args.complemento:
        complement = json.loads(Path(args.complemento).read_text(encoding="utf-8"))
    with open(args.input, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        rows = list(reader)
    complement = complement_with_defaults(complement)
    raw_rows = rows
    if args.formato_entrada == "shopify" or (args.formato_entrada == "auto" and is_shopify(headers)):
        rows = map_shopify(rows, complement)
    elif complement:
        defaults = complement.get("padrao", {})
        per_sku = complement.get("por_sku", {})
        for row in rows:
            merged = dict(defaults); merged.update(per_sku.get(row.get("sku", ""), {}))
            for key, value in merged.items():
                if row.get(key) in (None, ""):
                    row[key] = value
    result = process(rows, cfg)
    if args.planilha:
        output = args.output
        if not output:
            source = Path(args.input)
            output = str(source.with_name(source.stem + "-precificados.csv"))
        write_planilha(headers, raw_rows, rows, result, output)
        missing = [item["sku"] for item in result
                   if isinstance(item.get("evidence"), dict) and item["evidence"].get("missing")]
        print(f"Planilha precificada: {output}")
        if missing:
            print("Falta custo ou dado essencial nestes SKUs, conta incompleta neles: " + ", ".join(missing))
        return 0
    if args.format == "json":
        text = json.dumps(result, ensure_ascii=False, indent=2)
    else:
        fields = [key for key in result[0] if key != "evidence"] + ["evidence"] if result else []
        from io import StringIO
        buffer = StringIO()
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        for item in result:
            flat = dict(item); flat["evidence"] = json.dumps(item["evidence"], ensure_ascii=False)
            writer.writerow(flat)
        text = buffer.getvalue()
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
