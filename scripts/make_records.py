import hashlib, json, pathlib, yaml
R = pathlib.Path("data/records"); R.mkdir(parents=True, exist_ok=True)
S = pathlib.Path("sources")
idx = json.loads((S/"index.json").read_text(encoding="utf-8"))
url_of = {pathlib.Path(v).name: k for k, v in idx.items()}
def src(file):
    t = (S/file).read_text(encoding="utf-8")
    return [{"url": url_of[file], "file": file, "sha256_text": hashlib.sha256(t.encode()).hexdigest(), "fetched_on": "2026-12-02", "tier": "official"}]
UD="udyamregistration-gov-in.txt"; SU="financialservices-gov-in-node-3468.txt"; PG="pmegp-msme-gov-in.txt"; PT="pmegp-msme-gov-in-home-termsandconditions.txt"
GR="www-gstcouncil-gov-in-sites-default-files-e-version-gst-flyers-registration-unde.txt"; GC="www-gstcouncil-gov-in-sites-default-files-e-version-gst-flyers-composition-levy.txt"
IT="www-incometax-gov-in-iec-foportal-help-all-topics-e-filing-services-itr-4.txt"; PF="pmfme-mofpi-gov-in-pmfme-newsletters-docs-schemeguidelines-pdf.txt"
HE="haryanaindustries-gov-in-themes-backend-uploads-2020-20heep-pdf.txt"; MIH="haryanaindustries-gov-in-themes-backend-uploads-make-20in-20haryana-20industrial.txt"
base = lambda **k: {"level": "central", "checked_on": "2026-12-02", "valid_to": "unknown", **k}
recs = []
for size, inv, tov, q in [("micro", 25000000, 100000000, "A micro enterprise, where the investment does not exceed 2.5 crore rupees and turnover does not exceed 10 crore rupees."),
                          ("small", 250000000, 1000000000, "A small enterprise, where the investment does not exceed 25 crore rupees and turnover does not exceed 100 crore rupees."),
                          ("medium", 1250000000, 5000000000, "A medium enterprise, where the investment does not exceed 125 crore rupees and turnover does not exceed 500 crore rupees.")]:
    recs.append(base(id=f"size-tier-{size}", title=f"Udyam classification: {size} enterprise", kind="size_tier", authority="Ministry of MSME (Udyam Registration portal)",
                     size=size, max_investment_inr=inv, max_turnover_inr=tov, quote=q, summary_plain=q, sources=src(UD)))
recs.append(base(id="udyam-registration", title="Udyam Registration (MSME registration)", kind="procedure", authority="Ministry of MSME",
    summary_plain="Registration Process is totally free.", quote="Registration Process is totally free.",
    benefit={"type": "registration", "text": "A permanent registration number will be given after registration.", "quote": "A permanent registration number will be given after registration."},
    conditions=[{"field": "udyam_registered", "op": "true", "quote": "An enterprise for the purpose of this process will be known as Udyam and its Registration Process will be known as 'Udyam Registration'", "actionable": True}],
    steps=[{"text": "MSME registration process is fully online, paperless and based on self-declaration.", "quote": "MSME registration process is fully online, paperless and based on self-declaration."},
           {"text": "No documents or proof are required to be uploaded for registering an MSME.", "quote": "No documents or proof are required to be uploaded for registering an MSME."}],
    unmodelled_conditions=[{"text": "Having PAN and GSTIN (As per applicablity of CGST Act 2017) is required for Udyam Registration with effect from 01.04.2021.",
        "quote": "Having PAN and GSTIN (As per applicablity of CGST Act 2017 and as notified by the ministry of MSME vide S.O. 1055(E) dated 05th March 2021) is required for Udyam Registration with effect from 01.04.2021."}],
    apply_url="https://udyamregistration.gov.in/", tags=["registration"], sources=src(UD)))
