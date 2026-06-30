*** Settings ***
Documentation     DEMO: Proves automation, not manual triggering.
...               Five synthetic complaints are looped through. The
...               system decides FOR EACH ONE, based only on its data,
...               whether to send a "request missing information" email.
...               You set GMAIL_ADDRESS / TEST_RECIPIENT_EMAIL ONCE before
...               running - you do NOT touch email addresses per complaint.
...               Requires GMAIL_ADDRESS, GMAIL_APP_PASSWORD,
...               TEST_RECIPIENT_EMAIL set as environment variables.
Library           ../keywords/intake_keywords.py
Library           Collections

*** Test Cases ***
Automatically Process A Batch Of Complaints - Only Incomplete Ones Get Emailed
    [Documentation]    Five complaints, three different outcomes. No
    ...                human decides per-complaint whether to email -
    ...                the loop below is the entire "system", and it
    ...                makes that call on its own each time.

    # Complaint 1: complete - should NOT trigger any email
    ${c1}=    Create Dictionary
    ...    id=COMPLAINT_001
    ...    consumer_email=john.smith@example.com
    ...    narrative_present=${True}
    ...    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${True}

    # Complaint 2: missing consumer ID - SHOULD trigger an email
    ${c2}=    Create Dictionary
    ...    id=COMPLAINT_002
    ...    consumer_email=alice.consumer@example.com
    ...    narrative_present=${True}
    ...    consumer_id_provided=${False}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${True}

    # Complaint 3: complete - should NOT trigger any email
    ${c3}=    Create Dictionary
    ...    id=COMPLAINT_003
    ...    consumer_email=robert.jones@example.com
    ...    narrative_present=${True}
    ...    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${True}

    # Complaint 4: missing consumer ID - SHOULD trigger an email
    ${c4}=    Create Dictionary
    ...    id=COMPLAINT_004
    ...    consumer_email=bob.consumer@example.com
    ...    narrative_present=${True}
    ...    consumer_id_provided=${False}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${True}

    # Complaint 5: missing narrative - rejected, NOT an email case
    ${c5}=    Create Dictionary
    ...    id=COMPLAINT_005
    ...    consumer_email=mary.johnson@example.com
    ...    narrative_present=${False}
    ...    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}
    ...    account_number_present=${True}

    @{complaints}=    Create List    ${c1}    ${c2}    ${c3}    ${c4}    ${c5}

    ${emails_sent}=    Set Variable    ${0}
    ${emails_skipped}=    Set Variable    ${0}

    FOR    ${complaint}    IN    @{complaints}
        ${validation}=    Validate Complaint Intake    ${complaint}

        IF    '${validation}[next_action]' == 'REQUEST_MISSING_INFORMATION'
            Log To Console    \n${complaint}[id]: INCOMPLETE - sending email automatically...
            ${outcome}=    Request Missing Information    ${complaint}[id]    ${validation}[missing_fields]    ${complaint}[consumer_email]
            Should Be Equal    ${outcome}[email_result][status]    SENT
            Log To Console    ${complaint}[id]: would email -> ${complaint}[consumer_email] (resolved automatically, per-consumer)
            Log To Console    ${complaint}[id]: actually delivered to test mailbox -> ${outcome}[email_result][actual_recipient]
            ${emails_sent}=    Evaluate    ${emails_sent} + 1
        ELSE
            Log To Console    \n${complaint}[id]: ${validation}[validation_result] -> no email needed, skipped automatically
            ${emails_skipped}=    Evaluate    ${emails_skipped} + 1
        END
    END

    Log To Console    \n=== Batch Run Summary ===
    Log To Console    Complaints processed: 5
    Log To Console    Emails automatically sent: ${emails_sent}
    Log To Console    Complaints skipped (no email needed): ${emails_skipped}

    Should Be Equal As Integers    ${emails_sent}    2
    Should Be Equal As Integers    ${emails_skipped}    3
