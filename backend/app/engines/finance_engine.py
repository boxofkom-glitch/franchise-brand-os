"""Finance engine (brief section 39). Deterministic — no LLM ever touches
these numbers. Every assumption is tagged so the caller can tell what came
from the project's real computed data (food_cost_ratio from cost_engine,
packaging_cost from packaging_engine) vs. a market assumption the operator
must confirm (rent, staff cost, commission rate...) — brief section 39:
"never present a hypothesis as real data".
"""

from dataclasses import asdict, dataclass, field

SCENARIO_MULTIPLIERS = {
    "conservative": {"orders_multiplier": 0.8, "growth_rate": 0.06},
    "base": {"orders_multiplier": 1.0, "growth_rate": 0.12},
    "ambitious": {"orders_multiplier": 1.25, "growth_rate": 0.18},
}


@dataclass
class FinanceAssumptions:
    # Derived from the project's real recipe/menu data — not guesses.
    avg_ticket_eur: float
    food_cost_ratio: float  # from cost_engine, project's actual average
    packaging_cost_per_order_eur: float  # from packaging_engine

    # Market assumptions the operator must confirm/edit — flagged as such.
    daily_orders_base: int = 80
    days_open_per_month: int = 26
    marketplace_commission_rate: float = 0.25
    staff_cost_monthly_eur: float = 9000.0
    rent_monthly_eur: float = 4500.0
    energy_monthly_eur: float = 900.0
    marketing_pct_of_revenue: float = 0.03
    bank_fees_pct_of_revenue: float = 0.01
    other_charges_monthly_eur: float = 600.0
    months: int = 12


@dataclass
class MonthlyProjection:
    month: int
    revenue: float
    food_cost: float
    packaging_cost: float
    commissions: float
    gross_margin: float
    opex: float
    ebitda: float
    ebitda_margin: float


def compute_monthly_projection(
    assumptions: FinanceAssumptions, orders_multiplier: float = 1.0, growth_rate: float = 0.12
) -> list[MonthlyProjection]:
    if assumptions.avg_ticket_eur <= 0:
        raise ValueError("avg_ticket_eur must be > 0")
    if not 0 <= assumptions.food_cost_ratio <= 1:
        raise ValueError("food_cost_ratio must be between 0 and 1")

    base_orders = assumptions.daily_orders_base * orders_multiplier
    projections: list[MonthlyProjection] = []

    for m in range(1, assumptions.months + 1):
        growth_factor = (1 + growth_rate) ** ((m - 1) / 12)  # smooth monthly compounding toward an annual rate
        monthly_orders = base_orders * assumptions.days_open_per_month * growth_factor
        revenue = round(monthly_orders * assumptions.avg_ticket_eur, 2)

        food_cost = round(revenue * assumptions.food_cost_ratio, 2)
        packaging_cost = round(monthly_orders * assumptions.packaging_cost_per_order_eur, 2)
        commissions = round(revenue * assumptions.marketplace_commission_rate, 2)
        gross_margin = round(revenue - food_cost - packaging_cost - commissions, 2)

        marketing = round(revenue * assumptions.marketing_pct_of_revenue, 2)
        bank_fees = round(revenue * assumptions.bank_fees_pct_of_revenue, 2)
        opex = round(
            assumptions.staff_cost_monthly_eur
            + assumptions.rent_monthly_eur
            + assumptions.energy_monthly_eur
            + marketing
            + bank_fees
            + assumptions.other_charges_monthly_eur,
            2,
        )
        ebitda = round(gross_margin - opex, 2)
        ebitda_margin = round(ebitda / revenue, 4) if revenue else 0.0

        projections.append(
            MonthlyProjection(
                month=m,
                revenue=revenue,
                food_cost=food_cost,
                packaging_cost=packaging_cost,
                commissions=commissions,
                gross_margin=gross_margin,
                opex=opex,
                ebitda=ebitda,
                ebitda_margin=ebitda_margin,
            )
        )
    return projections


def build_scenarios(assumptions: FinanceAssumptions) -> dict[str, dict]:
    """Returns the 3 mandated scenarios (brief section 39), each explicitly
    labeled with its multiplier/growth-rate assumption so nobody mistakes
    'ambitious' for a forecast rather than a hypothesis."""
    results = {}
    for name, mult in SCENARIO_MULTIPLIERS.items():
        projections = compute_monthly_projection(
            assumptions, orders_multiplier=mult["orders_multiplier"], growth_rate=mult["growth_rate"]
        )
        year_revenue = round(sum(p.revenue for p in projections), 2)
        year_ebitda = round(sum(p.ebitda for p in projections), 2)
        results[name] = {
            "assumption_label": f"orders x{mult['orders_multiplier']}, {int(mult['growth_rate'] * 100)}% annual growth — hypothesis, not a forecast guarantee",
            "monthly": [asdict(p) for p in projections],
            "year_revenue": year_revenue,
            "year_ebitda": year_ebitda,
            "year_ebitda_margin": round(year_ebitda / year_revenue, 4) if year_revenue else 0.0,
        }
    return results
