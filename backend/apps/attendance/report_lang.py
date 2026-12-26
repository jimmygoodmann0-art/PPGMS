"""English / Somali wording for the reports and messages. PPGMS_REPORT_LANG = en (default) or so.

The Somali text is a DRAFT written without a Somali speaker. docs/SOMALI_REPORT_WORDING.md lists every line beside its English so it
can be checked; correct the value here and redeploy. A line with no Somali entry is shown in English."""
import os

SO = {
    "morning": "subaxnimo", "afternoon": "galabnimo",
    "PPG {session} ATTENDANCE": "PPG XAADIRINTA {session}", " (final)": " (kama dambays)", " (so far)": " (ilaa hadda)",
    "PPG (whole Guard)": "PPG (Ciidanka oo dhan)", "{n} serving": "{n} shaqeynaya",
    "Present {p}, Absent {a}, Leave {l}, Not recorded {n}": "Joogay {p}, Maqan {a}, Fasax {l}, Aan la qorin {n}",
    "Suspended {s}, Jailed {j}": "La hakiyay {s}, Xiran {j}", "Fined today: {c} x ${a} = ${t}": "Ganaax maanta: {c} x ${a} = ${t}",
    "Fined today: none": "Ganaax maanta: ma jiro", "Unexcused absent: {c} (${a} fine each at close of day)": "Maqan cudurdaar la'aan: {c} (ganaax ${a} midkiiba dhammaadka maalinta)",
    "No attendance recorded: ": "Xaadirin lama qorin: ", "Absent: ": "Maqan: ", "*excused": "*cudurdaar leh", "(+{n} more)": "(+{n} kale)",
    "Absent: {n} (too many to list)": "Maqan: {n} (aad bay u badan yihiin)",
    "{unit} {session} attendance {date}: Present {p}, Absent {a}, Leave {l}, Not recorded {n}.":
        "{unit} xaadirinta {session} {date}: Joogay {p}, Maqan {a}, Fasax {l}, Aan la qorin {n}.",
    # PDF
    "Serving": "Shaqeynaya", "Present": "Joogay", "Absent": "Maqan", "On leave": "Fasax", "Leave": "Fasax",
    "Attendance not recorded": "Xaadirin aan la qorin", "Suspended / jailed": "La hakiyay / xiran", "Fined today": "Ganaax maanta",
    "Unexcused absent (fined at close of day)": "Maqan cudurdaar la'aan (ganaax dhammaadka maalinta)", "Summary": "Kooban",
    "Unit": "Unug", "Not rec.": "Aan la qorin", " - totals": " - wadarta", "Number": "Lambar", "Rank and name": "Darajo iyo magac",
    "By Horin and unit (each line includes every unit below it)": "Horin iyo unug kasta (sadar kasta wuxuu ku jiraa unugyada hoose)",
    "No reason given": "Sabab lama sheegin", "Excused": "Cudurdaar leh", "FINED ${a}": "GANAAX ${a}", "Fine not started": "Ganaaxu weli ma bilaaban",
    "Fine at close of day": "Ganaax dhammaadka maalinta", "Name, number, Horin, unit, reason and fine status.": "Magac, lambar, Horin, unug, sabab iyo ganaaxa.",
    "Reason / fine": "Sabab / ganaax", "None": "Midna", "On leave, recorded": "Fasax la qoray", "Status": "Xaalad",
    "Serving and active, with no attendance record for the day (some may be on approved leave that was not entered).":
        "Shaqeynaya oo aan maanta xaadirin loo qorin (qaar fasax la ansixiyay oo aan la gelin ayaa ku jiri kara).",
    "Suspended or jailed": "La hakiyay ama xiran", "Units that recorded no attendance": "Unugyada aan xaadirin qorin", "no record": "lama qorin",
    "Daily attendance report: {date} ({when})": "Warbixinta xaadirinta maalinlaha: {date} ({when})",
    "final, afternoon": "kama dambays, galabnimo", "morning, so far": "subaxnimo, ilaa hadda",
    "{unit}. Figures come only from saved attendance records and the personnel register. Prepared {when} Garowe time.":
        "{unit}. Tirooyinku waxay ka yimaadeen diiwaanka xaadirinta iyo diiwaanka shaqaalaha oo keliya. La diyaariyay {when} wakhtiga Garoowe.",
    "{org} - confidential, for official use": "{org} - qarsoodi, isticmaalka rasmiga ah",
    # notices
    "Attendance reminder: nothing has been recorded today for {unit}. Please record it now.":
        "Xusuusin xaadirin: maanta waxba looma qorin {unit}. Fadlan hadda qor.",
    "{n} leave request(s) waiting for a decision: {names}.": "{n} codsi fasax oo sugaya go'aan: {names}.",
    "{n} report message(s) did not arrive today: {list}. Check the delivery log.": "{n} fariin warbixineed maanta ma gaarin: {list}. Hubi diiwaanka diritaanka.",
    # duty roster
    "Duty tomorrow {date}: {shift}.": "Waardiyaha berri {date}: {shift}.", "day shift": "wareegga maalinta", "night shift": "wareegga habeenka",
    "standby shift": "heegan", "Time: {time}.": "Wakhtiga: {time}.", "Post: {post}.": "Goobta: {post}.",
    # WhatsApp roll call
    "To take the roll call send ALL if everyone is present, or ABSENT followed by the numbers. SICK and DUTY work the same way.":
        "Si aad xaadirinta u qaadato dir DHAMMAAN haddii qof walba joogo, ama MAQAN oo ay ku xigaan lambarrada. JIRO iyo HAWL sidaas oo kale.",
    "Your account is not set up for exactly one Horin.": "Akoonkaaga hal Horin laguma xirin.", "Cancelled. Nothing was saved.": "Waa la joojiyay. Waxba lama keydin.",
    "Today's roll call is already complete.": "Xaadirinta maanta way dhammaatay.", "Not found or already recorded: {list}. Nothing was saved.": "Lama helin ama horay loo qoray: {list}. Waxba lama keydin.",
    "Present {p}, Absent {a}, Leave {l}. Absent: {names}. Reply YES to save or NO to cancel.": "Joogay {p}, Maqan {a}, Fasax {l}. Maqan: {names}. Ku jawaab HAA si loo keydiyo ama MAYA si loo joojiyo.",
    "There is nothing waiting to be saved. Send the roll call again.": "Waxba ma sugayaan keydin. Mar kale dir xaadirinta.",
    "Could not be saved ({code}). Use the app.": "Lama keydin karin ({code}). Isticmaal app-ka.", "Someone else recorded this day first.": "Qof kale ayaa horay u qoray maanta.", "Saved {n}.": "{n} waa la keydiyay.",
    # weekly / monthly
    "Weekly attendance summary: {a} to {b}": "Kooban toddobaadka xaadirinta: {a} ilaa {b}", "Monthly fines statement: {month}": "Xisaabta ganaaxa bisha: {month}",
    "Absences": "Maqnaanshaha", "Excused absences": "Maqnaansho cudurdaar leh", "Unexcused absences": "Maqnaansho cudurdaar la'aan",
    "Fined absences": "Maqnaansho la ganaaxay", "Total fines": "Wadarta ganaaxa", "By Horin": "Horin kasta", "Horin": "Horin", "Fines": "Ganaax",
    "Repeat absentees (2 or more absences)": "Kuwa soo noqnoqda (2 maqnaansho ama ka badan)", "Unexcused": "Cudurdaar la'aan", "Amount": "Lacag",
    "Fines per soldier": "Ganaaxa askari kasta", "Check this list before payroll.": "Hubi liiskan ka hor mushaharka.",
    "{title}: {a} absences, total fines ${f}.": "{title}: {a} maqnaansho, wadarta ganaaxa ${f}.",
}


def lang():
    return "so" if os.environ.get("PPGMS_REPORT_LANG", "").strip().lower() == "so" else "en"


def tr(text, **values):
    out = SO.get(text, text) if lang() == "so" else text
    return out.format(**values) if values else out


def name_of(obj):
    """Somali name of a unit or reason when Somali is selected and one is stored, else the English name."""
    return (obj.name_so if lang() == "so" and obj.name_so else obj.name_en) or obj.name_so
