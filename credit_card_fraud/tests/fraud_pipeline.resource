*** Settings ***
Library    ../keywords/intake_keywords.py
Library    ../keywords/identification_keywords.py
Library    ../keywords/transaction_keywords.py
Library    ../keywords/fraud_investigation_keywords.py
Library    ../keywords/database_keywords.py
Library    ../output/case_result.py
Library    Collections
Library    String
Library    Process



*** Keywords ***
Run Fraud Decision Pipeline
    ${id_result}=    Run Process    py    .\\scripts\\complaint_id_generator.py    stdout=True
    ${complaint_id}=    Strip String    ${id_result.stdout}

    ${customer_id}=    Set Variable    CUST_E2E_001
    ${card_number}=    Set Variable    4111000011110001

    ${customer_intake}=    Create Dictionary
    ...    complaint_id=${complaint_id}
    ...    consumer_id=${customer_id}
    ...    account_number=${card_number}
    ...    card_number=${card_number}
    ...    narrative=My card was stolen and used fraudulently at multiple locations
    ...    complaint_type=fraud

    ${intake}=    Route Complaint    ${customer_intake}
    Should Be Equal    ${intake}[next_action]    PROCEED_TO_IDENTIFICATION

    ${docs}=    Create Dictionary
    ...    government_id=${True}
    ...    signed_dispute_form=${True}

    ${identity}=    Verify Identity    ${customer_id}    ${docs}    ${True}
    Should Be Equal    ${identity}[next_action]    PROCEED_TO_FRAUD_INVESTIGATION

    &{tx1}=    Create Dictionary
    ...    date=2025-06-10
    ...    merchant=Unknown Vendor
    ...    amount=800.00
    ...    location=Paris

    &{tx2}=    Create Dictionary
    ...    date=2025-06-10
    ...    merchant=Online Store X
    ...    amount=1200.00
    ...    location=Amsterdam

    @{txs}=    Create List    ${tx1}    ${tx2}

    ${tx_info}=    Create Dictionary
    ...    transactions_provided=${True}
    ...    transactions=${txs}

    ${tx_result}=    Retrieve Disputed Transactions    ${customer_id}    ${tx_info}
    Should Be Equal    ${tx_result}[next_action]    PROCEED_TO_FRAUD_INVESTIGATION

    ${case_data}=    Create Dictionary
    ...    multiple_transactions=${True}
    ...    total_amount=${2000.00}
    ...    card_reported_lost_stolen=${True}
    ...    location_matches_profile=${False}
    ...    high_risk_merchant=${True}

    ${scoring}=    Calculate Fraud Score    ${case_data}
    Should Be Equal As Integers    ${scoring}[fraud_score]    100

    ${outcome}=    Determine Fraud Outcome
    ...    complaint_id=${complaint_id}
    ...    fraud_score=${scoring}[fraud_score]
    ...    total_amount=${2000.00}
    ...    card_compromised=${True}

    Should Be Equal    ${outcome}[resolution_action]    PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT

    ${block}=    Block Card And Issue Replacement    ${customer_id}
    Should Be Equal    ${block}[status]    CARD_BLOCKED_REPLACEMENT_ISSUED

    ${final_result}=    Create Dictionary
    ...    complaint_id=${complaint_id}
    ...    customer_id=${customer_id}
    ...    card_number=${customer_intake}[card_number]
    ...    fraud_score=${scoring}[fraud_score]
    ...    decision=Fraud Confirmed
    ...    resolution_action=${outcome}[resolution_action]
    ...    total_amount=${2000.00}
    ...    card_compromised=${True}
    ...    card_status=${block}[status]
    ...    block_card=${True}
    ...    replacement_card=${True}
    ...    refund_required=${True}
    ...    case_status=CLOSED

    Save Case Result    ${final_result}