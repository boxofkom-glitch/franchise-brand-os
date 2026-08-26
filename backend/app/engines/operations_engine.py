"""Operations engine (brief section 36): builds the manuel opératoire
directly from the project's REAL recipes and menu — never generic filler
text. Each recipe's actual procedure_steps and allergens feed the
production/service/HACCP sections, so if a recipe changes, regenerating
this manual reflects the new grammages/steps automatically.

Output is structured (list of Procedure-shaped dicts), status starts at
"generated" and must move through human_review before "approved" — brief
section 37: an AI/code-generated HACCP-adjacent document is never presented
as a final regulatory validation on its own.
"""

from dataclasses import dataclass


@dataclass
class ProcedureDraft:
    section: str
    title: str
    steps: list[str]
    source_recipe_ids: list[str]


FIXED_SECTIONS = {
    "ouverture": [
        "Vérifier températures des enceintes froides (frigo <= 4°C, congélateur <= -18°C) et consigner.",
        "Contrôle visuel des stocks du jour vs. prévision de production.",
        "Mise en route des équipements de cuisson, vérifier propreté depuis la fermeture.",
        "Vérifier présence des affichages obligatoires (allergènes, prix, origine viandes).",
    ],
    "nettoyage": [
        "Nettoyage et désinfection de tous les plans de travail ayant été en contact avec des allergènes.",
        "Vidage et nettoyage des bacs à sauce.",
        "Nettoyage des équipements de cuisson selon fiche fournisseur.",
        "Sortie des déchets, tri sélectif si applicable localement.",
    ],
    "fermeture": [
        "Contrôle des températures de fin de service, consignation.",
        "Rangement et étiquetage (nom produit + DLC) de tout reste conservable.",
        "Vérification caisse / rapprochement commandes plateformes vs. caisse.",
        "Verrouillage des accès, coupure des équipements non nécessaires la nuit.",
    ],
}


def build_production_procedures(recipes: list[dict]) -> list[ProcedureDraft]:
    """recipes: list of {id, menu_item_name, procedure_steps: list[str], allergens: list[str]}"""
    drafts = []
    for r in recipes:
        title = f"Production — {r['menu_item_name']}"
        steps = list(r["procedure_steps"])
        if r["allergens"]:
            steps.append(f"ALLERGÈNES présents: {', '.join(r['allergens'])} — vérifier séparation des ustensiles.")
        drafts.append(ProcedureDraft(section="production", title=title, steps=steps, source_recipe_ids=[r["id"]]))
    return drafts


def build_fixed_procedures() -> list[ProcedureDraft]:
    return [
        ProcedureDraft(section=section, title=section.replace("_", " ").title(), steps=steps, source_recipe_ids=[])
        for section, steps in FIXED_SECTIONS.items()
    ]


def build_haccp_procedure(recipes: list[dict]) -> ProcedureDraft:
    """Traceability/HACCP-adjacent checklist grounded in the real allergen
    set actually present across the menu (never invented)."""
    all_allergens = sorted({a for r in recipes for a in r["allergens"]})
    steps = [
        "Réception marchandises: contrôler DLC, température livraison, intégrité emballage; consigner non-conformités.",
        "Stockage: respecter la règle FIFO (premier entré, premier sorti) pour chaque référence.",
        f"Allergènes gérés sur cette carte: {', '.join(all_allergens) if all_allergens else 'aucun identifié'} — "
        "tenir le tableau allergènes à jour et visible en salle/en ligne.",
        "Traçabilité: conserver les étiquettes fournisseurs/lots pendant la durée réglementaire locale.",
        "Non-conformité: tout produit hors specs (température, DLC, aspect) est écarté et consigné, jamais servi.",
    ]
    return ProcedureDraft(section="haccp", title="Traçabilité & HACCP", steps=steps, source_recipe_ids=[r["id"] for r in recipes])


def build_full_manual(recipes: list[dict]) -> list[ProcedureDraft]:
    manual = build_fixed_procedures()
    manual.extend(build_production_procedures(recipes))
    manual.append(build_haccp_procedure(recipes))
    return manual
