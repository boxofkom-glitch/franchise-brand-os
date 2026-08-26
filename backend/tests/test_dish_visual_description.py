from app.engines.recipe_engine import build_dish_visual_description


def test_bowl_description_mentions_every_real_component():
    lines = [
        {"slot": "bases", "ingredient_name": "rice"},
        {"slot": "proteins", "ingredient_name": "tenders"},
        {"slot": "sauces", "ingredient_name": "boursin"},
        {"slot": "crunch", "ingredient_name": "crispy_onion"},
        {"slot": "toppings", "ingredient_name": "persil"},
    ]
    desc = build_dish_visual_description(lines)
    assert "rice bowl" in desc.lower()
    assert "steamed white rice" in desc
    assert "breaded crispy chicken tenders" in desc
    assert "boursin" in desc.lower()
    assert "crispy fried onion" in desc
    assert "parsley" in desc


def test_bowl_description_never_mentions_beef_or_invents_components():
    lines = [{"slot": "bases", "ingredient_name": "rice"}, {"slot": "proteins", "ingredient_name": "fish_pane"}]
    desc = build_dish_visual_description(lines)
    assert "beef" not in desc.lower()
    assert "fish" in desc.lower()


def test_unit_item_description_is_simple_serving_not_a_bowl():
    lines = [{"slot": "unit_item", "ingredient_name": "mozza_sticks_x4"}]
    desc = build_dish_visual_description(lines)
    assert "rice bowl" not in desc.lower()
    assert "mozza" in desc.lower()
