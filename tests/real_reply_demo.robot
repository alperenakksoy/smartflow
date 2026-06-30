*** Settings ***
Documentation     REAL round-trip demo - two phases, run separately:
...
...               PHASE 1 (run first): Sends a real email via Gmail
...               SMTP to your TEST_RECIPIENT_EMAIL inbox, requesting
...               missing Consumer ID for a complaint.
...
...               >>> AFTER PHASE 1: go to that inbox and manually
...               reply to the email. In your reply body, include a
...               line like:
...                   Consumer ID: CONS-77342
...               (Gmail will keep "Complaint <id>" in the subject
...               automatically via "Re: ...")
...
...               PHASE 2 (run after you've replied): Polls that real
...               inbox via IMAP, finds your reply, extracts the
...               Consumer ID, and resumes the complaint through the
...               full pipeline (DT-01 -> DT-03 -> LLM gate -> DT-05).
...
...               Requires environment variables:
...                 GMAIL_ADDRESS, GMAIL_APP_PASSWORD   (sending account)
...                 TEST_RECIPIENT_EMAIL                (the inbox acting
...                                                       as "consumer")
...                 SUPPORT_IMAP_EMAIL                  (same as
...                                                       TEST_RECIPIENT_EMAIL)
...                 SUPPORT_IMAP_APP_PASSWORD           (App Password for
...                                                       THAT account -
...                                                       generate one the
...                                                       same way as the
...                                                       sending account's)
Library           ../keywords/intake_keywords.py
Library           ../keywords/adapter.py
Library           ../keywords/resume_after_reply.py
Library           Collections

*** Variables ***
${COMPLAINT_ID}       99999301

*** Tasks ***
Phase 1 - Send Real Missing Information Request
    [Documentation]    Run this first. Sends a REAL email via Gmail
    ...                SMTP. After this completes, go reply to it
    ...                manually before running Phase 2.
    Log To Console    \n=== PHASE 1: Sending real missing-info request ===

    ${complaint}=    Create Dictionary
    ...    id=${COMPLAINT_ID}    consumer_email=test.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${False}
    ...    complaint_type_identified=${True}    account_number_present=${True}

    ${validation}=    Validate Complaint Intake    ${complaint}
    Should Be Equal    ${validation}[next_action]    REQUEST_MISSING_INFORMATION

    ${outcome}=    Request Missing Information
    ...    ${COMPLAINT_ID}    ${validation}[missing_fields]    test.consumer@example.com
    Should Be Equal    ${outcome}[email_result][status]    SENT

    Log To Console    Email sent! Check your TEST_RECIPIENT_EMAIL inbox.
    Log To Console    Subject will contain: "Complaint ${COMPLAINT_ID}"
    Log To Console    \n>>> NOW GO REPLY TO THAT EMAIL <<<
    Log To Console    In your reply body, write: Consumer ID: CONS-77342
    Log To Console    Then run Phase 2 below.

Phase 2 - Poll Real Inbox And Resume Pipeline
    [Documentation]    Run this AFTER you've manually replied to the
    ...                Phase 1 email. Polls the real inbox via IMAP,
    ...                finds your reply, and resumes the pipeline.
    Log To Console    \n=== PHASE 2: Polling real inbox for your reply ===

    ${results}=    Poll And Resume All Replies    ${COMPLAINT_ID}
    ${num_results}=    Get Length    ${results}
    Should Be True    ${num_results} >= 1
    ${resume_result}=    Get From List    ${results}    0
    Should Be True    ${resume_result}[resumed]

    Log To Console    \nReply found and parsed successfully!
    Log To Console    Complaint now complete - continuing through pipeline...

    ${llm_output}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${False}    legal_threat=${False}
    ...    dispute_raised=${False}    communication_channel=phone
    ...    debt_status=already_paid
    ...    combined_confidence=${0.89}    decision=AUTO_PROCESS
    ...    decision_reason=Consumer provided missing info via real email reply

    ${result}=    Process Llm Output    ${resume_result}[complaint_id]    ${llm_output}    test.consumer@example.com
    Log To Console    [DT-03] Compliance flags: ${result}[compliance_result][fired_flags]
    Log To Console    [LLM GATE] Decision: ${result}[decision]
    Log To Console    [ROUTING] Branch executed: ${result}[branch_executed]

    ${branch_result}=    Set Variable    ${result}[branch_result]
    Log To Console    [DT-05] Verification: ${branch_result}[verification_result]
    Log To Console    [DT-05] Action: ${branch_result}[final_outcome][action]

    Log To Console    \n=== FULL REAL ROUND TRIP COMPLETE ===
    Log To Console    Real email sent -> Real human reply -> Real IMAP poll -> Pipeline resumed