recs.append(base(id="stand-up-india", title="Stand-Up India Scheme", kind="scheme", authority="Department of Financial Services, Ministry of Finance",
    summary_plain="The Stand-up India Scheme was launched on 5th April, 2016 to promote entrepreneurship among the Scheduled Castes/ Scheduled Tribes and Women.",
    benefit={"type": "loan", "text": "Loan between Rs.10 lakh and Rs.1 crore through Scheduled Commercial Banks (SCBs).", "max_inr": 10000000, "quote": "Loan between Rs.10 lakh and Rs.1 crore through Scheduled Commercial Banks (SCBs);"},
    conditions=[{"field": "founder_category", "op": "in", "value": ["sc", "st", "women"], "quote": "The Stand-up India Scheme was launched on 5th April, 2016 to promote entrepreneurship among the Scheduled Castes/ Scheduled Tribes and Women."},
                {"field": "is_new_unit", "op": "true", "quote": "For setting up greenfield projects in manufacturing, services or trading sector and activities allied to agriculture;"}],
    unmodelled_conditions=[{"text": "The borrower has to bring in minimum of 10 % of the project cost as his/her own contribution.", "quote": "In any case, the borrower has to bring in minimum of 10 % of the project cost as his/her own contribution;"},
        {"text": "The SUPI Scheme is upto 31.03.2025, in line with the 15th Finance Commission.",
         "quote": "Herein it maynot be out of place to mention that the SUPI Scheme is upto 31.03.2025, in line with the 15th Finance Commission."}],
    tags=["credit", "women", "sc_st"], sources=src(SU)))
NEWONLY = "Assistance under the Scheme is available only for new projects sanctioned specifically under the PMEGP."
recs.append(base(id="pmegp", title="Prime Minister's Employment Generation Programme (PMEGP)", kind="scheme", authority="Ministry of MSME / KVIC (PMEGP portal)",
    summary_plain="Prime Minister’s Employment Generation Programme (PMEGP) empowers aspiring entrepreneurs to establish micro enterprises in the non-farm sector.", quote="Prime Minister’s Employment Generation Programme (PMEGP) empowers aspiring entrepreneurs to establish micro enterprises in the non-farm sector.",
    benefit={"type": "subsidy", "text": "Margin Money subsidy remains locked for 3 years and may be refunded under specified conditions.", "quote": "Margin Money subsidy remains locked for 3 years and may be refunded under specified conditions."},
    conditions=[{"field": "is_new_unit", "op": "true", "quote": NEWONLY}],
    unmodelled_conditions=[{"text": "Any individual, above 18 years of age.", "quote": "Any individual, above 18 years of age."},
        {"text": "Only one person from one family is eligible for obtaining financial assistance for setting up of new enterprise under PMEGP.", "quote": "Only one person from one family is eligible for obtaining financial assistance for setting up of new enterprise under PMEGP."},
        {"text": "All new units setup under PMEGP will be mandatorily registered under Udyam Portal before Physical Verification of the Unit.", "quote": "All new units setup under PMEGP will be mandatorily registered under Udyam Portal before Physical Verification of the Unit and the adjustment of the Margin Money in the PMEGP beneficiary loan account."}],
    apply_url="https://pmegp.msme.gov.in/", tags=["credit", "subsidy"], sources=src(PG) + src(PT)))
