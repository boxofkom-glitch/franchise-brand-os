import pytest

from app.engines.finance_engine import FinanceAssumptions, build_scenarios, compute_monthly_projection


def make_assumptions(**overrides):
    base = dict(
        avg_ticket_eur=10.0,
        food_cost_ratio=0.28,
        packaging_cost_per_order_eur=0.5,
        daily_orders_base=100,
        days_open_per_month=26,
        marketplace_commission_rate=0.25,
        staff_cost_monthly_eur=9000.0,
        rent_monthly_eur=4500.0,
        energy_monthly_eur=900.0,
        marketing_pct_of_revenue=0.03,
        bank_fees_pct_of_revenue=0.01,
        other_charges_monthly_eur=600.0,
        months=12,
    )
    base.update(overrides)
    return FinanceAssumptions(**base)


def test_month_1_revenue_matches_orders_times_ticket_with_no_growth_yet():
    assumptions = make_assumptions()
    projections = compute_monthly_projection(assumptions, orders_multiplier=1.0, growth_rate=0.0)
    month1 = projections[0]
    expected_revenue = 100 * 26 * 10.0
    assert month1.revenue == pytest.approx(expected_revenue, abs=0.5)


def test_ebitda_formula_is_gross_margin_minus_opex():
    assumptions = make_assumptions()
    projections = compute_monthly_projection(assumptions, orders_multiplier=1.0, growth_rate=0.0)
    m = projections[0]
    recomputed_gross_margin = round(m.revenue - m.food_cost - m.packaging_cost - m.commissions, 2)
    assert m.gross_margin == pytest.approx(recomputed_gross_margin, abs=0.01)
    recomputed_ebitda = round(m.gross_margin - m.opex, 2)
    assert m.ebitda == pytest.approx(recomputed_ebitda, abs=0.01)


def test_growth_increases_later_months_revenue():
    assumptions = make_assumptions(months=12)
    projections = compute_monthly_projection(assumptions, orders_multiplier=1.0, growth_rate=0.12)
    assert projections[-1].revenue > projections[0].revenue


def test_three_mandated_scenarios_exist_and_are_labeled_as_hypotheses():
    assumptions = make_assumptions()
    scenarios = build_scenarios(assumptions)
    assert set(scenarios.keys()) == {"conservative", "base", "ambitious"}
    for name, result in scenarios.items():
        assert "hypothesis" in result["assumption_label"]
        assert len(result["monthly"]) == 12


def test_ambitious_scenario_outperforms_conservative():
    assumptions = make_assumptions()
    scenarios = build_scenarios(assumptions)
    assert scenarios["ambitious"]["year_revenue"] > scenarios["conservative"]["year_revenue"]


def test_invalid_food_cost_ratio_rejected():
    assumptions = make_assumptions(food_cost_ratio=1.5)
    with pytest.raises(ValueError):
        compute_monthly_projection(assumptions)


def test_invalid_ticket_price_rejected():
    assumptions = make_assumptions(avg_ticket_eur=0)
    with pytest.raises(ValueError):
        compute_monthly_projection(assumptions)
