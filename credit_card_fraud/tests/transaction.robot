*** Settings ***
Library    ../keywords/transaction_keywords.py
Library    ../keywords/database_keywords.py
Library    Collections
Library    ../keywords/intake_keywords.py

Suite Setup    Setup Fraud Database

*** Test Cases ***
DT-03 Rule 1 - Transactions Provided Proceeds To Investigation
    &{tx1}=    Create Dictionary    date=2025-06-01    merchant=Amazon    amount=250.00    location=Berlin
    @{transactions}=    Create List    ${tx1}
    ${tx_info}=    Create Dictionary    transactions_provided=${True}    transactions=${transactions}
    ${result}=    Retrieve Disputed Transactions    CUST_001    ${tx_info}
    Should Be Equal    ${result}[retrieval_result]    Retrieved
    Should Be Equal    ${result}[next_action]    PROCEED_TO_FRAUD_INVESTIGATION

DT-03 Rule 2 - No Transactions Triggers Information Request
    @{empty}=       Create List
    ${tx_info}=    Create Dictionary    transactions_provided=${False}    transactions=${empty}
    ${result}=    Retrieve Disputed Transactions    CUST_001    ${tx_info}
    Should Be Equal    ${result}[retrieval_result]    Not Provided
    Should Be Equal    ${result}[next_action]    REQUEST_TRANSACTION_INFORMATION


DT-03 Rule 3 - Timer Expired Generates Closure Notice
    ${result}=    Generate Closure Notice
    ...    CUST_001
    ...    14-day timer expired - no transaction information received
    Should Be Equal    ${result}[action]    GENERATE_CLOSURE_NOTICE

DT-03 Rule 4 - Wait State Timer Not Yet Reached
    [Documentation]    Timer not reached - workflow waits. No action taken.
    Log    Wait state: timer active, no transactions received yet - workflow pauses