from app.engines.menu_engine import get_universal_catalogs, mutualisation_score, urban_crousty_bowl_specs


def test_urban_crousty_bowls_has_expected_count():
    specs = urban_crousty_bowl_specs()
    assert len(specs) == 6
    assert all(s.category == "bowls" for s in specs)


def test_urban_crousty_bowls_use_real_crispy_protein_formats_never_beef():
    """Regression guard: real 'riz crousty' is always a breaded/fried
    protein FORMAT (tenders, nuggets, cordon bleu, fish pané...) — never
    beef (confirmed against Tasty Crousty's own recipe and Crousty Game's
    actual build-your-own menu)."""
    specs = urban_crousty_bowl_specs()
    proteins = {s.name: s.components["proteins"] for s in specs}
    assert proteins["Crispy Veggie"] == "tofu"
    non_veggie = {name: p for name, p in proteins.items() if name != "Crispy Veggie"}
    real_crispy_formats = {"tenders", "nuggets", "cordon_bleu", "fish_pane"}
    assert all(p in real_crispy_formats for p in non_veggie.values()), non_veggie
    assert "beef" not in non_veggie.values()


def test_bowls_are_highly_mutualised():
    specs = urban_crousty_bowl_specs()
    score = mutualisation_score(specs)
    # 6 bowls x 5 slots = 30 slots filled; component library only has a
    # handful of options per slot, so unique/total should stay well under 1.
    assert 0 < score < 0.7


def test_universal_catalogs_cover_sides_drinks_and_desserts_with_real_brands():
    catalogs = get_universal_catalogs()
    assert len(catalogs["sides"]) >= 8
    assert len(catalogs["drinks"]) >= 8
    assert len(catalogs["desserts"]) >= 5
    drink_keys = {o["component_key"] for o in catalogs["drinks"]}
    assert "coca_cola_33cl" in drink_keys
    assert "schweppes_agrum_33cl" in drink_keys
