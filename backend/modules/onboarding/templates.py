"""Every fixed line the wizard shows. The narrator rewrites only the step texts."""

from contracts.onboarding import OnboardingStep
from contracts.statements import StatementStatus

STOPPED_TEXT = "El análisis se detuvo. Toca Reintentar."
ANALYZE_PROGRESS = "Leyendo tus hábitos de gasto"
PLAN_PROGRESS = "Armando tu calendario"
RETRY_ECHO = "Reintentar"
NOT_NOW_ECHO = "Ahora no"
GMAIL_ECHO = "Conecté mi Gmail"

STATUS_LABELS = {
    StatementStatus.NEEDS_PASSWORD: "el PDF tiene clave",
    StatementStatus.EXTRACTED: "movimientos leídos",
    StatementStatus.FLAGGED: "PDF retenido para revisión",
    StatementStatus.FAILED: "no pude leer un PDF",
}


def render(step: OnboardingStep, facts: dict[str, object]) -> str:
    """The text that the narrator falls back to. It uses only the facts."""
    match step:
        case OnboardingStep.WELCOME:
            return (
                "¡Hola! Soy Kalendium y te ayudo a ordenar tus pagos con tu cuenta Belo. "
                "Primero conecta tu Gmail para buscar tus estados de cuenta."
            )
        case OnboardingStep.CONNECT_GMAIL if facts.get("skipped"):
            return (
                "Sin problema. ¿Con qué bancos tienes tarjeta? Puedes elegir bancos de "
                "varios países. Después puedes subir tus estados de cuenta en PDF."
            )
        case OnboardingStep.CONNECT_GMAIL:
            email = facts.get("email") or "tu Gmail"
            return (
                f"Listo, conecté {email}. ¿Con qué bancos tienes tarjeta? "
                "Puedes elegir bancos de varios países."
            )
        case OnboardingStep.BANKS:
            return f"Sube los estados de cuenta en PDF de {facts.get('banks')}."
        case OnboardingStep.DISCOVER:
            return "No encontré estados de cuenta que pueda leer. Puedes subirlos en PDF."
        case OnboardingStep.PASSWORDS if facts.get("wrong"):
            return f"Esa clave no abrió el PDF de {facts.get('bank')}. Prueba otra vez."
        case OnboardingStep.PASSWORDS:
            hint = facts.get("hint")
            if hint:
                hint_text = f" El banco dice: {hint}"
            elif facts.get("hints"):
                hint_text = " Te dejo abajo lo que dicen los correos del banco sobre la clave."
            else:
                hint_text = ""
            return f"El estado de cuenta de {facts.get('bank')} tiene clave.{hint_text}"
        case OnboardingStep.ANALYZE:
            return (
                f"Revisé {facts.get('transactions', 0)} movimientos "
                f"y aprendí {facts.get('facts_new', 0)} cosas de tus finanzas."
            )
        case OnboardingStep.PLAN if facts.get("whatsapp"):
            return (
                f"Armé tu calendario con {facts.get('count', 0)} eventos. "
                "Si quieres, conecta tu WhatsApp: me mandas boletas y estados de cuenta en PDF "
                "y yo los leo por ti."
            )
        case OnboardingStep.PLAN:
            return f"Armé tu calendario con {facts.get('count', 0)} eventos."
        case OnboardingStep.WHATSAPP | OnboardingStep.DONE:
            return "¡Todo listo! Ya puedes ver tu calendario y lo que aprendí de tus finanzas."


def found_progress(bank_name: str, count: int) -> str:
    return f"{bank_name}: {count} estados de cuenta encontrados"


def status_progress(bank_name: str, status: StatementStatus) -> str | None:
    label = STATUS_LABELS.get(status)
    return f"{bank_name}: {label}" if label else None


def file_failed_progress(filename: str) -> str:
    return f"{filename}: no pude leer este archivo"


def password_ok_progress(bank_name: str) -> str:
    return f"{bank_name}: clave correcta"


# Structured twins of the progress lines, so the console can group them per bank.


def found_data(bank_name: str, count: int) -> dict[str, object]:
    return {"event": "found", "bank": bank_name, "count": count}


def status_data(bank_name: str, status: StatementStatus) -> dict[str, object]:
    return {"event": "status", "bank": bank_name, "status": status.value}


def file_failed_data(bank_name: str, filename: str) -> dict[str, object]:
    return {"event": "file_failed", "bank": bank_name, "file": filename}


def password_ok_data(bank_name: str) -> dict[str, object]:
    return {"event": "password_ok", "bank": bank_name}


def banks_echo(bank_names: list[str]) -> str:
    return ", ".join(bank_names)


def password_echo(bank_name: str) -> str:
    return f"Clave enviada para {bank_name}"


def skip_echo(bank_name: str) -> str:
    return f"Omitir {bank_name}"


def upload_echo(file_counts: list[tuple[str, int]]) -> str:
    parts = [f"{count} PDF de {bank_name}" for bank_name, count in file_counts]
    listed = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} y {parts[-1]}"
    return f"Subí {listed}"


def phone_echo(phone: str) -> str:
    return f"Mi WhatsApp termina en {phone[-4:]}"
