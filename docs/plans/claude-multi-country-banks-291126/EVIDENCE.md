# Evidence: multi-country bank selector

Captured with Playwright (deviceScaleFactor 2) against the local API and a production Next build, using a fresh account that skipped Gmail.

## 1. Default: Chile preselected
![Default view](evidence/01-default-chile.png)

## 2. Several banks in three countries (Chile, Estados Unidos, Colombia)
![Three countries](evidence/02-three-countries.png)

## 3. All 21 countries expanded
![All countries](evidence/03-all-countries.png)

## 4. "Otro": typing a bank that is not listed
![Typing Otro](evidence/04-other-typing.png)

## 5. The typed bank joins the chosen chips
![Otro added](evidence/05-other-added.png)

## 6. Limit of 10 reached
![Limit reached](evidence/06-limit-reached.png)

## 7. After "Continuar": the chosen banks flow into the next step
Shared names carry their country ("Nu Colombia"), Chilean names stay plain.
![After continue](evidence/07-after-continue.png)

## 8. Phone (390px)
![Phone](evidence/08-phone.png)
