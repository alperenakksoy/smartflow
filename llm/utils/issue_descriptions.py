"""
utils/issue_descriptions.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
SmartFlow CFPB taxonomy — built on the generic TaxonomyCategory / Taxonomy
framework from utils.taxonomy_types.

Sprint history
--------------
Sprint 8  Added 1-2 sentence descriptions for all 30 CC + 11 DC labels.
          Result: issue accuracy 20-27% -> 36.7% (+10-17pp).

Sprint 9  Descriptions refined for precision. Debt collection categories
          grouped into 3 FDCPA-derived clusters enabling hierarchical
          (2-stage) classification:
            DEBT_VALIDITY        — debt legitimacy / documentation issues
            COMMUNICATION_CONDUCT — how the collector contacted the consumer
            LEGAL_ACTION          — specific legal threats or actions taken
          Groups derived from FDCPA regulatory structure, not from observed
          failure patterns. No hardcoded examples — the architectural change
          (hierarchical selection) addresses the root cause.

Design notes
------------
* All categories are TaxonomyCategory instances stored in Taxonomy objects.
* Backward-compatible helpers kept at the bottom for existing callers.
"""

from utils.taxonomy_types import TaxonomyCategory, TaxonomyGroup, Taxonomy


# ─────────────────────────────────────────────────────────────────────────────
# Credit Card taxonomy  (30 categories, flat — Sprint 9 keeps single-stage)
# ─────────────────────────────────────────────────────────────────────────────

