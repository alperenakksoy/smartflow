*** Settings ***
Library    ../keywords/identification_keywords.py
Library    ../keywords/intake_keywords.py
Library    ../keywords/database_keywords.py
Library    Collections

Suite Setup    Setup Fraud Database

*** Test Cases ***
DT-02 Rule 1 - All Documents Present And Identity Verified
    ${docs}=    Create Dictionary    government_id=${True}    signed_dispute_form=${True}
    ${result}=    Verify Identity    CUST_001    ${docs}    ${True}
    Should Be Equal    ${result}[verification_result]    Verified
    Should Be Equal    ${result}[next_action]    PROCEED_TO_FRAUD_INVESTIGATION

DT-02 Rule 2 - Documents Present But Identity Does Not Match
    ${docs}=    Create Dictionary    government_id=${True}    signed_dispute_form=${True}
    ${result}=    Verify Identity    CUST_001    ${docs}    ${False}
    Should Be Equal    ${result}[verification_result]    Not Verified
    Should Be Equal    ${result}[next_action]    CLOSE_CASE_IDENTITY_FAILURE

DT-02 Rule 3 - Missing Documents Triggers Document Request
    ${docs}=    Create Dictionary    government_id=${True}    signed_dispute_form=${False}
    ${result}=    Verify Identity    CUST_001    ${docs}    ${False}
    Should Be Equal    ${result}[verification_result]    Incomplete
    Should Be Equal    ${result}[next_action]    REQUEST_IDENTITY_DOCUMENTS

DT-02 Rule 4 - Timer Expired Generates Closure Notice
    ${result}=    Generate Closure Notice
    ...    CUST_001
    ...    14-day timer expired - no documents received
    Should Be Equal    ${result}[action]    GENERATE_CLOSURE_NOTICE

DT-02 Rule 5 - Wait State Timer Not Yet Reached
    [Documentation]    Timer not reached - workflow waits. No action taken.
    Log    Wait state: timer active, no documents received yet - workflow pauses