*** Settings ***
Library    ../keywords/intake_keywords.py
Library    ../keywords/database_keywords.py
Library    Collections

Suite Setup    Setup Fraud Database

*** Test Cases ***
DT-01 Rule 1 - Complete Fraud Complaint Routes To Credit Card Dept
    ${complaint}=    Create Dictionary    consumer_id=CUST_001    narrative=I did not make this transaction, it was unauthorized    account_number=4111111111111111    complaint_type=fraud    disputed_transactions=${EMPTY}
    ${result}=    Route Complaint    ${complaint}
    Should Be Equal    ${result}[complaint_type]    FRAUD
    Should Be Equal    ${result}[routing_result]    Complete
    Should Be Equal    ${result}[next_action]    PROCEED_TO_IDENTIFICATION

DT-01 Rule 2 - Incomplete Fraud Complaint Triggers Information Request
    ${complaint}=    Create Dictionary    consumer_id=${EMPTY}    narrative=I did not make this charge, it was stolen    account_number=${EMPTY}    complaint_type=fraud
    ${result}=    Route Complaint    ${complaint}
    Should Be Equal    ${result}[routing_result]    Incomplete
    Should Be Equal    ${result}[next_action]    REQUEST_MISSING_INFORMATION
    List Should Contain Value    ${result}[missing_fields]    Consumer ID
    List Should Contain Value    ${result}[missing_fields]    Account number

DT-01 Rule 3 - Non-Fraud Complaint Routes To Other Department
    ${complaint}=    Create Dictionary    consumer_id=CUST_002    narrative=I was charged a late fee I did not expect    account_number=4222222222222222    complaint_type=billing
    ${result}=    Route Complaint    ${complaint}
    Should Be Equal    ${result}[complaint_type]    OTHER
    Should Be Equal    ${result}[next_action]    ROUTE_TO_OTHER_DEPARTMENT