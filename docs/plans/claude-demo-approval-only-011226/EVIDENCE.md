# Evidence: the agent never pays

A fresh demo account ran end to end on a local stack (1440x900).

- The judge picked **Santander and Banco de Chile**. The account got `bci, falabella` and 18
  statements, the same data as before.
- The five welcome bills became five transfer requests: Lucía Morales 38.000 and Centro Alma
  45.000 "Solicitud lista para tu aprobación" (within the rules), Herrera Contadores 120.000 and
  Estudio Tilde 280.000 "Revisa antes de aprobar" (over the limit), Vergara & Soto 950.000
  blocked. No money moved: CLP stayed at 1.200.000.
- After the approval of the Lucía Morales request, Belo transferred it: CLP went to 1.162.000
  in the header and in the sidebar, and the row moved to "Transferidas".
- No card statement shows as a payment. No API call returned a 5xx.

![Any bank](evidence/01-banco-cualquiera.png)

![Requests waiting for approval](evidence/02-bandeja-solicitudes.png)

![A request within the rules](evidence/03-solicitud-lista-para-aprobar.png)

![After the approval](evidence/04-transferida-tras-aprobar.png)

![Bandeja after the approval](evidence/05-bandeja-tras-aprobar.png)

![Simular acción](evidence/06-simular-accion.png)

![Simular acción result](evidence/07-simular-resultado.png)

![Ejecutar agente in the Bandeja](evidence/08-ejecutar-agente-en-bandeja.png)

![Calendar](evidence/09-calendario.png)

![Rules](evidence/10-reglas.png)

![Phone](evidence/11-bandeja-telefono.png)

After these screenshots, two more strings changed: the run step now reads "Creó la solicitud
de transferencia" (it read "Le pidió al motor de reglas que pague") and the demo instruction
now says "Crea ahora la solicitud de transferencia" (it said "Págala ahora").
