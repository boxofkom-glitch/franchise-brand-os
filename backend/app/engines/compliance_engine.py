"""Compliance engine (brief section 38). A versioned rules table drives
which legal documents/affichages apply to a given project — never an LLM
guess. Every generated document is created with status="generated" and
MUST pass through human_review before "approved"; this module never claims
to be a legal validation.

Only a starter French rule set ships in the MVP (the concept's home
market). Extending to other countries is adding rows, not code changes.
"""

from dataclasses import dataclass


@dataclass
class LegalRuleSeed:
    country: str
    rule_code: str
    description: str
    applicability: dict  # e.g. {"always": True} or {"sells_meat": True}
    source: str
    effective_date: str
    version: str = "1.0"


DEFAULT_FR_RULES: list[LegalRuleSeed] = [
    LegalRuleSeed(
        country="FR",
        rule_code="FR-PRICE-DISPLAY",
        description="Affichage des prix TTC, visible depuis l'extérieur et sur tout support de vente "
        "(carte, marketplace, borne) — Code de la consommation art. L112-1.",
        applicability={"always": True},
        source="Code de la consommation art. L112-1",
        effective_date="2024-01-01",
    ),
    LegalRuleSeed(
        country="FR",
        rule_code="FR-ALLERGEN-DISPLAY",
        description="Information sur les 14 allergènes majeurs pour chaque plat, écrite ou disponible sur demande "
        "— Règlement UE 1169/2011 (INCO), transposé en droit français.",
        applicability={"always": True},
        source="Règlement UE 1169/2011",
        effective_date="2015-01-01",
    ),
    LegalRuleSeed(
        country="FR",
        rule_code="FR-MEAT-ORIGIN",
        description="Indication de l'origine des viandes bovine, porcine, ovine et de volaille servies, "
        "sur la carte ou par affichage — Décret n°2022-65.",
        applicability={"sells_meat": True},
        source="Décret n°2022-65 relatif à l'indication de l'origine des viandes",
        effective_date="2022-03-01",
    ),
    LegalRuleSeed(
        country="FR",
        rule_code="FR-HYGIENE-DISPLAY",
        description="Affichage du dernier contrôle sanitaire (Alim'confiance) si disponible, et respect du "
        "Paquet Hygiène (HACCP) en cuisine.",
        applicability={"always": True},
        source="Paquet Hygiène (CE) n°852/2004",
        effective_date="2006-01-01",
    ),
    LegalRuleSeed(
        country="FR",
        rule_code="FR-ALCOHOL-LICENSE",
        description="Licence de débit de boissons requise et affichage de l'interdiction de vente d'alcool "
        "aux mineurs si des boissons alcoolisées sont vendues.",
        applicability={"sells_alcohol": True},
        source="Code de la santé publique art. L3342-1",
        effective_date="2009-07-01",
    ),
    LegalRuleSeed(
        country="FR",
        rule_code="FR-DELIVERY-MARKETPLACE-TERMS",
        description="Conformité aux CGU des plateformes de livraison utilisées (Uber Eats, Deliveroo, Just Eat) "
        "pour la présentation produit, les allergènes et les prix affichés en ligne.",
        applicability={"delivery": True},
        source="CGU plateformes (contractuel, non réglementaire)",
        effective_date="2024-01-01",
    ),
]


def rule_applies(rule_applicability: dict, context: dict) -> bool:
    if rule_applicability.get("always"):
        return True
    for key, required in rule_applicability.items():
        if key == "always":
            continue
        if context.get(key) != required:
            return False
    return bool(rule_applicability)


def determine_applicable_rules(rules: list[dict], context: dict) -> list[dict]:
    """rules: list of dicts with at least rule_code/description/applicability.
    context: e.g. {"sells_meat": True, "sells_alcohol": False, "delivery": True}
    """
    return [r for r in rules if rule_applies(r["applicability"], context)]


def generate_legal_document_stub(rule: dict) -> dict:
    return {
        "rule_code": rule["rule_code"],
        "title": rule["rule_code"].replace("-", " ").title(),
        "content": (
            f"{rule['description']}\n\nSource: {rule.get('source', 'n/a')}.\n\n"
            "STATUT: document généré automatiquement — ne constitue PAS une validation juridique. "
            "Doit être relu et validé par un humain (juriste/expert-comptable/consultant réglementation "
            "restauration) avant toute exploitation commerciale."
        ),
        "status": "generated",
    }
