*** Settings ***
Documentation     DT-06 Case Resolution - UNIQUE hit policy.
...               Tests all 9 rules covering all four complaint types.
...               This is the table that replaces a human compliance
...               officer manually deciding how to close each case.
Library           ../keywords/resolution_keywords.py
Library           Collections

*** Test Cases ***
Rule 1 - Identity Theft Fraud Confirmed Returns Resolved
    ${result}=    Evaluate Case Resolution
    ...    Identity Theft    fraud_confirmed
    Should Be Equal As Integers    ${result}[rule_matched]    1
    Should Be Equal    ${result}[case_status]    Resolved
    Should Be Equal    ${result}[resolution_action]
    ...    REMOVE_LIABILITY_NOTIFY_CREDIT_BUREAU
    Should Be True    ${result}[credit_bureau_update]
    List Should Contain Value    ${result}[notifications]    credit_bureau

Rule 2 - Identity Theft Fraud Not Confirmed Returns Closed Rejected
    ${result}=    Evaluate Case Resolution
    ...    Identity Theft    fraud_not_confirmed
    Should Be Equal As Integers    ${result}[rule_matched]    2
    Should Be Equal    ${result}[case_status]    Closed - rejected
    Should Not Be True    ${result}[credit_bureau_update]

Rule 3 - Harassment FDCPA Violation Confirmed Escalates To Legal
    ${result}=    Evaluate Case Resolution
    ...    Harassment    fdcpa_violation_confirmed    ${True}
    Should Be Equal As Integers    ${result}[rule_matched]    3
    Should Be Equal    ${result}[case_status]    Escalated - pending legal review
    List Should Contain Value    ${result}[notifications]    legal

Rule 4 - Harassment Escalation Resolved Issues Final Corrective Notice
    ${result}=    Evaluate Case Resolution
    ...    Harassment    escalation_resolved    ${True}
    Should Be Equal As Integers    ${result}[rule_matched]    4
    Should Be Equal    ${result}[case_status]    Closed - corrective action issued

Rule 5 - Harassment No Violation Found Returns Unsubstantiated
    ${result}=    Evaluate Case Resolution
    ...    Harassment    no_violation_found    ${False}
    Should Be Equal As Integers    ${result}[rule_matched]    5
    Should Be Equal    ${result}[case_status]    Closed - unsubstantiated

Rule 6 - Debt Not Owned Ownership Invalid Returns Resolved
    ${result}=    Evaluate Case Resolution
    ...    Debt Not Owned    ownership_invalid
    Should Be Equal As Integers    ${result}[rule_matched]    6
    Should Be Equal    ${result}[case_status]    Resolved
    Should Be True    ${result}[credit_bureau_update]

Rule 7 - Debt Not Owned Ownership Valid Returns Debt Confirmed
    ${result}=    Evaluate Case Resolution
    ...    Debt Not Owned    ownership_valid    ${False}
    Should Be Equal As Integers    ${result}[rule_matched]    7
    Should Be Equal    ${result}[case_status]    Closed - debt confirmed

Rule 8 - Already Paid Payment Verified Returns Resolved
    ${result}=    Evaluate Case Resolution
    ...    Already Paid    payment_verified
    Should Be Equal As Integers    ${result}[rule_matched]    8
    Should Be Equal    ${result}[case_status]    Resolved
    Should Be True    ${result}[credit_bureau_update]

Rule 9 - Already Paid Payment Not Verified Returns Pending Awaiting Proof
    ${result}=    Evaluate Case Resolution
    ...    Already Paid    payment_not_verified
    Should Be Equal As Integers    ${result}[rule_matched]    9
    Should Be Equal    ${result}[case_status]    Pending - awaiting proof
    Should Be True    ${result}[credit_bureau_update]

DT-06 UNIQUE Policy - Invalid Input Raises Error Cleanly
    Run Keyword And Expect Error    *no rule matched*
    ...    Evaluate Case Resolution    Unknown Type    unknown_outcome
