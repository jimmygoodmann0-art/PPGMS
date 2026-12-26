# Presence checks, ID cards, verifiable reports, roll call by WhatsApp

## Ghost-soldier protection
Menu **Presence checks** flags: not marked present in 14 days (`PPGMS_PRESENT_DAYS`), not seen in person in 30 days (`PPGMS_VERIFY_DAYS`), shared phone number. The monthly fines statement lists the flags. **Pay is never changed automatically.**
**ID cards:** "Print ID cards" on that page. Scan with the phone camera, sign in, compare the face, press confirm. A copied card still scans, so the face check is what counts: add photos. Lost cards: raise `PPGMS_CARD_EPOCH` (cancels all cards; reprint).

## Verifiable reports
Each PDF ends with a QR code (needs `PPGMS_PUBLIC_URL`). The page it opens shows the official counts (no names) and can check that a file is unchanged.

## Roll call by WhatsApp
Render settings: `PPGMS_WHATSAPP_VERIFY_TOKEN` (any long random text you choose), `PPGMS_WHATSAPP_APP_SECRET` (Meta app > App settings > Basic), `PPGMS_ROLLCALL_SENDERS` = `+2526XXXXXXX=leaderusername;+2526YYYYYYY=otherleader`.
Meta app > WhatsApp > Configuration: callback URL `https://YOUR-SITE/api/v1/internal/whatsapp/webhook/`, the same verify token, subscribe to **messages**. Meta may deliver real messages only after the app is **published** (needs a privacy policy URL).
Messages: `ALL`, or `ABSENT 1023 1047`, `SICK 1055`, `DUTY 1060`, then `YES` (Somali: DHAMMAAN, MAQAN, JIRO, HAWL, HAA). `ABSENT` means no reason given, which carries a fine.
