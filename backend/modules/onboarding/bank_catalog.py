"""Banks and card issuers people in Latin America, the USA and Canada are likely to hold.

Curated in November 2026 from each regulator's register and recent news (for example Tenpo's
Chilean bank license in January 2026, Davivienda absorbing Scotiabank Colpatria in Colombia,
Costa Rica and Panama, and Nu Mexico becoming a bank in August 2026). It is a shortlist,
not a register: anything missing is typed through "Otro".

A label shown once per country is stored as is. A label that appears in more than one
country (Santander, BBVA, Scotiabank...) is stored with its country outside Chile, for
example "Santander México", so two of them never collapse into one bank profile. Chilean
names stay plain because the statement parsers already know them by those names.
"""

from collections import Counter
from dataclasses import dataclass

from contracts.onboarding import BankChoice, BankCountry

HOME_COUNTRY = "CL"


@dataclass(frozen=True)
class _Country:
    code: str
    name: str
    banks: tuple[str, ...]
    digital: tuple[str, ...]


_COUNTRIES: tuple[_Country, ...] = (
    _Country(
        "CL",
        "Chile",
        (
            "Banco de Chile",
            "BancoEstado",
            "Santander",
            "BCI",
            "Itaú",
            "Scotiabank",
            "Banco Falabella",
            "Banco Security",
            "BICE",
            "Banco Consorcio",
            "Banco Internacional",
            "Banco Ripley",
            "Coopeuch",
            "Lider BCI",
            "Tarjeta Cencosud",
        ),
        ("Tenpo", "Mach", "Mercado Pago", "Copec Pay", "Prex", "Global66"),
    ),
    _Country(
        "AR",
        "Argentina",
        (
            "Banco Nación",
            "Banco Galicia",
            "Santander",
            "BBVA",
            "Banco Macro",
            "Banco Provincia",
            "Banco Ciudad",
            "ICBC",
            "Galicia Más",
            "Banco Credicoop",
            "Banco Patagonia",
            "Banco Supervielle",
            "Banco Hipotecario",
            "Banco Comafi",
        ),
        ("Mercado Pago", "Ualá", "Brubank", "Naranja X", "Personal Pay", "Cuenta DNI", "Prex"),
    ),
    _Country(
        "BO",
        "Bolivia",
        (
            "Banco Unión",
            "Banco Mercantil Santa Cruz",
            "Banco Nacional de Bolivia",
            "BancoSol",
            "Banco BISA",
            "Banco de Crédito de Bolivia",
            "Banco Económico",
            "Banco Ganadero",
            "Banco FIE",
        ),
        ("Tigo Money",),
    ),
    _Country(
        "BR",
        "Brasil",
        (
            "Itaú",
            "Bradesco",
            "Banco do Brasil",
            "Caixa",
            "Santander",
            "BTG Pactual",
            "Banco Inter",
            "C6 Bank",
            "Banco Pan",
            "Safra",
            "Sicredi",
            "Sicoob",
        ),
        ("Nubank", "PicPay", "Mercado Pago", "PagBank", "Neon", "Will Bank"),
    ),
    _Country(
        "CA",
        "Canadá",
        (
            "RBC Royal Bank",
            "TD Canada Trust",
            "Scotiabank",
            "BMO",
            "CIBC",
            "National Bank",
            "Desjardins",
            "ATB Financial",
            "Tangerine",
            "Simplii Financial",
            "EQ Bank",
            "PC Financial",
            "Canadian Tire Bank",
            "American Express",
        ),
        ("Wealthsimple", "KOHO", "Neo Financial", "PayPal", "Wise"),
    ),
    _Country(
        "CO",
        "Colombia",
        (
            "Bancolombia",
            "Davivienda",
            "Banco de Bogotá",
            "BBVA",
            "Banco de Occidente",
            "Banco Popular",
            "Banco AV Villas",
            "Banco Caja Social",
            "Davibank",
            "Itaú",
            "Banco Falabella",
            "Banco Agrario",
            "Banco GNB Sudameris",
            "Banco Pichincha",
            "Banco Finandina",
            "Banco Serfinanza",
        ),
        ("Nu", "Nequi", "Daviplata", "Lulo Bank", "RappiPay", "Mercado Pago", "Ualá", "Movii"),
    ),
    _Country(
        "CR",
        "Costa Rica",
        (
            "Banco Nacional",
            "Banco de Costa Rica",
            "BAC Credomatic",
            "Banco Popular",
            "Davivienda",
            "Banco Promerica",
            "Banco LAFISE",
            "Banco BCT",
            "Coopenae",
        ),
        (),
    ),
    _Country(
        "EC",
        "Ecuador",
        (
            "Banco Pichincha",
            "Banco Guayaquil",
            "Produbanco",
            "Banco del Pacífico",
            "Banco Internacional",
            "Banco Bolivariano",
            "Banco del Austro",
            "Diners Club",
            "Banco Solidario",
            "BanEcuador",
        ),
        ("Deuna", "Peigo"),
    ),
    _Country(
        "SV",
        "El Salvador",
        (
            "Banco Agrícola",
            "Banco Cuscatlán",
            "Davivienda",
            "BAC Credomatic",
            "Banco Promerica",
            "Banco Hipotecario",
            "Banco Atlántida",
            "Banco Azul",
            "Banco Industrial",
        ),
        ("Chivo Wallet", "Tigo Money"),
    ),
    _Country(
        "US",
        "Estados Unidos",
        (
            "Chase",
            "Bank of America",
            "Wells Fargo",
            "Citi",
            "Capital One",
            "U.S. Bank",
            "PNC",
            "Truist",
            "TD Bank",
            "American Express",
            "Discover",
            "Citizens",
            "Fifth Third",
            "BMO",
            "Barclays",
            "Synchrony",
            "Navy Federal",
            "USAA",
            "Charles Schwab",
            "Ally Bank",
        ),
        (
            "Chime",
            "SoFi",
            "Apple Card",
            "Cash App",
            "PayPal",
            "Venmo",
            "Revolut",
            "Wise",
            "Varo",
            "Current",
        ),
    ),
    _Country(
        "GT",
        "Guatemala",
        (
            "Banco Industrial",
            "Banrural",
            "BAM",
            "G&T Continental",
            "BAC Credomatic",
            "Banco Promerica",
            "Banco Internacional",
            "Ficohsa",
            "Banco de los Trabajadores",
            "Interbanco",
        ),
        ("Tigo Money",),
    ),
    _Country(
        "HN",
        "Honduras",
        (
            "Banco Atlántida",
            "Ficohsa",
            "BAC Credomatic",
            "Banpaís",
            "Banco de Occidente",
            "Davivienda",
            "Banco Promerica",
            "Banco LAFISE",
            "Banco Azteca",
        ),
        ("Tigo Money",),
    ),
    _Country(
        "MX",
        "México",
        (
            "BBVA",
            "Santander",
            "Banorte",
            "Banamex",
            "HSBC",
            "Scotiabank",
            "Inbursa",
            "Banco Azteca",
            "BanCoppel",
            "Banregio",
            "Afirme",
            "Banco del Bienestar",
            "American Express",
        ),
        (
            "Nu",
            "Mercado Pago",
            "Hey Banco",
            "Klar",
            "Stori",
            "Spin by OXXO",
            "Ualá",
            "Openbank",
            "Revolut",
        ),
    ),
    _Country(
        "NI",
        "Nicaragua",
        ("BAC Credomatic", "Banpro", "Banco LAFISE", "Ficohsa", "Banco Avanz", "BDF"),
        (),
    ),
    _Country(
        "PA",
        "Panamá",
        (
            "Banco General",
            "Banistmo",
            "BAC Credomatic",
            "Banesco",
            "Global Bank",
            "Caja de Ahorros",
            "Banco Nacional de Panamá",
            "Davivienda",
            "Multibank",
            "Credicorp Bank",
            "St. Georges Bank",
        ),
        ("Yappy", "Nequi"),
    ),
    _Country(
        "PY",
        "Paraguay",
        (
            "Itaú",
            "Banco Continental",
            "Banco Basa",
            "Sudameris Bank",
            "Banco GNB",
            "Banco Familiar",
            "Visión Banco",
            "Banco Atlas",
            "Banco Nacional de Fomento",
            "Interfisa",
        ),
        ("ueno bank", "Tigo Money", "Billetera Personal"),
    ),
    _Country(
        "PE",
        "Perú",
        (
            "BCP",
            "BBVA",
            "Interbank",
            "Scotiabank",
            "BanBif",
            "Banco Pichincha",
            "Banco Falabella",
            "Banco Ripley",
            "Mibanco",
            "Banco de la Nación",
            "Caja Arequipa",
            "Caja Huancayo",
            "Caja Cusco",
        ),
        ("Yape", "Plin", "Mercado Pago", "Ligo"),
    ),
    _Country(
        "PR",
        "Puerto Rico",
        ("Banco Popular", "FirstBank", "Oriental", "Banco Cooperativo"),
        ("ATH Móvil",),
    ),
    _Country(
        "DO",
        "República Dominicana",
        (
            "Banreservas",
            "Banco Popular Dominicano",
            "BHD",
            "Scotiabank",
            "Banco Santa Cruz",
            "Banesco",
            "Banco Promerica",
            "Banco Caribe",
            "Banco López de Haro",
            "APAP",
            "Banco Vimenca",
        ),
        ("Qik",),
    ),
    _Country(
        "UY",
        "Uruguay",
        (
            "BROU",
            "Itaú",
            "Santander",
            "BBVA",
            "Scotiabank",
            "Banco Heritage",
            "BHU",
            "Bandes",
            "OCA",
            "Creditel",
        ),
        ("Prex", "Mi Dinero", "Mercado Pago"),
    ),
    _Country(
        "VE",
        "Venezuela",
        (
            "Banco de Venezuela",
            "Banesco",
            "Mercantil",
            "BBVA Provincial",
            "BNC",
            "Bancamiga",
            "Banco del Tesoro",
            "Bancaribe",
            "Banco Exterior",
            "Banco Activo",
            "Banco Plaza",
            "Banco Bicentenario",
        ),
        ("Zinli",),
    ),
)

_LABEL_COUNTS = Counter(
    label for country in _COUNTRIES for label in {*country.banks, *country.digital}
)


def _choice(country: _Country, label: str) -> BankChoice:
    is_shared_label = _LABEL_COUNTS[label] > 1
    is_qualified = is_shared_label and country.code != HOME_COUNTRY
    return BankChoice(label=label, value=f"{label} {country.name}" if is_qualified else label)


def _ordered() -> list[_Country]:
    home = [country for country in _COUNTRIES if country.code == HOME_COUNTRY]
    rest = sorted(
        (country for country in _COUNTRIES if country.code != HOME_COUNTRY),
        key=lambda country: country.name,
    )
    return home + rest


BANK_COUNTRIES: tuple[BankCountry, ...] = tuple(
    BankCountry(
        code=country.code,
        name=country.name,
        banks=[_choice(country, label) for label in country.banks],
        digital=[_choice(country, label) for label in country.digital],
    )
    for country in _ordered()
)


def all_bank_values() -> list[str]:
    return [
        choice.value for country in BANK_COUNTRIES for choice in (*country.banks, *country.digital)
    ]
