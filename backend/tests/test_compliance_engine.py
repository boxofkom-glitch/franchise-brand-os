from app.engines.compliance_engine import DEFAULT_FR_RULES, determine_applicable_rules, generate_legal_document_stub, rule_applies


def test_always_rules_apply_regardless_of_context():
    assert rule_applies({"always": True}, {}) is True


def test_conditional_rule_only_applies_when_context_matches():
    assert rule_applies({"sells_meat": True}, {"sells_meat": True}) is True
    assert rule_applies({"sells_meat": True}, {"sells_meat": False}) is False
    assert rule_applies({"sells_meat": True}, {}) is False


def test_default_fr_rules_include_price_allergen_and_meat_origin():
    codes = {r.rule_code for r in DEFAULT_FR_RULES}
    assert "FR-PRICE-DISPLAY" in codes
    assert "FR-ALLERGEN-DISPLAY" in codes
    assert "FR-MEAT-ORIGIN" in codes


def test_determine_applicable_rules_filters_by_context():
    rules = [
        {"rule_code": "ALWAYS", "description": "x", "applicability": {"always": True}},
        {"rule_code": "MEAT", "description": "x", "applicability": {"sells_meat": True}},
        {"rule_code": "ALCOHOL", "description": "x", "applicability": {"sells_alcohol": True}},
    ]
    applicable = determine_applicable_rules(rules, {"sells_meat": True, "sells_alcohol": False})
    codes = {r["rule_code"] for r in applicable}
    assert codes == {"ALWAYS", "MEAT"}


def test_generated_legal_document_is_never_presented_as_final_validation():
    stub = generate_legal_document_stub(
        {"rule_code": "FR-PRICE-DISPLAY", "description": "desc", "source": "src"}
    )
    assert stub["status"] == "generated"
    assert "ne constitue PAS une validation juridique" in stub["content"]