recs.append(base(id="pm-fme", title="PM Formalisation of Micro food processing Enterprises (PM-FME)", kind="scheme", authority="Ministry of Food Processing Industries",
    summary_plain="Individual micro food processing units would be provided credit-linked capital subsidy @35% of the eligible project cost with a maximum ceiling of Rs.10.0 lakh per unit.",
    benefit={"type": "subsidy", "text": "Individual micro food processing units would be provided credit-linked capital subsidy @35% of the eligible project cost with a maximum ceiling of Rs.10.0 lakh per unit.", "max_inr": 1000000,
             "quote": "4.1 Individual micro food processing units would be provided credit-linked capital subsidy @35% of the eligible project cost with a maximum ceiling of Rs.10.0 lakh per unit."},
    conditions=[{"field": "sector", "op": "eq", "value": "food_processing", "quote": "Existing micro food processing units in operations;"},
                {"field": "is_new_unit", "op": "false", "quote": "Existing micro food processing units in operations;"},
                {"field": "employees", "op": "lt", "value": 10, "quote": "The enterprise should be unincorporated and should employ less than 10 workers;"},
                {"field": "entity_type", "op": "in", "value": ["proprietorship", "partnership"], "quote": "Ownership status of enterprise could be proprietary / partnership firm;"}],
    unmodelled_conditions=[{"text": "Beneficiary contribution should be minimum of 10% of the project cost with balance being loan from Bank.", "quote": "Beneficiary contribution should be minimum of 10% of the project cost with balance being loan from Bank."},
        {"text": "The scheme envisages an outlay of Rs. 10,000 crore over a period of five years from 2020-21 to 2024-25.", "quote": "The scheme envisages an outlay of Rs. 10,000 crore over a period of five years from 2020-21 to 2024-25."}],
    apply_url="https://pmfme.mofpi.gov.in/", tags=["food_processing", "subsidy", "credit"], sources=src(PF)))
recs.append(base(id="gst-registration-threshold", title="GST registration threshold", kind="threshold", authority="GST Council",
    thresholds=[{"field": "turnover_inr", "op": "gte", "limit": 4000000, "consequence_plain": "Small businesses having all India aggregate turnover below Rupees 40 Lakh (in case of exclusive supply of goods) need not register.",
                 "quote": "However, small businesses having all India aggregate turnover below Rupees40 Lakh (in case of exclusive supply of goods)"}],
    unmodelled_conditions=[{"text": "Rupees 20 lakhs (in case of supply of services or in case of mixed supplies) need not register.", "quote": "and Rupees 20 lakhs (in case of supply of services or in case of mixed supplies)"}],
    tags=["gst", "tax"], sources=src(GR)))
recs.append(base(id="gst-composition-levy", title="GST composition levy scheme", kind="threshold", authority="GST Council",
    thresholds=[{"field": "turnover_inr", "op": "lte", "limit": 15000000, "consequence_plain": "A registered taxable person, whose Aggregate Annual Turnover has not exceeded R 1.50 Cr in case of goods in the previous financial year, may opt for this scheme.",
                 "quote": "Under this scheme, a registered taxable person, whose Aggregate Annual Turnover has not exceeded R 1.50 Cr in case of goods (R 75 Lakh in case of Uttarakhand and 7 North Eastern States) in the previous financial year, may opt for this scheme."}],
    unmodelled_conditions=[{"text": "An eligible manufacturer has to pay 1% (0.5% CGST + 0.5% SGST/ UTGST) of turnover in a state or Union Territory.", "quote": "(a) An eligible manufacturer has to pay 1% (0.5% CGST + 0.5% SGST/ UTGST) of turnover in a state or Union Territory, as the case may be."}],
    tags=["gst", "tax"], sources=src(GC)))
recs.append(base(id="income-tax-44ad", title="Presumptive taxation under section 44AD", kind="threshold", authority="Income Tax Department",
    thresholds=[{"field": "turnover_inr", "op": "lte", "limit": 20000000, "consequence_plain": "The threshold limit of turnover under Section 44AD is Rs.3 crore if cash receipts do not exceed 5% of the total gross receipts, and Rs.2 crores otherwise.",
                 "quote": "The threshold limit of turnover under Section 44AD is Rs.3 crore (if the sum of amount or aggregate of the amounts received during the previous year, in cash and in any other mode, does not exceed 5% of the total gross receipts of such previous year) and Rs.2 crores otherwise."}],
    unmodelled_conditions=[{"text": "A person adopting the presumptive taxation scheme can declare income at a prescribed rate.", "quote": "A person adopting the presumptive taxation scheme can declare income at a prescribed rate."}],
    tags=["income_tax", "tax"], sources=src(IT)))