_CREDIT_CARD_CATEGORIES: list[TaxonomyCategory] = [
    TaxonomyCategory(
        name="Other features, terms, or problems",
        description=(
            "Complaints about account terms, card features, benefits, or problems that do not fit "
            "any other specific category — a general catch-all for miscellaneous credit card issues."
        ),
    ),
    TaxonomyCategory(
        name="Problem with a purchase shown on your statement",
        description=(
            "A specific identifiable purchase is appearing on the statement that the consumer wants "
            "removed, credited, or investigated — typically an unauthorized or erroneous charge."
        ),
        distinguishing=(
            "Use this when a consumer identifies a specific, unrecognized or unauthorized purchase "
            "transaction on their billing statement (such as fraudulent charges, merchant disputes, or "
            "denied chargebacks) and requests a refund, credit, or investigation. Even if the consumer "
            "mentions identity theft or fraud in relation to the specific transaction, if the complaint "
            "is focused on resolving/crediting that specific transaction on an existing statement, routing "
            "should prioritize this category (or 'Billing disputes') over 'Identity theft / Fraud / Embezzlement'."
        ),
    ),
    TaxonomyCategory(
        name="Advertising and marketing",
        description=(
            "Misleading, deceptive, or inaccurate advertising and marketing communications about "
            "the credit card product, not including promotional offers."
        ),
    ),
    TaxonomyCategory(
        name="Advertising and marketing, including promotional offers",
        description=(
            "Misleading or deceptive advertising, marketing, or promotional offers — including "
            "introductory APR promises, sign-up bonuses, or balance transfer promotions not honored."
        ),
    ),
    TaxonomyCategory(
        name="Problem with a company's investigation into an existing problem",
        description=(
            "The card issuer failed to properly investigate a previously reported problem — "
            "dismissing the complaint without adequate review or failing to follow up."
        ),
        distinguishing=(
            "Do NOT use if the consumer is primarily disputing a specific purchase, charge, billing error, "
            "or fraud event (use 'Problem with a purchase shown on your statement', 'Billing disputes', "
            "or 'Identity theft / Fraud / Embezzlement' instead). Use this category ONLY when the "
            "complaint focuses on the company's customer service procedure, lack of response, or failure "
            "to communicate during a prior dispute investigation rather than the dispute outcome itself."
        ),
    ),
    TaxonomyCategory(
        name="Fees or interest",
        description=(
            "General complaints about fees charged (annual, penalty, service fees) or interest "
            "rates applied to the account, where the specific fee type is not covered elsewhere."
        ),
        distinguishing=(
            "Do NOT use when the fee or interest dispute arises from a promotional or marketing offer "
            "(such as a 6-month interest-free or deferred-interest option) that was not honored or "
            "was applied incorrectly (→ 'Advertising and marketing' or 'Advertising and marketing, "
            "including promotional offers')."
        ),
    ),
    TaxonomyCategory(
        name="Closing your account",
        description=(
            "Problems that arose when the consumer tried to close or cancel their credit card account, "
            "or unexpected closure of the account by the issuer."
        ),
    ),
    TaxonomyCategory(
        name="Closing/Cancelling account",
        description=(
            "Account closure or cancellation issues — functionally the same as 'Closing your account'. "
            "Use for complaints about the process of closing or cancelling a credit card."
        ),
    ),
    TaxonomyCategory(
        name="Billing disputes",
        description=(
            "Consumers who dispute charges as incorrect, unauthorized, or already reversed but still "
            "appearing on the statement — the consumer is contesting the validity of a charge."
        ),
        distinguishing=(
            "Use this when contesting the calculation, interest, payment posting, fees, or validity of "
            "a balance/charge on the statement. If the dispute is specifically about an unrecognized or "
            "fraudulent transaction that needs a chargeback/refund on a statement, prioritize 'Problem "
            "with a purchase shown on your statement'. Avoid 'Identity theft / Fraud / Embezzlement' if the "
            "primary goal is to dispute a specific charge or credit card statement balance."
        ),
    ),
    TaxonomyCategory(
        name="Rewards",
        description=(
            "Problems with earning, redeeming, or losing rewards points, miles, or cash-back — "
            "including missing rewards, expired points, or terms changes to the rewards program."
        ),
    ),
    TaxonomyCategory(
        name="Getting a credit card",
        description=(
            "Issues during the credit card application process — denial, processing delays, not "
            "receiving the card after approval, or problems with the application itself."
        ),
    ),
    TaxonomyCategory(
        name="Application processing delay",
        description=(
            "The credit card application is taking unusually long to process or the consumer "
            "has not received a decision or card within the expected timeframe."
        ),
    ),
    TaxonomyCategory(
        name="Incorrect information on your report",
        description=(
            "The card issuer reported inaccurate information to a credit bureau — wrong balance, "
            "incorrect payment history, or an account that should have been removed."
        ),
    ),
    TaxonomyCategory(
        name="Improper use of your report",
        description=(
            "The issuer accessed or used the consumer's credit report without authorization "
            "(impermissible hard pull) or shared report information improperly."
        ),
    ),
    TaxonomyCategory(
        name="Unsolicited issuance of credit card",
        description=(
            "The consumer received a credit card they never applied for or requested — "
            "the card was opened or sent without their consent."
        ),
    ),
    TaxonomyCategory(
        name="Struggling to pay your bill",
        description=(
            "The consumer is having difficulty making payments due to financial hardship and is "
            "seeking relief, payment plans, hardship programs, or assistance from the issuer."
        ),
    ),
    TaxonomyCategory(
        name="Other fee",
        description=(
            "A specific unexpected or unauthorized fee that does not fit the 'Late fee' category — "
            "such as over-limit fees, foreign transaction fees, or balance transfer fees."
        ),
    ),
    TaxonomyCategory(
        name="Late fee",
        description=(
            "A late payment fee was charged — typically when the consumer believes the payment "
            "was on time, or the fee is disputed as excessive or improperly applied."
        ),
    ),
    TaxonomyCategory(
        name="Trouble using your card",
        description=(
            "The consumer cannot use their credit card for transactions — card declined at point "
            "of sale, account frozen without notice, or card not working."
        ),
    ),
    TaxonomyCategory(
        name="Customer service / Customer relations",
        description=(
            "Poor or inadequate customer service experience — rude representatives, inability "
            "to reach the issuer, or unresolved customer service interactions."
        ),
    ),
    TaxonomyCategory(
        name="Problem when making payments",
        description=(
            "Technical or processing problems when submitting a payment — payment not posting, "
            "payment returned incorrectly, or difficulty using the payment portal."
        ),
    ),
    TaxonomyCategory(
        name="Transaction issue",
        description=(
            "A problem with a specific transaction — double-charged, wrong amount processed, "
            "or a transaction that did not go through as expected."
        ),
    ),
    TaxonomyCategory(
        name="Other",
        description=(
            "A genuine catch-all for credit card complaints that do not fit any of the listed "
            "specific categories. Use only when no other label applies."
        ),
    ),
    TaxonomyCategory(
        name="Delinquent account",
        description=(
            "The issuer is reporting the account as delinquent or the consumer is dealing with "
            "the consequences of missed payments — collections, credit impact, or account status."
        ),
    ),
    TaxonomyCategory(
        name="Identity theft / Fraud / Embezzlement",
        description=(
            "The credit card account was opened or used fraudulently — identity theft, "
            "unauthorized account opening, or fraudulent transactions by a third party."
        ),
        distinguishing=(
            "Use this when a credit card account was opened entirely without the consumer's consent "
            "(fraudulent account opening / identity theft) or when the consumer's card was stolen/compromised "
            "and the primary complaint focuses on the theft itself, account security breaches, or the "
            "company's failure to handle the fraud claim. However, if the consumer is primarily disputing "
            "specific purchase transactions on their billing statement (e.g., demanding a refund, credit, "
            "or chargeback for a fraudulent transaction), prioritize 'Problem with a purchase shown on "
            "your statement' or 'Billing disputes' instead."
        ),
    ),
    TaxonomyCategory(
        name="APR or interest rate",
        description=(
            "Complaints specifically about the annual percentage rate (APR) or interest rate — "
            "unexpected rate increases, penalty APR applied, or disputes about the rate charged."
        ),
    ),
    TaxonomyCategory(
        name="Payoff process",
        description=(
            "Problems encountered when trying to pay off the full credit card balance — "
            "incorrect payoff amounts quoted, difficulty obtaining a payoff statement, or issues "
            "closing the account after payoff."
        ),
    ),
    TaxonomyCategory(
        name="Credit line increase/decrease",
        description=(
            "The credit limit was changed (increased or decreased) unexpectedly by the issuer, "
            "or the consumer's request to change the credit limit was denied or improperly handled."
        ),
    ),
    TaxonomyCategory(
        name="Problem with fraud alerts or security freezes",
        description=(
            "Issues placing, lifting, or managing fraud alerts or security freezes on the consumer's "
            "credit file in connection with their credit card account."
        ),
    ),
    TaxonomyCategory(
        name="Billing statement",
        description=(
            "Problems with the billing statement itself — not receiving a statement, errors in "
            "the statement format, or statement not reflecting payments correctly."
        ),
    ),
]

