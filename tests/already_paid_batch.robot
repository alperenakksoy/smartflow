*** Settings ***
Documentation     Batch-processes every complaint in the real mock payment
...               records file (output of build_mock_data_v2.py, which is
...               grounded in the actual 133 IDs from classify.py + DT-1's
...               real run on the full 6,000-row dataset) through the
...               Already Paid BPMN branch, end to end.
Library           ../keywords/already_paid_keywords.py
Library           OperatingSystem
Library           Collections

*** Variables ***
${MOCK_PAYMENT_RECORDS}    ${CURDIR}/../output/mock_payment_records.csv
${RESULTS_OUTPUT}          ${CURDIR}/../output/robot_batch_results.csv

*** Tasks ***
Process All Already Paid Complaints Through Full Branch
    [Documentation]    Reads every complaint_id from the mock payment
    ...                records CSV and runs the complete Already Paid
    ...                branch (3 lookups + gateway + terminal action) for
    ...                each one, writing a results CSV for review.
    @{complaint_ids}=    Read Complaint Ids From Csv    ${MOCK_PAYMENT_RECORDS}
    ${total}=    Get Length    ${complaint_ids}
    Log To Console    \nLoaded ${total} complaint IDs to process

    ${verified_count}=    Set Variable    ${0}
    ${not_verified_count}=    Set Variable    ${0}
    ${ambiguous_count}=    Set Variable    ${0}

    ${header}=    Set Variable    complaint_id,verification_result,final_action\n
    Create File    ${RESULTS_OUTPUT}    ${header}

    FOR    ${complaint_id}    IN    @{complaint_ids}
        ${result}=    Run Already Paid Branch    ${complaint_id}
        ${verification}=    Set Variable    ${result}[verification_result]
        ${action}=    Set Variable    ${result}[final_outcome][action]

        ${line}=    Catenate    SEPARATOR=,    ${complaint_id}    ${verification}    ${action}
        Append To File    ${RESULTS_OUTPUT}    ${line}\n

        IF    '${verification}' == 'verified'
            ${verified_count}=    Evaluate    ${verified_count} + 1
        ELSE IF    '${verification}' == 'not_verified'
            ${not_verified_count}=    Evaluate    ${not_verified_count} + 1
        ELSE
            ${ambiguous_count}=    Evaluate    ${ambiguous_count} + 1
        END
    END

    Log To Console    \n=== Already Paid Branch - Batch Run Summary ===
    Log To Console    Total processed: ${total}
    Log To Console    Verified (collection stopped): ${verified_count}
    Log To Console    Not verified (marked outstanding): ${not_verified_count}
    Log To Console    Ambiguous (routed to human review): ${ambiguous_count}
    Log To Console    Results written to: ${RESULTS_OUTPUT}

    Should Be Equal As Integers    ${total}    133
