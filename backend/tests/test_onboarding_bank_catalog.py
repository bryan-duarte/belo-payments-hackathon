import pytest
from pydantic import ValidationError

from contracts.onboarding import MAX_CHOSEN_BANKS, BankSelectAnswer, BankSelectForm
from modules.onboarding import bank_catalog
from modules.onboarding.steps import _bank_form


def _values(code: str) -> dict[str, str]:
    country = next(c for c in bank_catalog.BANK_COUNTRIES if c.code == code)
    return {choice.label: choice.value for choice in (*country.banks, *country.digital)}


def test_chile_comes_first_and_the_rest_are_alphabetical() -> None:
    names = [country.name for country in bank_catalog.BANK_COUNTRIES]
    assert names[0] == "Chile"
    assert names[1:] == sorted(names[1:])


def test_covers_latin_america_usa_and_canada() -> None:
    codes = {country.code for country in bank_catalog.BANK_COUNTRIES}
    assert {"CL", "AR", "BR", "CO", "MX", "PE", "UY", "US", "CA"} <= codes


def test_every_stored_value_is_unique() -> None:
    values = bank_catalog.all_bank_values()
    assert len(values) == len(set(values))


def test_chilean_names_stay_plain_so_parsers_still_match() -> None:
    chile = _values("CL")
    for name in ("BCI", "Banco Falabella", "Santander", "Itaú", "Scotiabank"):
        assert chile[name] == name


def test_shared_names_carry_their_country_outside_chile() -> None:
    assert _values("MX")["Santander"] == "Santander México"
    assert _values("CO")["BBVA"] == "BBVA Colombia"
    assert _values("US")["Chase"] == "Chase"


def test_bank_form_offers_countries_with_chile_preselected() -> None:
    form = _bank_form()
    assert isinstance(form, BankSelectForm)
    assert form.default_countries == ["CL"]
    assert form.max_banks == MAX_CHOSEN_BANKS == 10
    assert form.allow_other
    assert "Santander México" in form.options


def test_form_stored_before_countries_existed_still_loads() -> None:
    form = BankSelectForm.model_validate(
        {"kind": "bank_select", "options": ["BCI"], "allow_other": True, "allow_upload": True}
    )
    assert form.countries == []


def test_answer_accepts_up_to_ten_banks() -> None:
    names = [f"Banco {index}" for index in range(MAX_CHOSEN_BANKS)]
    assert BankSelectAnswer(kind="bank_select", banks=names).banks == names
    with pytest.raises(ValidationError):
        BankSelectAnswer(kind="bank_select", banks=[*names, "Uno más"])
