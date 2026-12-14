# Design documents

| File | Contents |
|---|---|
| [QuickBite_DFD_DataDictionary.pdf](QuickBite_DFD_DataDictionary.pdf) | Level 0, Level 1 and Level 2 DFD, plus the data dictionary (5 pages) |
| [DFD_Level_0.png](DFD_Level_0.png) | Context diagram: the system and its 5 external entities |
| [DFD_Level_1.png](DFD_Level_1.png) | Processes 0.1 to 0.7 with data stores D1 to D8 |
| [DFD_Level_2_Process_0.4.png](DFD_Level_2_Process_0.4.png) | Expansion of 0.4 "Process Order & Payment" (steps 4.1 to 4.5) |
| [COCOMO_QuickBite.xlsx](COCOMO_QuickBite.xlsx) | Basic COCOMO (organic) estimate from the measured size of the repo |
| [FP_Food_Delivery_App.xls](FP_Food_Delivery_App.xls) | Function Point worksheet (UFP, complexity adjustment, FP, estimated SLOC) |

## COCOMO estimate (estimated vs actual)

Basic COCOMO, organic mode (a = 2.4, b = 1.05, c = 0.38), cost Rs 50,000 per month, as in the faculty template.
`COCOMO_QuickBite.xlsx` has two sheets with the same template and formulas; only the LOC input differs.

| | Estimated (FP LOC) | Actual (Measured LOC) |
|---|---|---|
| LOC | 14,198.4 (FP 236.64 x 60) | 4,166 (app 2,523 + tests 1,072 + tools 571) |
| KLOC | 14.20 | 4.17 |
| Effort = 2.4 x KLOC^1.05 | 38.91 person-months | 10.74 person-months |
| Tdev = 2.5 x Effort^0.38 | 10.05 months | 6.16 months |
| Staff size = Effort / Tdev | 4 persons | 2 persons |
| Cost to develop = Tdev x Rs 50,000 | Rs 5,02,497 | Rs 3,08,076 |

The actual code is about 70% smaller than the FP estimate, because FastAPI, SQLite and plain HTML/JS need far fewer lines per function point than the language factor of 60 assumes.

## Function Point estimate

| | Value |
|---|---|
| User inputs / outputs / inquiries / files / external interfaces | 13 / 8 / 7 / 7 / 3 |
| Unadjusted FP (UFP) | 204 |
| Total complexity adjustment value (14 factors) | 51 |
| Product complexity adjustment = 0.65 + 0.01 x 51 | 1.16 |
| Adjusted FP = UFP x PC | 236.64 |
| Language factor (LOC per FP) | 60 |
| Estimated SLOC = FP x LF | 14,198.4 |
