*** Settings ***
Library    ../keywords/intake_keywords.py
Library    ../keywords/identification_keywords.py
Library    ../keywords/transaction_keywords.py
Library    ../keywords/fraud_investigation_keywords.py
Library    ../keywords/database_keywords.py
Library    ../keywords/complaint_loader_keywords.py
Library    ../output/case_result.py
Library    Collections
Library    String
Library    Process



*** Keywords ***
Run Fraud Decision Pipeline
    [Documentation]    Runs the fraud decision pipeline for a REAL complaint
    ...    pulled live from complaints_queue (the table the LLM
    ...    classification layer writes to) instead of a hand-typed fixture.
    ...    Pass ${complaint_id} to target one specific complaint; leave it
    ...    empty to use the latest credit card complaint in the queue.
    [Arguments]    ${complaint_id}=${EMPTY}

    IF    "${complaint_id}" == "${EMPTY}"
        ${complaint}=    Load Latest Credit Card Complaint
    ELSE
        ${complaint}=    Load Credit Card Complaint By Id    ${complaint_id}
    END

    ${complaint_id}=    Set Variable    ${complaint}[complaint_id]
    ${customer_id}=    Set Variable    ${complaint}[consumer_id]
    # Card number is not part of the LLM output - it is collected from the
    # consumer via the completeness email loop in the live pipeline; here
    # we simulate that reply the same way the downstream doc/transaction
    # steps below simulate consumer replies.
    ${card_number}=    Set Variable    4111000011110001

    ${customer_intake}=    Create Dictionary
    ...    complaint_id=${complaint_id}
    ...    consumer_id=${customer_id}
    ...    account_number=${card_number}
    ...    card_number=${card_number}
    ...    narrative=${complaint}[narrative]
    ...    complaint_type=${complaint}[complaint_type]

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
    ...    card_number=${card_number}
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