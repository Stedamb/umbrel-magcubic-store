# MagCubic Remote

Telecomando web per il proiettore MagCubic con ADB Wi‑Fi già attivo.

## Requisiti
- Proiettore raggiungibile da Umbrel su `192.168.178.163:5555` (modificabile con la variabile `ADB_TARGET`).
- Debug wireless attivo sul proiettore.

## Primo avvio
Il container genera una propria chiave ADB. Sul proiettore comparirà un prompt
"Consenti debug ADB da questo computer": accettarlo una volta con il telecomando.

## Sicurezza
- Solo keyevent allowlist, nessun comando shell arbitrario.
- Reboot richiede conferma.
- Accesso protetto dall'app_proxy di Umbrel.
