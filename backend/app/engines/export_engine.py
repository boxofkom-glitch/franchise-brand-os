"""Export engine (brief sections 47-48). Builds the MASTER_PACK folder
structure and zips it, with standardized file naming
(<CODE>-<DOMAIN>-<ITEM>-V<NN>.<ext>). Export is BLOCKED if the QA report
has any blocking finding — brief section 46: "Si un élément critique
échoue: BLOCK EXPORT", enforced here in code, not left to a UI checkbox.

MVP note: brand/recipe/legal/operations documents are written as readable
.txt/.json content rather than laid-out PDFs. Swap in a real PDF renderer
behind `_write_text_doc` later — the folder structure and naming convention
this module produces will not need to change.
"""

import json
import os
import re
import shutil
import zipfile
from dataclasses import dataclass

from app.engines.qa_engine import QAReport

MASTER_PACK_FOLDERS = [
    "01_BRAND",
    "02_MENU",
    "03_RECIPES",
    "04_MARKETPLACE",
    "05_KIOSK",
    "06_PACKAGING",
    "07_LEGAL",
    "08_OPERATIONS",
    "09_FINANCE",
]


class ExportBlockedError(Exception):
    def __init__(self, findings: list[str]):
        self.findings = findings
        super().__init__("Export blocked by QA: " + "; ".join(findings))


@dataclass
class ExportResult:
    zip_path: str
    folder_path: str


def derive_brand_code(brand_name: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", brand_name)
    if len(words) >= 2:
        return "".join(w[0] for w in words[:3]).upper()
    return (brand_name[:2] or "BR").upper()


def _write_text_doc(path: str, title: str, body: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"{title}\n{'=' * len(title)}\n\n{body}\n")


def build_master_pack(
    output_dir: str,
    project_data: dict,
    qa_report: QAReport,
) -> ExportResult:
    """project_data is a plain-dict bundle assembled by the caller (router)
    from the DB: name, brand, menu (categories->items->recipe), packaging,
    legal_documents, procedures, financial_models, assets."""
    if not qa_report.passed:
        raise ExportBlockedError([f.message for f in qa_report.blocking_findings])

    code = derive_brand_code(project_data["name"])
    folder_path = os.path.join(output_dir, f"{code}_MASTER_PACK")
    if os.path.exists(folder_path):
        shutil.rmtree(folder_path)
    for sub in MASTER_PACK_FOLDERS:
        os.makedirs(os.path.join(folder_path, sub), exist_ok=True)

    brand = project_data.get("brand") or {}
    _write_text_doc(
        os.path.join(folder_path, "01_BRAND", f"{code}-BRAND-GUIDELINE-V01.txt"),
        f"{project_data['name']} — Brand Guideline",
        json.dumps(brand, indent=2, ensure_ascii=False),
    )

    menu_lines = []
    recipe_counter = 0
    for cat in project_data.get("menu", []):
        menu_lines.append(f"\n## {cat['category'].upper()}")
        for item in cat["items"]:
            recipe_counter += 1
            price = item.get("selling_price")
            menu_lines.append(f"- {item['name']} — {price} EUR — {item.get('description', '')}")
            recipe = item.get("recipe")
            if recipe:
                _write_text_doc(
                    os.path.join(
                        folder_path, "03_RECIPES", f"{code}-RECIPE-{recipe_counter:03d}-{_slug(item['name'])}-V01.txt"
                    ),
                    f"{item['name']} — Recipe Card",
                    f"Recipe cost: {recipe.get('recipe_cost')} EUR\n"
                    f"Food cost ratio: {recipe.get('food_cost_ratio')}\n"
                    f"Status: {recipe.get('food_cost_status')}\n"
                    f"Allergens: {', '.join(recipe.get('allergens', []))}\n\n"
                    f"Procedure:\n{recipe.get('procedure', '')}",
                )
    _write_text_doc(
        os.path.join(folder_path, "02_MENU", f"{code}-MENU-MASTER-V01.txt"),
        f"{project_data['name']} — Menu",
        "\n".join(menu_lines),
    )

    for asset in project_data.get("assets", []):
        src = asset.get("file_path")
        if src and os.path.exists(src):
            dest_dir = os.path.join(folder_path, "04_MARKETPLACE" if asset.get("channel") == "marketplace" else "05_KIOSK")
            ext = os.path.splitext(src)[1] or ".png"
            dest_name = f"{code}-{asset['asset_type'].upper()}-{asset['id'][:8]}-V{asset.get('version', 1):02d}{ext}"
            shutil.copyfile(src, os.path.join(dest_dir, dest_name))

    packaging_lines = [
        f"- {p['item_type']}: {p['material']} (~{p['cost_estimate']} EUR/order) — {p['recommendation_reason']}"
        for p in project_data.get("packaging", [])
    ]
    _write_text_doc(
        os.path.join(folder_path, "06_PACKAGING", f"{code}-PACKAGING-SPEC-V01.txt"),
        f"{project_data['name']} — Packaging",
        "\n".join(packaging_lines) or "No packaging recommendations generated yet.",
    )

    for doc in project_data.get("legal_documents", []):
        _write_text_doc(
            os.path.join(folder_path, "07_LEGAL", f"{code}-LEGAL-{doc['rule_code']}-V01.txt"),
            doc["title"],
            doc["content"] + f"\n\nSTATUS: {doc['status']}",
        )

    procedure_lines = []
    for proc in project_data.get("procedures", []):
        procedure_lines.append(f"\n## {proc['title']} ({proc['section']})")
        procedure_lines.extend(f"- {step}" for step in proc["steps"])
    _write_text_doc(
        os.path.join(folder_path, "08_OPERATIONS", f"{code}-OPERATIONS-MANUAL-V01.txt"),
        f"{project_data['name']} — Manuel Opératoire",
        "\n".join(procedure_lines) or "No procedures generated yet.",
    )

    finance = project_data.get("finance_scenarios") or {}
    _write_text_doc(
        os.path.join(folder_path, "09_FINANCE", f"{code}-FINANCE-SCENARIOS-V01.txt"),
        f"{project_data['name']} — Financial Scenarios",
        json.dumps(finance, indent=2, ensure_ascii=False),
    )

    zip_path = f"{folder_path}.zip"
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(folder_path):
            for file in files:
                full = os.path.join(root, file)
                zf.write(full, os.path.relpath(full, folder_path))

    return ExportResult(zip_path=zip_path, folder_path=folder_path)


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").upper()
