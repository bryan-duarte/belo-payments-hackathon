# Evidence: leftovers of the production check

Fresh demo account, local stack, window 1500x900.

- **Calendar.** The bills show their transfer request: "Te necesitan 4" lists the four requests
  "Por aprobar". The approved Lucía Morales bill is paid (struck through). The BCI card is only a
  "Vence" reminder, with no pay day. A blocked request shows as "Bloqueada".
- **Aprobaciones.** Rule P01 reads "El agente puede crear una solicitud de pago."
- **Simular acción.** At 1500px the menu box was x=899, width 400: it ends at 1299, inside
  the window.
- No API call returned a 5xx. Backend: 496 tests pass.

![Calendar](evidence/09-calendario.png)

![Calendar, full page](evidence/09b-calendario-completo.png)

![Aprobaciones](evidence/09c-aprobaciones.png)

![Simular acción at 1500px](evidence/06-simular-accion.png)

![Bandeja](evidence/02-bandeja-solicitudes.png)
