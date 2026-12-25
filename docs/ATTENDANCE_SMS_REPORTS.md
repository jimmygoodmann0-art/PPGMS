# Daily attendance SMS reports and the attendance fine

Twice a day (default 09:00 and 16:00 Garowe time) the system texts an attendance report to the leader of each Horin and to the commander of the Guard (PPG). A soldier who is absent without an accepted excuse is fined $5 for that day, deducted from salary.

## What the reports say
- **Horin leader**: his Horin and everything under it: serving, present, absent, on leave, not recorded, suspended/jailed, and the names of the absent.
- **PPG commander**: the whole Guard, with one line per Horin, plus totals and fines.
- **Morning** = attendance recorded so far. **Afternoon** = the closing figures, including **who is fined today** and which units recorded nothing.
- Figures come only from saved attendance records and the personnel register.

## The fine
- Charged when the soldier's *current* record for the day is **absent** with no reason or an unexcused reason. Default excused reasons: `illness`, `official_duty` (change with `PPGMS_FINE_EXCUSED_REASONS`). **On leave** is never fined. A day nobody recorded is not fined; the report chases the commander instead.
- At most one fine per soldier per day. If the commander amends a wrong "absent", the fine disappears by itself (it is worked out from the current records, never stored).
- The monthly payroll run deducts it (`PPGMS_ATTENDANCE_FINE_USD`, default 5) when it is prepared. The deduction never takes pay below zero, is skipped for salaries not in USD (flagged for the payroll officer) and for a soldier who died that month.
- Fines start on `PPGMS_ATTENDANCE_FINES_FROM` (YYYY-MM-DD) or, if that is empty, the day of the first afternoon report run. `PPGMS_ATTENDANCE_FINES=0` switches fining off.

## Setting it up (Render + GitHub, no shell needed)
1. **SMS provider** (Render environment): `PPGMS_SMS_PROVIDER` = `twilio`, `africastalking` or `http`, with that provider's variables (see `apps/attendance/sms.py`). Test with one number first: whether a provider reaches a Somali network is for the provider to confirm.
2. **Recipients**: by default the most senior active person with a phone number directly in the Guard command and in each Horin. To name them: `PPGMS_REPORT_RECIPIENTS="PPG=SERVICE_NO;PPG-HORIN-ESCORT=NO1;PPG-HORIN-RESERVE=NO2"`. Their phone numbers come from their personnel record (international format, `+252...`).
3. **Scheduler token**: `PPGMS_CRON_TOKEN` on Render, 24+ random characters.
4. **GitHub secrets** `PPGMS_URL` (site address) and `PPGMS_CRON_TOKEN` (same value). The workflow `.github/workflows/attendance-reports.yml` then runs at 06:00 and 13:00 UTC. Use **Actions > Attendance SMS reports > Run workflow** with `dry_run = true` to see the messages without sending.
5. Check the setup any time: `GET /api/v1/internal/attendance-reports/run/` with header `X-Cron-Token` shows the provider status, fine rule and recipients (numbers masked).

Every SMS is logged (who, when, status, masked number, text) in `attendance_report_deliveries`; a repeated trigger never sends the same report twice, and a failed send is retried on the next run.

## The complete PDF report on WhatsApp (commander and Horin leaders)
The SMS stays short (totals only). The commander also gets a **complete PDF** by WhatsApp for the whole Guard, and each Horin leader gets the same PDF for **their own Horin only**: summary, every Horin and unit, **every absent soldier by rank, name, number, Horin, unit, reason and fine status**, who is on leave, who has no attendance recorded, who is suspended or jailed, and which units recorded nothing. The morning PDF is "so far"; the afternoon one is final, with the fines.

