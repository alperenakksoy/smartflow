*** Settings ***
Documentation     DT-01 Intake Validation - including a real email send
...               for the "Request missing information" Send Task.
...               Requires GMAIL_ADDRESS, GMAIL_APP_PASSWORD, and
...               TEST_RECIPIENT_EMAIL to be set as environment
...               variables before running, or the email-sending tests
...               will fail with EmailConfigError.
Library           ../keywords/intake_keywords.py
Library           Collections

*** Test Cases ***
DT-01 Rule 1 - Complete Complaint Proceeds To Classification
    ${complaint}=    Create Dictionary
    ...    narrative_present=${True}
    ...    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${True}
    ${result}=    Validate Complaint Intake    ${complaint}
    Should Be Equal    ${result}[validation_result]    Complete
    Should Be Equal    ${result}[next_action]    PROCEED_TO_LLM_CLASSIFICATION

DT-01 Rule 2 - Missing Narrative Is Rejected
    ${complaint}=    Create Dictionary
    ...    narrative_present=${False}
    ...    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${True}
    ${result}=    Validate Complaint Intake    ${complaint}
    Should Be Equal    ${result}[validation_result]    Rejected
    Should Be Equal    ${result}[next_action]    REJECT

DT-01 Rule 3 - Missing Consumer ID Triggers Real Email Send
    [Documentation]    This test actually sends an email via Gmail SMTP
    ...                to the configured test mailbox. Confirm
    ...                TEST_RECIPIENT_EMAIL is set to the professor's
    ...                test inbox before running, then check that inbox
    ...                to confirm delivery.
    ${complaint}=    Create Dictionary
    ...    narrative_present=${True}
    ...    consumer_id_provided=${False}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${True}
    ${validation}=    Validate Complaint Intake    ${complaint}
    Should Be Equal    ${validation}[next_action]    REQUEST_MISSING_INFORMATION

    ${outcome}=    Request Missing Information    16732211    ${validation}[missing_fields]
    Should Be Equal    ${outcome}[email_result][status]    SENT
    Log    Email sent to: ${outcome}[email_result][actual_recipient]

DT-01 Rule 4 - Missing Account Number Proceeds With Warning
    ${complaint}=    Create Dictionary
    ...    narrative_present=${True}
    ...    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${False}
    ${result}=    Validate Complaint Intake    ${complaint}
    Should Be Equal    ${result}[validation_result]    Incomplete (warning)
    Should Be Equal    ${result}[next_action]    PROCEED_WITH_WARNING