HEEP_VALID = "is pleased to notify the ‘Haryana Enterprises & Employment Policy-2020’ attached as Annexure-‘A’, which will be effective from 01st January, 2021 for a period of five years."
H = lambda **k: base(**{"level": "haryana", "valid_from": "2021-01-01", "valid_to": "2025-12-31", "authority": "Department of Industries & Commerce, Haryana (HEEP 2020, Haryana Govt. Gazette 29 Dec 2020)", "sources": src(HE) + src(MIH), **k})
RURAL = "In order to boost rural industries, a specific scheme i.e. Haryana Gramin Udyogik Vikas Yojna shall be introduced for micro enterprises in rural areas with the incentives i.e. Capital Subsidy @15% up to INR 25 lakh, Interest Subsidy @ 7% for term loan up to INR 8.00 lakh/year for 7 years, DG set subsidy has @INR 8000 per KVA up to 50% of cost of DG set."
CFC = "14.7. Collateral Free Credit Facilitation : The State Government shall reimburse 100% guarantee fee, which will provide a window of opportunity to Micro and Small Enterprises for availing collateral free loan from lending institutions/ banks."
WOM = "Further, women micro and start-up entrepreneurs shall be eligible for enhanced incentives such as capital subsidy and interest subsidy."
recs.append(H(id="heep-interest-subsidy", title="HEEP 2020: Interest subsidy for Micro & Small units", kind="scheme",
    summary_plain="Interest subsidy shall be provisioned @ 5% - 8% on term loan for 5-7 years.",
    benefit={"type": "interest_subvention", "text": "Interest subsidy shall be provisioned @ 5% - 8% on term loan for 5-7 years.", "quote": "Therefore, interest subsidy shall be provisioned @ 5% - 8% on term loan for 5-7 years."},
    conditions=[{"field": "enterprise_size", "op": "in", "value": ["micro", "small"], "quote": "It has been observed that a large number of Micro & Small units which provide significant employment opportunities are not able to setup/ expand/modernize due to high cost of capital."},
                {"field": "needs_credit", "op": "true", "quote": "Therefore, interest subsidy shall be provisioned @ 5% - 8% on term loan for 5-7 years."}],
    tags=["credit", "haryana"]))
recs.append(H(id="heep-collateral-free-credit", title="HEEP 2020: Collateral free credit facilitation (guarantee fee reimbursement)", kind="scheme",
    summary_plain="The State Government shall reimburse 100% guarantee fee for Micro and Small Enterprises availing collateral free loan from lending institutions/ banks.",
    benefit={"type": "reimbursement", "text": "The State Government shall reimburse 100% guarantee fee.", "quote": CFC},
    conditions=[{"field": "enterprise_size", "op": "in", "value": ["micro", "small"], "quote": CFC},
                {"field": "needs_credit", "op": "true", "quote": CFC}],
    tags=["credit", "haryana"]))
recs.append(H(id="heep-rural-micro", title="HEEP 2020: Haryana Gramin Udyogik Vikas Yojna (rural micro enterprises)", kind="scheme",
    summary_plain="A specific scheme i.e. Haryana Gramin Udyogik Vikas Yojna shall be introduced for micro enterprises in rural areas.",
    benefit={"type": "subsidy", "text": "Capital Subsidy @15% up to INR 25 lakh, Interest Subsidy @ 7% for term loan up to INR 8.00 lakh/year for 7 years.", "max_inr": 2500000, "quote": RURAL},
    conditions=[{"field": "enterprise_size", "op": "eq", "value": "micro", "quote": RURAL}],
    unmodelled_conditions=[{"text": "The scheme is for micro enterprises in rural areas.", "quote": RURAL}],
    tags=["subsidy", "haryana", "rural"]))