CREDIT_CARD_TAXONOMY: Taxonomy = Taxonomy(_CREDIT_CARD_CATEGORIES)


# ─────────────────────────────────────────────────────────────────────────────
# Debt Collection taxonomy  (11 categories, 3 FDCPA-derived groups)
# ─────────────────────────────────────────────────────────────────────────────
# Groups are derived from FDCPA regulatory structure:
#   DEBT_VALIDITY        — §§809-810 — debt documentation and legitimacy
#   COMMUNICATION_CONDUCT — §§804-806 — how collectors may communicate
#   LEGAL_ACTION          — §807-808  — false/illegal threats and actions
#
# Grouping rationale: these are the three types of violations the FDCPA
# regulates. A complaint's primary concern maps to one of these regulatory
# areas before narrowing to a specific issue — this is why hierarchical
# classification reduces confusion without being tailored to observed failures.

_DEBT_COLLECTION_CATEGORIES: list[TaxonomyCategory] = [

    # ── DEBT_VALIDITY: §§809-810 — is the debt legitimate and documented? ────

    TaxonomyCategory(
        name="Written notification about debt",
        description=(
            "The debt collector failed to provide the written validation notice required "
            "within 5 days of first contact (FDCPA §809(a)). The consumer complaint centers "
            "on never having received any written communication about the debt."
        ),
        distinguishing=(
            "CRITICAL EXCLUSION: If the consumer explicitly mentions receiving a letter, notice, bill, or "
            "written statement (e.g., 'I received a debt letter', 'received a bill', 'sent a letter'), DO NOT "
            "use this category. Also, if the consumer is explicitly requesting copies of the bill, contracts, "
            "statements, or validation documents in the complaint, use 'Disclosure verification of debt' instead, "
            "even if they also mention not receiving the initial notice. "
            "The key element for this category is the ABSENCE of any initial written notice from the collector/creditor. "
            "If the consumer received a notice but disputes the debt's existence, use "
            "'Attempts to collect debt not owed'. If the consumer sent a written verification "
            "request that was ignored, use 'Disclosure verification of debt'. "
            "Linguistic signal: the consumer says 'I never received any letter/notice' WITHOUT "
            "also saying they sent a written request themselves. The failure is the COLLECTOR "
            "not sending the first letter. "
            "Even if the consumer also doubts whether they owe the debt, classify here when "
            "the primary complaint is the COLLECTOR never sending the §809(a) notice — the "
            "absence of the initial letter is sufficient regardless of whether the consumer "
            "disputes ownership. "
            "Also include cases where a creditor submitted a cancellation of debt or 1099-C tax "
            "notification to the IRS without sending the consumer a prior notice or opportunity "
            "to resolve the issue (e.g., resulting in unexpected IRS liens or tax actions). "
            "DO NOT use when the collector's primary violation is making factually incorrect claims — "
            "if the collector told the consumer a wrong amount, wrong creditor name, or posed as "
            "an attorney, use 'False statements or representation' instead, even if the consumer "
            "also mentions not receiving proper written notice."
        ),
        examples=[
            "The collector started calling me repeatedly but I never received any written "
            "notice that this account had been sent to collections. No letter, no written "
            "communication, nothing — just phone calls out of nowhere.",
            "I first learned about this debt when a collector called demanding payment. "
            "They never sent me any written notice beforehand as required by law.",
            "A collection company began calling me about a debt I do not recognize. "
            "I have never received any written notice identifying the original creditor, "
            "the account number, or the amount they say I owe. I only learned about this "
            "through phone calls — no letter has ever arrived.",
        ],
        group="DEBT_VALIDITY",
    ),
    TaxonomyCategory(
        name="Attempts to collect debt not owed",
        description=(
            "The collector is pursuing a debt that the consumer does not legally owe — "
            "either because it belongs to someone else, has already been paid, was discharged "
            "in bankruptcy, or is past the statute of limitations."
        ),
        distinguishing=(
            "Use ONLY when the consumer's core claim is: 'This debt is not mine / I already "
            "paid / this is the wrong person / this debt was discharged or time-barred.' "
            "The debt's EXISTENCE or OWNERSHIP must be the primary complaint. "
            "Include complaints about ongoing collections or wage garnishments on debts that a "
            "court judgment has already declared not owed or invalid. "
            "Also include credit report disputes claiming that the consumer did not give written "
            "consent/permission to authorize reporting/furnishing the transactions on their credit "
            "report, or that sharing their personal account info with a debt collector violated "
            "the Gramm-Leach-Bliley Act (GLBA) or privacy rights. "
            "Do NOT use for: (1) consumer never received a written notice from the collector "
            "(→ 'Written notification about debt'); (2) collector is claiming personal liability on "
            "a contract/debt that actually belongs to the consumer's employer, church, or business "
            "organization (→ 'False statements or representation'); (3) collector made false statements "
            "about the amount owed, creditor identity, or legal status (→ 'False statements or "
            "representation'); (4) collector called excessively, or harassed the consumer (→ 'Communication "
            "tactics'); (5) collector threatened to sue, garnish wages, or report to credit bureaus "
            "(→ 'Took or threatened to take negative or legal action'), except that if the negative "
            "credit reporting specifically blocks or threatens an active real estate escrow or mortgage "
            "closing, use 'Took or threatened to take negative or legal action' instead; (6) consumer is "
            "requesting written verification/validation documents (e.g., original contracts, bills, statements, "
            "signature validation) or complaining that a previously sent written validation request was ignored/not "
            "answered (→ 'Disclosure verification of debt'). If any of those behaviors appear as the main "
            "complaint or request, use the more specific category — do not default to this one."
        ),
        examples=[
            "I paid this debt in full over two years ago and I have bank statements to prove "
            "it. They keep calling insisting I still owe money on an account that is settled.",
            "This account does not belong to me. I have never had any relationship with this "
            "creditor. Someone with a similar name may have opened this account but it is not "
            "mine and I do not owe this debt.",
        ],
        group="DEBT_VALIDITY",
    ),
    TaxonomyCategory(
        name="Disclosure verification of debt",
        description=(
            "After the consumer sent a written request for debt verification (FDCPA §809(b)), "
            "the collector failed to respond, responded incompletely, or continued collection "
            "activity without first providing the requested verification."
        ),
        distinguishing=(
            "This requires the consumer to have actively REQUESTED verification or validation of "
            "the debt. "
            "Linguistic signal: the consumer explicitly mentions sending their OWN letter, "
            "requesting proof in writing, or disputing the debt in writing — the consumer "
            "acted first. Alternatively, include cases where the consumer is using the CFPB "
            "complaint itself to request copies of the bill, statement, signature contract, or "
            "itemized validation (e.g., saying 'I would like to get a copy of this bill', 'provide "
            "written validation showing my signature', or 'please send me the documentation of "
            "the original debt') because they have no records or knowledge of the debt. "
            "If the consumer only says they never received any letter or notice (without asking "
            "for copies or proof), use 'Written notification about debt'. "
            "The decisive test: did the CONSUMER write/send a dispute/validation request first, or "
            "are they explicitly requesting verification documents/copies of the debt/proof of contract/original "
            "statements in the complaint? If yes → Disclosure verification of debt. If the consumer is simply "
            "stating 'this debt is not mine / I do not owe this' without asking for verification/proof/documents, "
            "use 'Attempts to collect debt not owed'."
        ),
        examples=[
            "I sent the collection agency a written verification request by certified mail "
            "asking them to prove the debt is mine and show me the original creditor. That "
            "was over 30 days ago. They never responded and continued calling me demanding payment.",
            "After receiving a call about this alleged debt I mailed a written dispute letter "
            "to the collector requesting verification. They never sent me any documentation "
            "verifying the debt but kept contacting me anyway.",
            "I wrote to the collection agency disputing this debt and asking them to verify it "
            "in writing. Instead of responding to my request, they simply continued collection "
            "activity as if my letter never existed.",
        ],
        group="DEBT_VALIDITY",
    ),
    TaxonomyCategory(
        name="False statements or representation",
        description=(
            "The collector made materially false statements about the debt — misrepresenting "
            "the amount owed, the identity of the creditor, the legal status of the debt, "
            "or their own identity as a collector (FDCPA §807)."
        ),
        distinguishing=(
            "The key is the COLLECTOR making factually incorrect claims: wrong dollar amount "
            "stated, wrong creditor name given, posing as an attorney without being one, or "
            "misrepresenting the legal status of the debt. "
            "If the collector is demanding an amount HIGHER than what the consumer originally "
            "borrowed or what records show, or if the debt balance has been significantly "
            "inflated (e.g., on a payday loan or other account where fees/interest make the "
            "demanded amount far exceed the original debt), this is a misrepresentation of the "
            "amount — use this category, NOT 'Attempts to collect debt not owed'. "
            "Also include cases where the collector files legal/court documents or garnishment "
            "papers using a false, misleading, or incorrect address (e.g., representing a UPS "
            "store or mailbox as their physical law office location), as this is a misrepresentation "
            "of their identity or business location. "
            "Also include cases where the collector is attempting to hold an individual personally "
            "liable for a commercial/business debt or a contract belonging to their employer/organization, "
            "as this is a misrepresentation of the debtor's legal liability. "
            "Do NOT use when the consumer's primary claim is that the debt does not belong to them or "
            "they are a victim of identity theft, even if they mention false dates, amounts, or late "
            "payments being reported as part of that dispute (→ 'Attempts to collect debt not owed'). "
            "If the collector threatened to sue or garnish wages (without misrepresenting their "
            "identity/address), use 'Took or threatened to take negative or legal action'."
        ),
        examples=[
            "The collector told me I owed $3,200 but my original loan balance was only $1,500. "
            "They kept insisting on a much higher number that does not match any records I have.",
            "The person who called claimed to be an attorney and said they would proceed with "
            "legal action. When I looked them up, the company is just a collection agency with "
            "no attorneys on staff.",
            "I contacted the collection agency in writing to ask about this debt. They responded "
            "claiming I owed $4,800 but the original creditor's records show my balance was only "
            "$1,200. The collector is misrepresenting the amount owed in their written correspondence.",
        ],
        group="DEBT_VALIDITY",
    ),
    TaxonomyCategory(
        name="Cont'd attempts collect debt not owed",
        description=(
            "The collector persisted in collection activity after the consumer had already "
            "provided proof or notification that the debt is not owed, or after a cease "
            "communication request was sent."
        ),
        group="DEBT_VALIDITY",
    ),

    # ── COMMUNICATION_CONDUCT: §§804-806 — manner and means of contact ───────

    TaxonomyCategory(
        name="Communication tactics",
        description=(
            "The collector's manner of contacting the consumer violates FDCPA §806 — "
            "including calling before 8am or after 9pm, calling excessively to harass, "
            "using obscene language, or repeatedly causing the phone to ring."
        ),
        distinguishing=(
            "The core complaint is about FREQUENCY, TIMING, or MANNER of phone contact — "
            "how often or when the collector called, or calling after cease/stop-calling requests. "
            "Include cases where the collector contacts relatives or third parties for skip-tracing "
            "or location info, or continues calling them after being asked to stop, provided NO "
            "specific details about the debt itself are disclosed to them. "
            "Also include cases where the consumer explains they are disabled, injured, or have "
            "a financial hardship and cannot afford to pay, and are complaining about the collector "
            "harassing them or continuing to call. "
            "Do NOT use when the collector threatened a lawsuit or credit reporting "
            "(→ 'Took or threatened to take negative or legal action'). "
            "Do NOT use when the collector actually DISCLOSED details of the debt (e.g., debt "
            "balance, creditor name, or collection status) to a third party like an employer or "
            "family member (→ 'Improper contact or sharing of info')."
        ),
        examples=[
            "I keep receiving multiple auto-dialed calls from this collection agency on my "
            "cell phone. When I answer, they hang up immediately. The calls come several times "
            "a day and I have asked them to stop.",
            "A debt collector has been calling me before 7am and after 10pm almost every day "
            "for the past month. I told them to stop calling outside normal hours but the "
            "harassment continued.",
        ],
        group="COMMUNICATION_CONDUCT",
    ),
    TaxonomyCategory(
        name="Threatened to contact someone or share information improperly",
        description=(
            "The collector threatened to notify the consumer's employer, family members, "
            "or other third parties about the debt in a manner that violates FDCPA "
            "privacy provisions."
        ),
        distinguishing=(
            "Use when the collector threatened to contact an employer, family member, or third party, "
            "but has NOT actually done so yet. "
            "Do NOT use when the collector has already contacted a relative, employer, or third party "
            "(use 'Improper contact or sharing of info' if they disclosed debt details, or 'Communication "
            "tactics' if they did not disclose debt details, such as in skip-tracing or harassment calls)."
        ),
        group="COMMUNICATION_CONDUCT",
    ),
    TaxonomyCategory(
        name="Electronic communications",
        description=(
            "The collector used electronic channels (email, text message, social media) "
            "to contact the consumer in a manner that violates FDCPA communication rules "
            "or the consumer's opt-out request."
        ),
        group="COMMUNICATION_CONDUCT",
    ),
    TaxonomyCategory(
        name="Improper contact or sharing of info",
        description=(
            "The collector actually contacted a third party (employer, neighbor, family "
            "member) about the debt, or disclosed the consumer's debt information to "
            "an unauthorized party — beyond merely threatening to do so."
        ),
        distinguishing=(
            "The PRIMARY signal is that the collector disclosed the consumer's debt details (such "
            "as balance or collection status) to a SPECIFIC THIRD PARTY: called their employer/boss "
            "to discuss the debt, told a coworker, or shared debt details with a family member or "
            "neighbor. "
            "Do NOT use when: (1) the collector contacted a relative/third party for skip-tracing/location "
            "purposes but did NOT disclose that a debt is owed or its details (→ 'Communication tactics'); "
            "(2) the consumer disputes credit report authorization or objects under the GLBA to the "
            "creditor/collector reporting/sharing the account with credit bureaus or debt collectors "
            "(→ 'Attempts to collect debt not owed'); (3) the consumer never received a written notice "
            "(→ 'Written notification about debt'); (4) the collector threatened to sue, garnish, "
            "or damage credit (→ 'Took or threatened to take negative or legal action')."
        ),
        group="COMMUNICATION_CONDUCT",
    ),

    # ── LEGAL_ACTION: §§807-808 — threats of legal or negative action ─────────

    TaxonomyCategory(
        name="Took or threatened to take negative or legal action",
        description=(
            "The collector made a specific threat to take — or actually took — legal "
            "action (lawsuit, wage garnishment) or negative action (credit reporting) "
            "that either is not legally permitted or was misrepresented to intimidate "
            "the consumer (FDCPA §807(5))."
        ),
        distinguishing=(
            "The complaint must include a concrete legal or credit-reporting threat or action: "
            "threat or action of filing a lawsuit, wage garnishment, or reporting to credit bureaus. "
            "This is the PRIMARY signal — classify here even if the consumer ALSO disputes the validity "
            "of the debt or claims they do not owe it, as long as there is an active lawsuit, threat "
            "of lawsuit, or wage garnishment. "
            "Include credit report disputes that specifically block or threaten an active real "
            "estate escrow or mortgage closing, as this is a direct negative credit action. "
            "Do NOT use when: (1) the consumer complains about IRS tax liens or tax consequences "
            "arising because the creditor/collector failed to notify them of a 1099-C/debt cancellation "
            "(→ 'Written notification about debt'); (2) the consumer has already won a small claims "
            "or court judgment declaring the debt invalid, and is disputing ongoing collections/garnishment "
            "on that basis (→ 'Attempts to collect debt not owed'); (3) the primary complaint is the "
            "misrepresentation of the collector's physical address or credentials on legal filings "
            "(→ 'False statements or representation'); (4) the collector is only calling excessively "
            "with no legal/credit threat (→ 'Communication tactics')."
        ),
        examples=[
            "The collector told me they would file a lawsuit and have my wages garnished "
            "within 10 days if I did not pay the full balance immediately.",
            "They threatened to report this account as a charge-off to all three credit "
            "bureaus and ruin my credit score unless I made a payment by end of day.",
        ],
        group="LEGAL_ACTION",
    ),
    TaxonomyCategory(
        name="Taking/threatening an illegal action",
        description=(
            "The collector threatened or took an action that is explicitly prohibited by the "
            "FDCPA — such as threatening criminal prosecution, threatening to seize property "
            "without legal authority, or impersonating law enforcement."
        ),
        group="LEGAL_ACTION",
    ),
]

