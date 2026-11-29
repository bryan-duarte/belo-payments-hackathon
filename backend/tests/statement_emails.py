"""Bank statement email bodies shaped like the real ones (HTML only, name and RUT replaced).

The wording of each password sentence is copied from the bank's real email.
"""

BCI_RULE = (
    "Para abrirlo debes ingresar tu clave que corresponde a tu RUT sin dígito verificador "
    "y si tu RUT es menor a 10 millones, debes anteponer un 0."
)
FALABELLA_CARTOLA_RULE = (
    "Para abrir tu Cartola ingresa tu RUT con dígito verificador, sin puntos ni guiones y si "
    "termina en K, debe ir en minúscula."
)
CMR_RULE = (
    "Para abrir este archivo, utiliza como clave tu RUT sin puntos y sin el dígito verificador."
)

_STYLE = "<style>" + ".x{color:#000;font-family:Arial;}" * 200 + "</style>"


def _html(*cells: str) -> str:
    rows = "".join(f"<tr><td>{cell}</td></tr><tr><td>&nbsp;</td></tr>" for cell in cells)
    return (
        f"<html><head><title>Banco</title>{_STYLE}</head><body>"
        f'<table width="600" cellpadding="0">{rows}</table></body></html>'
    )


BCI_BODY = _html(
    "ESTIMADO (A) CLIENTE <b>CLIENTE DEMO</b>",
    "Estado de Cuenta Tarjeta de Crédito Bci",
    "Adjunto encontrarás el Estado de Cuenta de tu Tarjeta de Crédito Bci. " + BCI_RULE,
    "Solicita un avance en cuotas en tu Tarjeta de Crédito.",
    "Recuerda que nunca solicitaremos tus claves, números de tarjetas o BciPass.",
    "3 o 6 cuotas sin interés. CAE de 1,36% calculado bajo un monto de compra de $400.000.",
)

FALABELLA_CARTOLA_BODY = _html(
    "Hola, Cliente Demo",
    "Adjunto en este mail encontrarás tu Cartola del mes de septiembre",
    FALABELLA_CARTOLA_RULE,
    "Por tu seguridad, recuerda: el Banco nunca te llamará ni enviará mensajes, correos o "
    "links para pedir claves, códigos o datos de tu tarjeta.",
)

CMR_BODY = _html(
    "Hola, Cliente Demo",
    "Adjunto a este e-mail, encontrarás tu Estado de Cuenta con fecha de emisión, 14/11/2026 "
    + CMR_RULE,
    "12.345.678 - 5",
    "Recuerda pagar tu CMR antes de: 30/11/2026",
)

PROMOTION_BODY = _html(
    "Hola, Cliente Demo",
    "Aprovecha 6 cuotas sin interés en tus compras de verano.",
)