recs.append(H(id="heep-women-entrepreneurs", title="HEEP 2020: Enhanced incentives for women micro entrepreneurs", kind="scheme",
    summary_plain=WOM.replace("Further, w", "W"),
    benefit={"type": "subsidy", "text": WOM.replace("Further, w", "W"), "quote": WOM},
    conditions=[{"field": "founder_category", "op": "in", "value": ["women"], "quote": WOM},
                {"field": "enterprise_size", "op": "eq", "value": "micro", "quote": WOM}],
    tags=["women", "haryana"]))
G = lambda id, term, file, q, level="central": base(id=id, title=f"Glossary: {term}", kind="glossary", term=term, quote=q, summary_plain=q, level=level, authority="glossary", sources=src(file))
recs += [G("glossary-udyam", "Udyam", UD, "An enterprise for the purpose of this process will be known as Udyam and its Registration Process will be known as 'Udyam Registration'"),
         G("glossary-micro-enterprise", "Micro enterprise", UD, "A micro enterprise, where the investment does not exceed 2.5 crore rupees and turnover does not exceed 10 crore rupees."),
         G("glossary-composition-levy", "Composition levy", GC, "It essentially provides for a turnover tax regime for such taxpayers, with facility for filing of return on annual basis along with quarterly payment of tax."),
         G("glossary-presumptive-taxation", "Presumptive taxation", IT, "A person adopting the presumptive taxation scheme can declare income at a prescribed rate."),
         G("glossary-aggregate-turnover", "Aggregate turnover", GR, "The aggregate turnover includes supplies made by him on behalf of his principals, but excludes the value of job-worked goods if he is a job worker."),
         G("glossary-margin-money", "Margin money", SU, "In any case, the borrower has to bring in minimum of 10 % of the project cost as his/her own contribution;"),
         G("glossary-greenfield", "Greenfield project", SU, "For setting up greenfield projects in manufacturing, services or trading sector and activities allied to agriculture;"),
         G("glossary-margin-money-subsidy", "Margin money subsidy", PT, "Margin Money subsidy remains locked for 3 years and may be refunded under specified conditions."),
         G("glossary-registration-free", "Udyam registration fee", UD, "Registration Process is totally free."),
         G("glossary-interest-subsidy", "Interest subsidy", HE, "Therefore, interest subsidy shall be provisioned @ 5% - 8% on term loan for 5-7 years.", "haryana")]
SUPERSEDED = "In supersession of the Haryana Enterprises & Employment Policy-2020, the Governor of Haryana is pleased to notify the ‘Make in Haryana Industrial Policy, 2026’."
MIH_VALID = "This policy will be valid for a period of 05 years from the date of notification of this policy or the date of any new policy/amendment introduced by the Government of Haryana, whichever is earlier."
recs.append(base(id="make-in-haryana-2026", title="Make in Haryana Industrial Policy, 2026 (successor to HEEP 2020)", kind="regulation", level="haryana",
    authority="Industries & Commerce Department, Haryana (Haryana Govt. Gazette, 26 May 2026)", valid_from="2026-05-26",
    summary_plain=SUPERSEDED, quote=SUPERSEDED,
    unmodelled_conditions=[{"text": MIH_VALID, "quote": MIH_VALID}],
    tags=["haryana", "policy"], sources=src(MIH)))
for r in recs:
    if r["id"].startswith("heep-"):
        r.setdefault("unmodelled_conditions", []).append({"text": SUPERSEDED, "quote": SUPERSEDED})
        r.setdefault("unmodelled_conditions", []).append({"text": "The Haryana Enterprises & Employment Policy-2020 will be effective from 01st January, 2021 for a period of five years.", "quote": HEEP_VALID})
for r in recs:
    (R/f"{r['id']}.yaml").write_text(yaml.safe_dump(r, sort_keys=False, allow_unicode=True), encoding="utf-8")
print(len(recs))
