# Evidence: multi-bank statement uploads

Local stack of this branch (API :8023, web :3021, own `*_multibank` databases), dummy user
`demo_multibank`, dummy text PDFs generated for the test (password `12345` on BCI, Santander México
and Itaú). No real statements or passwords. Screenshots at device scale 2, desktop 1280 px and
phone 390 px.

## Onboarding

1. One upload card, one row per bank: BCI and Banco Falabella come from the bank picker,
   Santander México was added from the catalog. Running total "11 de 24 PDF · 3 de 5 bancos".

   ![Onboarding upload card with three banks, desktop](evidence/01-onboarding-three-banks-desktop.png)

2. The same card on a phone.

   ![Onboarding upload card with three banks, phone](evidence/02-onboarding-three-banks-phone.png)

3. Picking 25 PDFs for one row is refused inline; the earlier picks stay.

   ![24-file limit error, phone](evidence/03-limit-24-files-phone.png)

4. After one submit, both locked banks get their own password form, one after the other:
   first BCI, then Santander México (after "BCI: clave correcta").

   ![Password form for BCI, desktop](evidence/04-onboarding-password-first-bank-desktop.png)
   ![Password form for Santander México, phone](evidence/05-onboarding-password-second-bank-phone.png)

## Cartolas (`/statements`)

5. "Subir cartolas" opens the same uploader. Rows start with the banks that already have uploads;
   Itaú was added from the catalog.

   ![Cartolas uploader, desktop](evidence/06-cartolas-uploader-desktop.png)

6. After the upload, Itaú PDFs wait for their password in "Cartolas con clave". The Santander
   México PDF opened with the saved password, so it was not asked again.

   ![Locked bank row after upload, desktop](evidence/07-cartolas-after-upload-locked-desktop.png)

7. A wrong password shows an inline error (phone).

   ![Wrong password on the Itaú row, phone](evidence/08-cartolas-password-row-phone.png)

8. With four banks already uploaded, sending PDFs for two more banks is refused by the server
   with the Spanish 5-bank message.

   ![5-bank cap error, desktop](evidence/09-five-bank-cap-error-desktop.png)

9. Cartolas grouped by bank after the uploads (BCI, Banco Falabella, Itaú, Santander México).

   ![Cartolas grouped by bank, desktop](evidence/10-cartolas-grouped-banks-desktop.png)
   ![Cartolas grouped by bank, phone](evidence/11-cartolas-grouped-banks-phone.png)

## Notes

- Several passwords per bank (Banco Falabella account cartolas vs CMR card statements) is covered
  by `test_a_bank_keeps_every_password_that_opened_one_of_its_pdfs`; it has no separate screen,
  because the UI is the same password row or form.
- The upload caps do not touch Gmail statements: `test_gmail_statements_are_not_limited_by_the_upload_caps`.
