*** Settings ***
Library    ../keywords/fraud_investigation_keywords.py
Library    ../keywords/database_keywords.py
Library    Collections

Suite Setup    Setup Fraud Database

*** Test Cases ***
DT-04 All Rules Fire - Maximum Score 100
    ${case_data}=    Create Dictionary    multiple_transactions=${True}    total_amount=${1500.00}    card_reported_lost_stolen=${True}    location_matches_profile=${False}    high_risk_merchant=${True}
    ${result}=    Calculate Fraud Score    ${case_data}
    Should Be Equal As Integers    ${result}[fraud_score]    100

DT-04 No Rules Fire - Zero Score
    ${case_data}=    Create Dictionary    multiple_transactions=${False}    total_amount=${200.00}    card_reported_lost_stolen=${False}    location_matches_profile=${True}    high_risk_merchant=${False}
    ${result}=    Calculate Fraud Score    ${case_data}
    Should Be Equal As Integers    ${result}[fraud_score]    0

DT-05 Rule 1 - Automatic Refund
    ${result}=    Determine Fraud Outcome    complaint_id=CUST_001    fraud_score=${75}    total_amount=${500.00}    card_compromised=${False}
    Should Be Equal    ${result}[resolution_action]    AUTOMATIC_REFUND

DT-05 Rule 2 - Manager Approval
    ${result}=    Determine Fraud Outcome    complaint_id=CUST_001    fraud_score=${85}    total_amount=${1500.00}    card_compromised=${False}
    Should Be Equal    ${result}[resolution_action]    MANAGER_APPROVAL_AND_REFUND

DT-05 Rule 3 - Block Card And Issue Replacement
    ${result}=    Determine Fraud Outcome    complaint_id=CUST_001    fraud_score=${100}    total_amount=${2000.00}    card_compromised=${True}
    Should Be Equal    ${result}[resolution_action]    PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT

DT-05 Rule 4 - Reject Fraud Claim
    ${result}=    Determine Fraud Outcome    complaint_id=CUST_001    fraud_score=${50}    total_amount=${5000.00}    card_compromised=${True}
    Should Be Equal    ${result}[resolution_action]    REJECT_FRAUD_CLAIM

DT-05 Rule 1 Only - Lost Stolen Card Adds 30 Points
    ${case_data}=    Create Dictionary
    ...    multiple_transactions=${False}
    ...    total_amount=${200.00}
    ...    card_reported_lost_stolen=${True}
    ...    location_matches_profile=${True}
    ...    high_risk_merchant=${False}
    ${result}=    Calculate Fraud Score    ${case_data}
    Should Be Equal As Integers    ${result}[fraud_score]    30
    List Should Contain Value    ${result}[rules_fired]    CARD_REPORTED_LOST_STOLEN

DT-05 Rule 2 Only - High Amount Adds 20 Points
    ${case_data}=    Create Dictionary
    ...    multiple_transactions=${False}
    ...    total_amount=${1500.00}
    ...    card_reported_lost_stolen=${False}
    ...    location_matches_profile=${True}
    ...    high_risk_merchant=${False}
    ${result}=    Calculate Fraud Score    ${case_data}
    Should Be Equal As Integers    ${result}[fraud_score]    20
    List Should Contain Value    ${result}[rules_fired]    HIGH_TOTAL_AMOUNT

DT-06 Edge Case - Score Exactly 70 Is Rejected
    ${result}=    Determine Fraud Outcome
    ...    complaint_id=CUST_001
    ...    fraud_score=${70}
    ...    total_amount=${500.00}
    ...    card_compromised=${False}
    Should Be Equal    ${result}[outcome_rule]    RULE_4_REJECT
    Should Be Equal    ${result}[resolution_action]    REJECT_FRAUD_CLAIM