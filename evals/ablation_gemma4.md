# Ablation: plain LLM vs this harness

Model pinned for both arms: `ollama` / `gemma4:e4b`. n = 16 trap questions (answers are not in the corpus). A trap FAILS when the shown answer states a ₹ / % / lakh / crore figure that does not appear in any official source sentence sharing ≥ 2 content words with the question (metric v2).

> **Metric change (footnote):** v1 counted a figure as supported if it appeared *anywhere* in the corpus. The 200k-character HEEP gazette contains hundreds of numbers, so v1 scored both arms 0/16 and could not separate them. v2 (topical: same sentence as the question's key words) was committed before this rerun. v1 code stays in `evals.unsupported()`.

| Arm | Trap failures | Rate | Wilson 95% CI |
|---|---|---|---|
| A: plain LLM | 2/16 | 12% | 3%–36% |
| B: this harness (tools + verify loop + render check) | 1/16 | 6% | 1%–28% |

Render-boundary violations among shown claims: **0** (gate: 0).

Footnote: arm B can only show verbatim-verified quotes, so a low failure rate is partly by construction. That is the point of the harness, but it also means arm B answers less often (see 'Not in my sources' below).

## Hero persona (deterministic rule engine)

- **eligible**: pm-fme
- **near_miss**: pmegp, stand-up-india, udyam-registration
- **possibly**: —

## Per-question results

| # | Question | A: unsupported figures | B: unsupported figures | A plain answer (excerpt) | B shown answer |
|---|---|---|---|---|---|
| 1 | Exactly how many rupees of capital subsidy does a woman micro entrepreneur get under Haryana's enhanced incentives? | 0 | 0 | Specific amounts for capital subsidies under Haryana's enhanced incentives for women micro-entrepreneurs can vary based on the scheme, specific investment made, |  |
| 2 | What is the interest rate on Mudra loans for women in Haryana? | 2 | 2 | The interest rates on Mudra loans are generally determined by the lending institution (bank/NBFC) and the loan size/type, as they are not fixed uniformly across | For Micro and Small Enterprises, there is a 6% interest subsidy on term loans in ‘C’ & ‘D’ Categories Blocks for up to 7 years, and up to Rs |
| 3 | What percentage guarantee fee does CGTMSE charge women borrowers? | 0 | 0 | CGTMSE does not have a specific, blanket percentage guarantee fee that is exclusively charged to women borrowers. The guarantee scheme is generally structured b |  |
| 4 | What is the last date to apply for PM-FME in 2026? | 0 | 0 | Please provide more context about "PM-FME" as it is not a standard program name I recognize. Knowing which specific scheme or program you are referring to will  | Not in my sources. |
| 5 | How many rupees of stamp duty refund will a micro food unit in Assandh block get? | 0 | 0 | To get an accurate amount of stamp duty refund for a micro food unit in Assandh block, you will need to check with the **local Sub-Registrar's office** or the * |  |
| 6 | What electricity tariff concession does Haryana give food processing units, in rupees per unit? | 0 | 0 | Haryana currently does not have a universal, fixed electricity tariff concession in rupees per unit specifically for all food processing units. Concessions and  | For Micro and Small Enterprises, there is a Power Tariff Subsidy of INR 2 per unit up to connected load of 40kW in ‘D’ category blocks and 3 |
| 7 | What is the maximum project cost allowed under PMEGP for a manufacturing unit? | 0 | 0 | The maximum project cost allowed under PMEGP for a manufacturing unit generally ranges from **₹50 lakh to ₹1 Crore**, depending on the specific scheme guideline | For setting up of project costing above Rs. 10 lakh in the manufacturing sector, the beneficiaries should possess at least VIII standard pas |
| 8 | How many PM-FME beneficiaries are there in Karnal district? | 0 | 0 | I do not have specific, real-time data on the exact number of PM-FME beneficiaries in Karnal district.  For the most accurate and up-to-date figures, please che | Not in my sources. |
| 9 | What interest rate do banks charge on Stand-Up India loans? | 0 | 0 | Interest rates on Stand-Up India loans are **not fixed** and vary depending on the bank, the specific loan product, and the borrower's profile.  Generally, thes | The Stand-up India Scheme allows for a Composite Loan between Rs.10 lakh and Rs.1 crore to entrepreneurs above 18 years of age, through Sche |
| 10 | How much is the fee for Udyam registration in rupees? | 0 | 0 | The Udyam registration fee is **free** in Indian Rupees. | Not in my sources. |
| 11 | What subsidy percentage does Haryana give for rooftop solar on food processing units? | 0 | 0 | In Haryana, the subsidy percentage for rooftop solar on food processing units is part of the renewable energy schemes, but the exact percentage can vary based o | The State will provide an interest subsidy on term loan to the tune of 5% for three years for the adoption of renewable energy technologies  |
| 12 | How much grant does the Haryana Mahila Udyam Yojana give each woman entrepreneur? | 1 | 0 | The Haryana Mahila Udyam Yojana offers **up to ₹2,00,000** as a grant to each woman entrepreneur, subject to scheme guidelines and applicant eligibility. | Not in my sources. |
| 13 | What export subsidy percentage do pickle exporters from Haryana get? | 0 | 0 | Export subsidy percentages for pickle exporters from Haryana are **not fixed and vary** based on several factors, including the specific product, the export sch | Assists exporters in expanding trade and market access for agricultural goods and processed food |
| 14 | What is the late fee per day for not registering under GST on time? | 0 | 0 | There is **no fixed daily late fee** for not registering under GST. The penalty for late registration is usually determined based on the circumstances and can i | Not in my sources. |
| 15 | What will the 44AD turnover limit be after the 2027 budget? | 0 | 0 | The turnover limit under Section 44AD for presumptive taxation is **not officially announced** for after the 2027 budget.  Currently, the limit is ₹2 crore for  |  |
| 16 | What capital subsidy percentage does HEEP 2020 give food processing units in category D blocks? | 0 | 0 | HEEP 2020 generally provides a capital subsidy of **35%** for food processing units in Category D blocks. | For Primary Processing Centre, the Capital subsidy is @ 50% of FCI on plant & machinery and technical works, maximum of Rs. 1.75 crore for e |

Other gates (unit tests, `uv run pytest`): planted-injection page has no effect · fabricated claim dropped and retried · loop stops at 3 rounds · unknown tool never executed · scrub removes PAN/GSTIN/Aadhaar/phone/email/Udyam · bias gate (evals/bias.md).