Switch it on (Render environment); nothing happens while `PPGMS_WHATSAPP_PROVIDER` is empty:
- `PPGMS_WHATSAPP_PROVIDER` = `meta` (WhatsApp Cloud API: `PPGMS_WHATSAPP_TOKEN`, `PPGMS_WHATSAPP_PHONE_ID`) or `twilio` (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `PPGMS_WHATSAPP_FROM`).
- `PPGMS_PUBLIC_URL` = the site address, https, no trailing slash (Render's own address is used if this is empty).

How it works: the provider downloads the PDF from a private link that stops working after 48 hours and holds no names in the address. Every WhatsApp send is logged in `attendance_report_deliveries` with `channel = whatsapp`; a repeat trigger never sends it twice; a refused send is retried at the next run.

**WhatsApp rule you cannot change:** a business can only open a conversation with an approved message template; a PDF sent without one is delivered only if the commander messaged the business number in the previous 24 hours. If sends come back "failed", ask the provider to approve a template or have the commander send a message to the number each day.

Look at a PDF without sending anything: `GET /api/v1/internal/attendance-reports/pdf/?session=afternoon&date=YYYY-MM-DD&unit=PPG-HORIN-ESCORT` with the `X-Cron-Token` header (`unit` defaults to the whole Guard). The dry run (workflow with dry_run = true) also builds the PDF and reports its size.

### Approved templates (so the report arrives without anyone messaging the number first)
Without a template, WhatsApp delivers the PDF only to someone who messaged the business number in the previous 24 hours. With an approved template the daily reports arrive on their own. When a template is set it is always used.

**Meta (WhatsApp Cloud API):** in WhatsApp Manager, Message templates, create one: category **Utility**, language English, **Header = Document**, body: `Daily attendance report. {{1}} The full report is attached.` Submit it; approval usually takes minutes to a day. Then set `PPGMS_WHATSAPP_TEMPLATE` to its exact name (for example `attendance_report`) and, if the language is not English, `PPGMS_WHATSAPP_TEMPLATE_LANG` (for example `so`).
**Twilio:** in Content Template Builder create a **Media** template (document), body: `Daily attendance report. {{1}} The full report is attached.`, media URL `{{2}}`; submit it for WhatsApp approval, then set `PPGMS_WHATSAPP_CONTENT_SID` to its `HX...` ID. The system sends {{1}} = the one-line summary and {{2}} = the PDF link.
Template wording and the exact fields change over time and were not tested against a live account: if the provider rejects a send, the reason is saved in the delivery log (`status = failed`, `detail`).

## Reminder, alerts, weekly, monthly and Somali
| What | When (Garowe) | Who gets it |
|---|---|---|
| Attendance reminder (nothing recorded for the Horin yet) | 08:30 | that Horin's leader |
| Leave requests waiting | 09:00, once a day | Horin leader (commander for requests outside a Horin) |
| Failed-send alert | after any job | `PPGMS_ALERT_PHONE` |
| Weekly summary PDF | Thursday 17:00 | commander |
| Monthly fines statement PDF (previous month) | 1st, 09:30 | commander |

Settings (Render):
- `PPGMS_WHATSAPP_NOTICE_TEMPLATE` = approved Utility template for reminder, leave and alert messages. Body: `PPGMS notice: {{1}} Please check the system.` (no header). Without it these arrive only within 24 hours of the person's last message.
- `PPGMS_WHATSAPP_PERIOD_TEMPLATE` = optional Document-header template for the weekly and monthly PDFs, body `PPGMS report. {{1}} The full report is attached.` If empty, the daily template is used (its wording says "Daily").
- `PPGMS_ALERT_PHONE` = your number with country code. The GitHub job also **fails** when a message does not go out, so GitHub emails you.
- `PPGMS_REPORT_LANG` = `so` for Somali reports and messages (`en` default). The Somali is a draft: see `SOMALI_REPORT_WORDING.md`. WhatsApp template texts stay as approved by Meta; only the filled-in part is Somali.

The alert covers sends that the provider refused or that had no number. It cannot detect a message WhatsApp accepted but never delivered. Run any job by hand: Actions, "Attendance SMS reports", session = `reminder`, `weekly` or `monthly`, dry_run `true`.

## Horin leader accounts, roll call and duty messages
**Accounts:** in Users, create one account per leader with role **Horin leader**, assigned to that leader's Horin. They can take the roll call and manage the duty roster for that Horin and its sub-units only.
**Roll call** (menu: Roll call): everyone starts as Present; change the exceptions and save. Already recorded people are read-only there; correct them on the Attendance page. Reasons that need a document are recorded on the Attendance page.
**Duty messages:** at 18:00 Garowe each person on tomorrow's duty roster (not "off") gets their shift and post. Off until `PPGMS_ROSTER_MESSAGES=1`. Optional `PPGMS_SHIFT_HOURS`, e.g. `day=06:00-18:00;night=18:00-06:00`. Uses the notice template. Test first: run the workflow with session `roster`, dry_run `true`.
With Meta's test number only the added recipients (up to 5) can receive; others are refused and reported as problems. Keep roster messages off until you use your own number.
