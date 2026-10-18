# Manually confirmed descaling session — 2026-10-18

Companion trace: `2026-10-18_descaling_manual.json`. Timestamps are UTC.
Captured from 11:08:04 to 11:43:07 UTC (13:08–13:43 local), including
pre-start idle, descaling, the clean-water refill pause and rinsing.
The user confirmed completion before recording was stopped.

The steam dial was moved manually throughout the program to descale both routes.
User-confirmed mapping: **UP = coffee outlet; DOWN = steam wand**.
An earlier message called the coffee-outlet position DOWN; the user corrected it
to UP. Do not infer direction from that uncorrected message.

Reported routing sequence: coffee outlet → steam wand → coffee outlet → steam
wand → coffee outlet → steam wand → coffee outlet. Then the machine stopped and
waited for clean water. Rinsing subsequently started, first reported UP (coffee
outlet), then DOWN (steam wand), followed by confirmed completion.
Exact routing and phase transition timestamps were not captured in the trace;
these observations establish order only. Manual routing changes are not
a fixed or automatically repeated descaling signature.

Tank capacity at the MAX line is approximately 1000 mL, as reported by the user.
No refill volume or discharged volume was measured for this run. Do not use
this trace alone to calibrate water flow or assume a known volume consumed.
