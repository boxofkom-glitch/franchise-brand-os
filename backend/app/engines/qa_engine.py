"""QA engine (brief section 46). Runs a battery of deterministic checks
before export. Any BLOCKING failure must prevent export — this is the last
line of defense, especially for food cost, which cost_engine already
enforces per-recipe but this module re-verifies at the whole-project level
so nothing can slip through (e.g. a recipe edited directly in the DB).
"""

from dataclasses import dataclass, field


@dataclass
class QAFinding:
    check: str
    severity: str  # "blocking" | "warning"
    message: str


@dataclass
class QAReport:
    passed: bool
    findings: list[QAFinding] = field(default_factory=list)

    @property
    def blocking_findings(self) -> list[QAFinding]:
        return [f for f in self.findings if f.severity == "blocking"]


def check_menu_qa(menu_items: list[dict]) -> list[QAFinding]:
    findings = []
    for item in menu_items:
        if item.get("recipe") is None:
            findings.append(QAFinding("menu_qa", "blocking", f"'{item['name']}' has no recipe."))
        if item.get("selling_price", 0) <= 0:
            findings.append(QAFinding("menu_qa", "blocking", f"'{item['name']}' has no valid selling price."))
    if not menu_items:
        findings.append(QAFinding("menu_qa", "blocking", "Menu is empty."))
    return findings


def check_food_cost_qa(recipes: list[dict]) -> list[QAFinding]:
    """recipes: list of {menu_item_name, food_cost_status, food_cost_ratio}.
    Whole-project re-verification of the cost_engine gate — brief section 46:
    'Chaque SKU doit être <= 30%.'"""
    findings = []
    for r in recipes:
        if r["food_cost_status"] == "REJECT":
            findings.append(
                QAFinding(
                    "food_cost_qa",
                    "blocking",
                    f"'{r['menu_item_name']}' food cost is {round(r['food_cost_ratio'] * 100, 1)}% (> 30% ceiling).",
                )
            )
        elif r["food_cost_status"] == "UNCOMPUTED":
            findings.append(QAFinding("food_cost_qa", "blocking", f"'{r['menu_item_name']}' food cost was never computed."))
    return findings


def check_recipe_qa(recipes: list[dict]) -> list[QAFinding]:
    """recipes: list of {menu_item_name, ingredient_count, missing_prices}."""
    findings = []
    for r in recipes:
        if r["ingredient_count"] == 0:
            findings.append(QAFinding("recipe_qa", "blocking", f"'{r['menu_item_name']}' has no ingredients."))
        if r.get("missing_prices"):
            findings.append(
                QAFinding(
                    "recipe_qa",
                    "warning",
                    f"'{r['menu_item_name']}' has ingredients with missing prices: {', '.join(r['missing_prices'])}.",
                )
            )
    return findings


def check_brand_qa(brand: dict | None) -> list[QAFinding]:
    if brand is None:
        return [QAFinding("brand_qa", "blocking", "No brand guideline generated yet.")]
    findings = []
    if not brand.get("logo_concept"):
        findings.append(QAFinding("brand_qa", "blocking", "Brand has no logo concept."))
    if not brand.get("guidelines"):
        findings.append(QAFinding("brand_qa", "blocking", "Brand has no guidelines."))
    return findings


def check_legal_qa(applicable_rule_codes: list[str], existing_document_rule_codes: list[str]) -> list[QAFinding]:
    findings = []
    missing = set(applicable_rule_codes) - set(existing_document_rule_codes)
    for code in sorted(missing):
        findings.append(QAFinding("legal_qa", "blocking", f"Applicable legal rule '{code}' has no generated document."))
    return findings


def check_visual_qa(assets: list[dict]) -> list[QAFinding]:
    findings = []
    for a in assets:
        if a.get("status") == "rejected":
            findings.append(QAFinding("visual_qa", "warning", f"Asset {a.get('id')} is marked rejected and needs regeneration."))
        if not a.get("file_path"):
            findings.append(QAFinding("visual_qa", "blocking", f"Asset {a.get('id')} has no file."))
    return findings


def run_qa(
    menu_items: list[dict],
    recipes: list[dict],
    brand: dict | None,
    applicable_rule_codes: list[str],
    existing_document_rule_codes: list[str],
    assets: list[dict],
) -> QAReport:
    findings: list[QAFinding] = []
    findings += check_menu_qa(menu_items)
    findings += check_food_cost_qa(recipes)
    findings += check_recipe_qa(recipes)
    findings += check_brand_qa(brand)
    findings += check_legal_qa(applicable_rule_codes, existing_document_rule_codes)
    findings += check_visual_qa(assets)

    report = QAReport(passed=len([f for f in findings if f.severity == "blocking"]) == 0, findings=findings)
    return report
