from app.engines.packaging_engine import (
    get_packaging_prompt_fragment,
    get_packaging_style_catalog,
    is_packaging_style_valid_for_category,
)
from app.engines.visual_intelligence import build_theme_prompt_fragment, get_theme_funnel_catalog


def test_packaging_style_catalog_has_real_options_and_keys():
    catalog = get_packaging_style_catalog()
    assert len(catalog) >= 5
    keys = {o["component_key"] for o in catalog}
    assert "kraft_tray_clear_lid" in keys
    assert "plated_no_packaging" in keys


def test_packaging_options_are_filtered_per_category_not_copy_pasted():
    """Explicit user instruction: the dropdown must depend on the product,
    not offer the exact same full list for every item type."""
    bowl_options = {o["component_key"] for o in get_packaging_style_catalog("bowls")}
    side_options = {o["component_key"] for o in get_packaging_style_catalog("sides")}
    dessert_options = {o["component_key"] for o in get_packaging_style_catalog("desserts")}

    assert bowl_options != side_options
    assert bowl_options != dessert_options
    # a round bowl presentation makes sense for a rice bowl, not for fries
    assert "clear_round_bowl" in bowl_options
    assert "clear_round_bowl" not in side_options
    # a paper wrap/cone makes sense for fries/nems, not for a rice bowl
    assert "kraft_paper_wrap" in side_options
    assert "kraft_paper_wrap" not in bowl_options


def test_is_packaging_style_valid_for_category():
    assert is_packaging_style_valid_for_category("clear_round_bowl", "bowls") is True
    assert is_packaging_style_valid_for_category("clear_round_bowl", "sides") is False
    assert is_packaging_style_valid_for_category("not_a_real_style", "bowls") is False


def test_packaging_prompt_fragment_lookup():
    fragment = get_packaging_prompt_fragment("kraft_tray_clear_lid")
    assert "kraft" in fragment.lower()
    assert get_packaging_prompt_fragment("not_a_real_key") == ""


def test_theme_funnel_catalog_has_all_five_steps():
    funnel = get_theme_funnel_catalog()
    assert set(funnel.keys()) == {"ambiance", "cadrage", "fond", "mise_en_scene", "lumiere"}
    for options in funnel.values():
        assert len(options) >= 3
        for o in options:
            assert "name" in o and "key" in o


def test_theme_prompt_fragment_only_includes_chosen_steps():
    fragment = build_theme_prompt_fragment({"ambiance": "neon_night"})
    assert "neon" in fragment.lower()
    # unset steps must not silently guess a default
    assert "top-down" not in fragment.lower()


def test_theme_prompt_fragment_combines_multiple_steps():
    fragment = build_theme_prompt_fragment({"ambiance": "studio_clean", "cadrage": "macro_close"})
    assert "studio" in fragment.lower()
    assert "macro" in fragment.lower()


def test_theme_prompt_fragment_ignores_unknown_keys():
    fragment = build_theme_prompt_fragment({"ambiance": "not_a_real_option"})
    assert fragment == ""
