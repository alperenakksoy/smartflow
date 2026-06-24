*** Settings ***
Documentation     Continuous polling loop - Robot Framework monitors the queue
...               and routes complaints through RPA pipelines as they arrive.
...
...               This test:
...               1. Polls the backend queue every N seconds
...               2. For each pending complaint:
...                  - Calls adapter.process_llm_output()
...                  - Adapter handles compliance checks + branch routing
...                  - Updates queue status to COMPLETE
...
...               Usage:
...                 robot --test "Monitor And Route Continuously" tests/monitor_and_route.robot
Library           ../keywords/queue_poller.py
Library           Collections
Library           String
Library           DateTime

*** Variables ***
# Poll interval in seconds
${POLL_INTERVAL}    5
# Max complaints to process per poll
${BATCH_SIZE}       5
# Timeout for the full run (0 = run indefinitely until stopped)
${RUN_TIMEOUT}      0

*** Test Cases ***
Monitor And Route Continuously
    [Documentation]    Main polling loop - runs indefinitely or until timeout.
    ...                Processes complaints as they arrive in the queue.
    Log    Starting RPA queue polling loop...
    Log    Poll interval: ${POLL_INTERVAL}s, batch size: ${BATCH_SIZE}

    ${start_time}=    Get Current Date    result_format=timestamp

    FOR    ${iteration}    IN RANGE    1    999999
        Log    ═══════════════════════════════════════════════════
        Log    Poll iteration ${iteration}
        Log    ═══════════════════════════════════════════════════

        # Check timeout
        ${now}=    Get Current Date    result_format=timestamp
        ${elapsed}=    Subtract Date From Date    ${now}    ${start_time}    result_format=number
        Run Keyword If    ${RUN_TIMEOUT} > 0 and ${elapsed} > ${RUN_TIMEOUT}
        ...    Exit For Loop

        # Poll for pending complaints
        ${pending}=    Get Pending Complaints From Queue    ${BATCH_SIZE}
        ${pending_count}=    Get Length    ${pending}
        Log    Found ${pending_count} pending complaints

        # Process each complaint
        FOR    ${complaint}    IN    @{pending}
            Log    ────────────────────────────────────────────────
            Log    Processing complaint ID: ${complaint}[complaint_id]
            Log    ────────────────────────────────────────────────

            # Mark as PROCESSING to avoid double-processing
            Mark Complaint Processing    ${complaint}[complaint_id]

            # Process through adapter (handles all routing logic)
            ${rpa_result}=    Process Complaint Through Adapter
            ...    ${complaint}[complaint_id]
            ...    ${complaint}[llm_output]
            ...    ${complaint}[narrative]

            Log    Adapter result: ${rpa_result}

            # Mark complete in queue with result
            Mark Complaint Complete
            ...    ${complaint}[complaint_id]
            ...    ${rpa_result}
        END

        # Get queue status for logging
        ${stats}=    Get Queue Status
        Log    Queue status: ${stats}

        # Sleep before next poll
        Log    Sleeping for ${POLL_INTERVAL} seconds...
        Sleep    ${POLL_INTERVAL}s
    END


*** Keywords ***
Get Pending Complaints From Queue
    [Arguments]    ${limit}=5
    [Documentation]    Fetch next N pending complaints from backend queue.
    ${complaints}=    Get Pending Complaints    ${limit}
    RETURN    ${complaints}


Process Complaint Through Adapter
    [Arguments]    ${complaint_id}    ${llm_output}    ${narrative}
    [Documentation]    Call adapter.process_llm_output() to route complaint.
    ...                Adapter handles: compliance checks, branch routing, fallback to human review.
    ${result}=    Process Complaint Through Adapter    ${complaint_id}    ${llm_output}    ${narrative}
    RETURN    ${result}


Mark Complaint Processing
    [Arguments]    ${complaint_id}
    [Documentation]    Update queue status to PROCESSING.
    Mark Processing    ${complaint_id}
    Log    Marked complaint ${complaint_id} as PROCESSING


Mark Complaint Complete
    [Arguments]    ${complaint_id}    ${rpa_result}
    [Documentation]    Update queue status to COMPLETE with RPA result.
    Mark Complete    ${complaint_id}    ${rpa_result}
    Log    Marked complaint ${complaint_id} as COMPLETE


Get Queue Status
    [Documentation]    Get current queue statistics.
    ${stats}=    Get Queue Statistics
    RETURN    ${stats}