*** Settings ***
Library    ../keywords/credit_card_workflow.py


*** Test Cases ***
Process Complaint Using Decision Table
    ${result}=    Apply Credit Card Decision Table
    ...    COMP_001
    ...    credit_card
    ...    unauthorized_transaction
    ...    fraud
    ...    Customer says transaction was unauthorized and not made by them.
    ...    0.92

    Log    ${result}


*** Keywords ***
Apply Credit Card Decision Table
    [Arguments]    ${complaint_id}    ${product}    ${issue}    ${sub_issue}    ${narrative}    ${confidence}

    ${result}=    Run Credit Card Workflow
    ...    ${complaint_id}
    ...    ${product}
    ...    ${issue}
    ...    ${narrative}
    ...    ${confidence}

    RETURN    ${result}