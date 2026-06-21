*** Settings ***
Library    Collections
Library    OperatingSystem
Library    Process
Library    ${CURDIR}/../keywords/classify.py
Library    ${CURDIR}/../keywords/debt_collection_workflow.py

*** Variables ***
${OUTPUT_DIR}      output/
${LOG_FILE}        logs/evaluation_log.jsonl
${DB_PATH}         data/case_management.db

*** Test Cases ***
Process Single Complaint
    [Documentation]    End-to-end processing of one complaint from database
    Read Complaint From Queue
    Classify With Rules
    Run Workflow By Product
    Generate Acknowledgment
    Write Processing Log
    Mark Complaint As Processed
    Log    Complaint processed successfully

*** Keywords ***
Read Complaint From Queue
    Log    Reading complaint from database...

    ${result}=    Run Process    python    -c
    ...    import sqlite3, json; conn = sqlite3.connect("${DB_PATH}"); cur = conn.cursor(); cur.execute("SELECT complaint_id, complaint_narrative, product, issue FROM input_queue WHERE processed=0 ORDER BY complaint_id ASC LIMIT 1"); row = cur.fetchone(); conn.close(); print(json.dumps({"id": row[0], "narrative": row[1], "product": row[2], "issue": row[3]}))

    ${data}=    Evaluate    __import__('json').loads("""${result.stdout.strip()}""")

    Set Global Variable    ${COMPLAINT_ID}    ${data}[id]
    Set Global Variable    ${NARRATIVE}       ${data}[narrative]
    Set Global Variable    ${PRODUCT}         ${data}[product]
    Set Global Variable    ${ISSUE}           ${data}[issue]

    Log    Loaded: ${COMPLAINT_ID} | ${PRODUCT} | ${ISSUE}

Classify With Rules
    ${dept}=      Get Department    ${PRODUCT}    ${ISSUE}
    ${priority}=  Get Priority      ${PRODUCT}    ${ISSUE}

    Set Global Variable    ${DEPARTMENT}    ${dept}
    Set Global Variable    ${PRIORITY}      ${priority}

    Log    Classified -> ${DEPARTMENT} | ${PRIORITY}

Run Workflow By Product
    ${product_lower}=    Evaluate    "${PRODUCT}".lower()

    IF    'debt' in '${product_lower}'
        ${result}=    Run Debt Collection Workflow    ${COMPLAINT_ID}    ${PRODUCT}    ${ISSUE}    ${NARRATIVE}
    ELSE
        ${result}=    Create Dictionary    account_status=INCOMPLETE    sub_type=OTHER    resolution=Referred to human review.
    END

    Set Global Variable    ${WORKFLOW_RESULT}    ${result}
    Log    Workflow result: ${result}

Generate Acknowledgment
    Create Directory    ${OUTPUT_DIR}
    ${resolution}=    Get From Dictionary    ${WORKFLOW_RESULT}    resolution
    ${ack}=    Set Variable    Complaint ${COMPLAINT_ID} received. Routed to ${DEPARTMENT}. Priority: ${PRIORITY}. Resolution: ${resolution}. SLA: 5 business days.
    Create File    ${OUTPUT_DIR}ack_${COMPLAINT_ID}.txt    ${ack}
    Log    Acknowledgment created

Write Processing Log
    Create Directory    logs

    ${account_status}=    Get From Dictionary    ${WORKFLOW_RESULT}    account_status
    ${sub_type}=          Get From Dictionary    ${WORKFLOW_RESULT}    sub_type
    ${resolution}=        Get From Dictionary    ${WORKFLOW_RESULT}    resolution

    ${log_entry}=    Set Variable    {"complaint_id": "${COMPLAINT_ID}", "product": "${PRODUCT}", "department": "${DEPARTMENT}", "priority": "${PRIORITY}", "account_status": "${account_status}", "sub_type": "${sub_type}", "resolution": "${resolution}"}

    Append To File    ${LOG_FILE}    ${log_entry}\n
    Log    Log entry written

Mark Complaint As Processed
    Run Process    python    -c
    ...    import sqlite3; conn = sqlite3.connect("${DB_PATH}"); conn.execute("UPDATE input_queue SET processed=1 WHERE complaint_id=?", ("${COMPLAINT_ID}",)); conn.commit(); conn.close()

    Log    Complaint ${COMPLAINT_ID} marked as processed