DEBT_COLLECTION_TAXONOMY: Taxonomy = Taxonomy(
    categories=_DEBT_COLLECTION_CATEGORIES,
    groups=[
        TaxonomyGroup(
            name="DEBT_VALIDITY",
            description=(
                "The complaint primarily concerns whether the debt is legitimate, properly "
                "documented, or actually owed by this consumer — covering missing notices, "
                "disputed debt validity, and verification failures."
            ),
            category_names=[
                "Written notification about debt",
                "Attempts to collect debt not owed",
                "Disclosure verification of debt",
                "False statements or representation",
                "Cont'd attempts collect debt not owed",
            ],
        ),
        TaxonomyGroup(
            name="COMMUNICATION_CONDUCT",
            description=(
                "The complaint primarily concerns HOW the collector communicated — the "
                "frequency, timing, channel, or target of contact — rather than the "
                "legitimacy of the debt itself."
            ),
            category_names=[
                "Communication tactics",
                "Threatened to contact someone or share information improperly",
                "Electronic communications",
                "Improper contact or sharing of info",
            ],
        ),
        TaxonomyGroup(
            name="LEGAL_ACTION",
            description=(
                "The complaint specifically involves a legal threat or negative credit "
                "action — being sued, having wages garnished, being threatened with arrest, "
                "or threats to report the debt to credit bureaus."
            ),
            category_names=[
                "Took or threatened to take negative or legal action",
                "Taking/threatening an illegal action",
            ],
        ),
    ],
)


# ─────────────────────────────────────────────────────────────────────────────
# Backward-compatible helpers (used by layer2_issue.py flat mode)
# ─────────────────────────────────────────────────────────────────────────────

CREDIT_CARD_DESCRIPTIONS: dict[str, str] = {
    c.name: c.description for c in _CREDIT_CARD_CATEGORIES
}
DEBT_COLLECTION_DESCRIPTIONS: dict[str, str] = {
    c.name: c.description for c in _DEBT_COLLECTION_CATEGORIES
}


def build_issue_list_with_descriptions(
    issues: list[str],
    descriptions: dict[str, str],
) -> str:
    """Backward-compatible flat prompt builder (descriptions only).

    New code should use Taxonomy.flat_prompt_section() directly.
    """
    lines = []
    for issue in issues:
        desc = descriptions.get(issue, "")
        lines.append(f"- {issue}: {desc}" if desc else f"- {issue}")
    return "\n".join(lines)
