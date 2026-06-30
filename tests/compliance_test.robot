*** Settings ***
Documentation     DT-03 Compliance Assessment (COLLECT hit policy) -
...               including a real email send for "Send consumer rights
...               notification". Requires GMAIL_ADDRESS,
...               GMAIL_APP_PASSWORD, and TEST_RECIPIENT_EMAIL to be set
...               as environment variables before running.
Library           ../keywords/compliance_keywords.py
Library           Collections

*** Test Cases ***
DT-03 Rule 1 - Workplace Contact Alone Fires Only That Flag
    ${ner}=    Create Dictionary
    ...    workplace_contact=${True}
    ...    legal_threat=${False}
    ...    dispute_raised=${False}
    ...    communication_channel=none
    ${flags}=    Evaluate Compliance Flags    ${ner}
    List Should Contain Value    ${flags}    FDCPA_WORKPLACE_CONTACT
    Length Should Be    ${flags}    1

DT-03 Rule 5 - No Flags Detected Means No Compliance Action
    ${ner}=    Create Dictionary
    ...    workplace_contact=${False}
    ...    legal_threat=${False}
    ...    dispute_raised=${False}
    ...    communication_channel=none
    ${flags}=    Evaluate Compliance Flags    ${ner}
    Length Should Be    ${flags}    0

DT-03 COLLECT Policy - Workplace Contact And Dispute Both Fire Together
    [Documentation]    Demonstrates COLLECT hit policy - two independent
    ...                rules (1 and 3) both fire for the same complaint,
    ...                unlike DT-01/DT-05's FIRST policy where only one
    ...                rule would win. This test actually sends an email
    ...                for the dispute rights notification.
    ${ner}=    Create Dictionary
    ...    workplace_contact=${True}
    ...    legal_threat=${False}
    ...    dispute_raised=${True}
    ...    communication_channel=none
    ${flags}=    Evaluate Compliance Flags    ${ner}
    List Should Contain Value    ${flags}    FDCPA_WORKPLACE_CONTACT
    List Should Contain Value    ${flags}    DISPUTE_RIGHTS_APPLICABLE
    Length Should Be    ${flags}    2

    ${result}=    Execute Compliance Actions    12556127    ${ner}
    Should Be Equal    ${result}[actions_executed][FDCPA_WORKPLACE_CONTACT]    COMPLIANCE_CASES_CREATED
    Should Be Equal
    ...    ${result}[actions_executed][DISPUTE_RIGHTS_APPLICABLE][email_result][status]
    ...    SENT
    Log    Email sent to: ${result}[actions_executed][DISPUTE_RIGHTS_APPLICABLE][email_result][actual_recipient]

DT-03 Rule 4 - Communication Channel Present AND Debt Already Paid Triggers Payment Verification
    [Documentation]    Updated per Alperen's fix - Rule 4 now requires BOTH
    ...                a communication channel AND debt_status=already_paid,
    ...                not channel alone (channel alone fired spurious
    ...                payment checks on every complaint).
    ${ner}=    Create Dictionary
    ...    workplace_contact=${False}
    ...    legal_threat=${False}
    ...    dispute_raised=${False}
    ...    communication_channel=phone
    ...    debt_status=already_paid
    ${flags}=    Evaluate Compliance Flags    ${ner}
    List Should Contain Value    ${flags}    VALIDATE_PAYMENT_RECORDS

    ${result}=    Execute Compliance Actions    5947459    ${ner}
    Should Be Equal    ${result}[actions_executed][VALIDATE_PAYMENT_RECORDS]    PAYMENT_REVIEW_TASKS_CREATED
