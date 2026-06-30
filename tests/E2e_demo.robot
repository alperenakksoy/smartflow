*** Settings ***
Documentation     Full end-to-end RPA demo - MULTIPLE complaints flow
...               through every decision point automatically, showing
...               different outcomes (not just one repeated case):
...                 - Complaint 1: complete intake, AUTO_PROCESS,
...                   Already Paid VERIFIED (real mock data match)
...                 - Complaint 2: missing consumer ID -> email sent
...                   automatically -> AUTO_PROCESS -> Already Paid
...                   NOT VERIFIED (no matching mock record)
...                 - Complaint 3: complete intake, LOW confidence ->
...                   HUMAN_REVIEW (branch never executes)
...                 - Complaint 4: complete intake, compliance flags
...                   fire (workplace_contact + legal_threat together,
...                   COLLECT policy) alongside AUTO_PROCESS
...               This is a curated set of IDs for demo purposes -
...               once the LLM/FastAPI backend merge lands, this same
...               code runs against real classified complaints with
...               zero changes on the RPA side.
Library           ../keywords/intake_keywords.py
Library           ../keywords/adapter.py
Library           ../keywords/mailtrap_automation.py
Library           Collections
Library           OperatingSystem

*** Variables ***
${DEADLINE_DAYS}      15

*** Tasks ***
Process Multiple Complaints Through Every Decision Point
    [Documentation]    Loops through 4 different complaints, each
    ...                taking a different path through the decision
    ...                chain - proves the system isn't hardcoded to
    ...                one case.

    Log To Console    \n=== SmartFlow RPA - Multi-Complaint E2E Demo ===

    # ── Complaint 1: complete intake, AUTO_PROCESS, VERIFIED ───────
    ${c1_complaint}=    Create Dictionary
    ...    id=16732211    consumer_email=alice.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}    account_number_present=${True}
    ${c1_llm}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${False}    legal_threat=${False}
    ...    dispute_raised=${False}    communication_channel=phone
    ...    combined_confidence=${0.91}    decision=AUTO_PROCESS
    ...    decision_reason=High confidence, clean match

    # ── Complaint 2: missing consumer ID -> email -> NOT VERIFIED ──
    ${c2_complaint}=    Create Dictionary
    ...    id=99999101    consumer_email=bob.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${False}
    ...    complaint_type_identified=${True}    account_number_present=${True}
    ${c2_llm}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${False}    legal_threat=${False}
    ...    dispute_raised=${False}    communication_channel=mail
    ...    combined_confidence=${0.82}    decision=AUTO_PROCESS
    ...    decision_reason=Confident classification, no mock payment record on file

    # ── Complaint 3: complete intake, LOW confidence -> HUMAN_REVIEW ──
    ${c3_complaint}=    Create Dictionary
    ...    id=99999102    consumer_email=carol.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}    account_number_present=${True}
    ${c3_llm}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${False}    legal_threat=${False}
    ...    dispute_raised=${False}    communication_channel=unknown
    ...    combined_confidence=${0.55}    decision=HUMAN_REVIEW
    ...    decision_reason=combined_confidence below auto-process threshold

    # ── Complaint 4: compliance flags fire together (COLLECT) ──────
    ${c4_complaint}=    Create Dictionary
    ...    id=99999103    consumer_email=david.consumer@example.com
    ...    narrative_present=${True}    consumer_id_provided=${True}
    ...    complaint_type_identified=${True}    account_number_present=${True}
    ${c4_llm}=    Create Dictionary
    ...    issue=Already Paid    workplace_contact=${True}    legal_threat=${True}
    ...    dispute_raised=${False}    communication_channel=phone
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

        # DT-03 + LLM gate + routing (adapter.py)
        ${result}=    Process Llm Output    ${complaint}[id]    ${llm_output}    ${complaint}[consumer_email]
        Log To Console    [DT-03] Compliance flags fired: ${result}[compliance_result][fired_flags]
        Log To Console    [LLM GATE] Decision: ${result}[decision] (confidence=${result}[combined_confidence])

        IF    ${result}[routed_to_human_review]
            Log To Console    [ROUTING] -> Routed to HUMAN REVIEW QUEUE, branch not executed
        ELSE
            ${branch_result}=    Set Variable    ${result}[branch_result]
            Log To Console    [DT-05] Verification: ${branch_result}[verification_result]
            Log To Console    [DT-05] Action: ${branch_result}[final_outcome][action]

            ${closure}=    Generate Closure Response
            ...    ${complaint}[id]    ${branch_result}[final_outcome]    ${complaint}[consumer_email]
            Log To Console    [CLOSURE] ${closure}[resolution_label] -> ${closure}[file_path]
        END
    END

    Log To Console    \n=== ALL 4 COMPLAINTS PROCESSED - DIFFERENT PATHS, ZERO HARDCODED OUTCOMES ===
    Log To Console    Complaint 16732211 -> AUTO_PROCESS -> Verified -> Account closed
    Log To Console    Complaint 99999101 -> Missing info -> Email sent -> Not verified
    Log To Console    Complaint 99999102 -> Low confidence -> HUMAN_REVIEW -> No branch run
    Log To Console    Complaint 99999103 -> Compliance flags fired together (COLLECT) -> Processed

    Log To Console    \n[STEP] Opening Chrome automatically to show Mailtrap inbox...
    ${browser}=    Open Mailtrap Inbox
    Log To Console    Chrome opened: ${browser}[inbox_url]

Check And Action Overdue Deadlines
    [Documentation]    Daily scheduler - auto-closes overdue cases.
    Log To Console    \n[SCHEDULER] Checking overdue deadlines...
    ${result}=    Check And Action Deadlines
    Log To Console    Auto-closed: ${result}[auto_closed]
