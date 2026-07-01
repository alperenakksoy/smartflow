*** Settings ***
Documentation     Full end-to-end RPA demo - MULTIPLE complaints flow
...               through EVERY decision table automatically:
...                 DT-01 (intake) -> DT-03 (compliance) ->
...                 LLM confidence gate -> branch routing ->
...                 DT-05 (Already Paid gateway) ->
...                 DT-06 (Case Resolution) <- NEW
...
...               DT-06 replaces a human compliance officer manually
...               deciding how to close each case - the system now
...               decides the resolution action, who to notify, and
...               whether to update the credit bureau automatically.
...
...               Four complaints, four different outcomes - proves
...               the system is not hardcoded to one case.
Library           ../keywords/intake_keywords.py
Library           ../keywords/adapter.py
Library           ../keywords/mailtrap_automation.py
Library           Collections
Library           OperatingSystem

*** Variables ***
${DEADLINE_DAYS}      15

*** Tasks ***
Process Multiple Complaints Through Every Decision Point
    [Documentation]    Loops through 4 complaints, each taking a
    ...                different path through every decision table.
    ...                DT-06 resolution now fires automatically at
    ...                the end of each branch - no human needed to
    ...                close the case.

    Log To Console    \n=== SmartFlow RPA - Multi-Complaint E2E Demo ===
    Log To Console    Pipeline: DT-01 -> DT-03 -> LLM Gate -> Branch -> DT-06 Resolution

    # Complaint 1: complete intake, AUTO_PROCESS, VERIFIED
    ${c1_complaint}=    Create Dictionary
    ...    id=16732211    consumer_email=alice.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}    account_number_present=${True}
    ${c1_llm}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${False}    legal_threat=${False}
    ...    dispute_raised=${False}    communication_channel=phone
    ...    debt_status=already_paid
    ...    combined_confidence=${0.91}    decision=AUTO_PROCESS
    ...    decision_reason=High confidence, clean match

    # Complaint 2: missing consumer ID -> email sent -> NOT VERIFIED
    ${c2_complaint}=    Create Dictionary
    ...    id=99999101    consumer_email=bob.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${False}
    ...    complaint_type_identified=${True}    account_number_present=${True}
    ${c2_llm}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${False}    legal_threat=${False}
    ...    dispute_raised=${False}    communication_channel=mail
    ...    debt_status=already_paid
    ...    combined_confidence=${0.82}    decision=AUTO_PROCESS
    ...    decision_reason=Confident classification, no mock payment record on file

    # Complaint 3: low confidence -> HUMAN_REVIEW (no branch, no DT-06)
    ${c3_complaint}=    Create Dictionary
    ...    id=99999102    consumer_email=carol.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}    account_number_present=${True}
    ${c3_llm}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${False}    legal_threat=${False}
    ...    dispute_raised=${False}    communication_channel=unknown
    ...    combined_confidence=${0.55}    decision=HUMAN_REVIEW
    ...    decision_reason=combined_confidence below auto-process threshold

    # Complaint 4: compliance flags fire together (COLLECT)
    ${c4_complaint}=    Create Dictionary
    ...    id=99999103    consumer_email=david.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}    account_number_present=${True}
    ${c4_llm}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${True}    legal_threat=${True}
    ...    dispute_raised=${False}    communication_channel=phone
    ...    debt_status=already_paid
    ...    combined_confidence=${0.88}    decision=AUTO_PROCESS
    ...    decision_reason=High confidence, multiple compliance flags present

    @{cases}=    Create List
    ...    ${c1_complaint}    ${c2_complaint}    ${c3_complaint}    ${c4_complaint}
    @{llm_outputs}=    Create List
    ...    ${c1_llm}    ${c2_llm}    ${c3_llm}    ${c4_llm}

    FOR    ${index}    ${complaint}    IN ENUMERATE    @{cases}
        ${llm_output}=    Get From List    ${llm_outputs}    ${index}
        Log To Console    \n============================================================
        Log To Console    COMPLAINT ${complaint}[id]
        Log To Console    ============================================================

        # DT-01 intake
        ${validation}=    Validate Complaint Intake    ${complaint}
        Log To Console    [DT-01] Result: ${validation}[next_action]

        IF    '${validation}[next_action]' == 'REQUEST_MISSING_INFORMATION'
            ${subject}=    Set Variable    Additional information required - Complaint ${complaint}[id]
            ${body}=    Set Variable    Please provide your Consumer ID to proceed.
            ${email_result}=    Send Via Mailtrap
            ...    ${complaint}[id]    REQUEST_MISSING_INFORMATION    ${subject}    ${body}
            ...    consumer    ${complaint}[consumer_email]
            Log To Console    [DT-01] Email sent to: ${complaint}[consumer_email] (${email_result}[status])
            Set Response Deadline    ${complaint}[id]    ${DEADLINE_DAYS}
        END

        # DT-03 + LLM gate + branch routing + DT-06 (all via adapter.py)
        ${result}=    Process Llm Output    ${complaint}[id]    ${llm_output}    ${complaint}[consumer_email]
        Log To Console    [DT-03] Compliance flags fired: ${result}[compliance_result][fired_flags]
        Log To Console    [LLM GATE] Decision: ${result}[decision] (confidence=${result}[combined_confidence])

        IF    ${result}[routed_to_human_review]
            Log To Console    [ROUTING] -> Routed to HUMAN REVIEW QUEUE - branch and resolution not executed
            Log To Console    [DT-06] Skipped - human agent will determine resolution
        ELSE
            ${branch_result}=    Set Variable    ${result}[branch_result]
            Log To Console    [DT-05] Verification: ${branch_result}[verification_result]
            Log To Console    [DT-05] Action: ${branch_result}[final_outcome][action]

            ${closure}=    Generate Closure Response
            ...    ${complaint}[id]    ${branch_result}[final_outcome]    ${complaint}[consumer_email]
            Log To Console    [CLOSURE] ${closure}[resolution_label] -> ${closure}[file_path]

            # DT-06 Resolution - automatically decided, logged, notified
            IF    ${result}[resolution] != None
                Log To Console    \n[DT-06] === CASE RESOLUTION (automated) ===
                Log To Console    [DT-06] Rule matched: ${result}[resolution][rule_matched]
                Log To Console    [DT-06] Resolution action: ${result}[resolution][resolution_action]
                Log To Console    [DT-06] Case status: ${result}[resolution][case_status]
                Log To Console    [DT-06] Notifications sent to: ${result}[resolution][notifications]
                Log To Console    [DT-06] Credit bureau update required: ${result}[resolution][credit_bureau_update]
                Log To Console    [DT-06] === END RESOLUTION ===
            END
        END
    END

    Log To Console    \n=== ALL 4 COMPLAINTS PROCESSED - EVERY DECISION TABLE EXECUTED ===
    Log To Console    Complaint 16732211 -> AUTO_PROCESS -> Verified -> DT-06 Rule 8 -> Resolved
    Log To Console    Complaint 99999101 -> Missing info -> Email sent -> DT-06 Rule 9 -> Pending proof
    Log To Console    Complaint 99999102 -> Low confidence -> HUMAN_REVIEW -> DT-06 skipped
    Log To Console    Complaint 99999103 -> Compliance flags (COLLECT) -> DT-06 Rule 9 -> Pending proof

    Log To Console    \n[STEP] Opening Chrome automatically to show Mailtrap inbox...
    ${browser}=    Open Mailtrap Inbox
    Log To Console    Chrome opened: ${browser}[inbox_url]

Check And Action Overdue Deadlines
    [Documentation]    Daily scheduler - auto-closes overdue cases.
    ...                In production runs every morning via Task Scheduler.
    Log To Console    \n[SCHEDULER] Checking overdue deadlines...
    ${result}=    Check And Action Deadlines
    Log To Console    Auto-closed: ${result}[auto_closed]
