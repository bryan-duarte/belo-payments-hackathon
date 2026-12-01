# Evidence: Belo payments first, Simular acción, Ejecutar agente

A fresh demo account (local, 1440x900, branch `claude/demo-inbox-agent-runner`) ran the whole
onboarding. When onboarding ended, the five provider bills arrived by Gmail and each one went
through the real rules with the default policy:

| Bill | Amount (CLP) | Result |
|---|---|---|
| Lucía Morales, clases de inglés | 38.000 | Pagado (auto-approved) |
| Centro Psicológico Alma | 45.000 | Pagado (auto-approved) |
| Herrera Contadores SpA | 120.000 | Por pagar (waits for approval) |
| Estudio Tilde | 280.000 | Por pagar (waits for approval) |
| Vergara & Soto Abogados | 950.000 | Bloqueado (over the 800.000 cap) |

No API call returned a 5xx.

## Onboarding

The demo Gmail step has no "Ahora no" button (0 found).

![Demo Gmail step](evidence/00a-gmail-demo-sin-ahora-no.png)

Onboarding ends with one "Abrir Calendario" button and no memories link. The session is
completed before the button shows, so one click opened `/calendar`.

![Abrir Calendario](evidence/00b-onboarding-abrir-calendario.png)

![Calendar after one click](evidence/00c-calendario-tras-un-clic.png)

## Bandeja: Belo payments first

![Bandeja](evidence/01-bandeja-pagos-primero.png)

![Por pagar](evidence/02-filtro-por-pagar.png)

![A payment that waits for approval](evidence/03-pago-por-aprobar.png)

![A payment the rules approved by themselves](evidence/04-pago-hecho-solo.png)

## Simular acción (replaces the floating Modo demo button)

![Menu](evidence/05-simular-accion-menu.png)

![Bills with the rule result](evidence/06-simular-accion-boletas.png)

![Result](evidence/07-simular-accion-resultado.png)

## Ejecutar agente

![Dialog](evidence/08-ejecutar-agente.png)

## Other screens

![Aprobaciones](evidence/09-aprobaciones.png)

![Calendario](evidence/10-calendario.png)

![Bandeja on a phone](evidence/11-bandeja-telefono.png)

## Known limits

- A payment that waits for approval and is approved later does not mark its calendar item as
  paid. Only a payment that executes inside the run does.
- "Pagar la tarjeta BCI" still prepares a Belo order (Por pagar). Belo cannot pay credit cards.
  The fix waits for the choice of Bryan.
