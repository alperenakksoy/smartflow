*** Settings ***
Documentation     Full integrated credit card fraud pipeline for ONE complaint.
...               Loads one complaint from group_A.csv, runs the complete
...               workflow (intake, email loops, fraud scoring, resolution),
...               then updates the bank portal, card management, and refund
...               system via Selenium - but only for fraud cases that reach
...               a resolution.
...
...               Run one complaint at a time:
...                 py -m robot --variable INDEX:0 tests\full_pipeline_demo.robot
...                 py -m robot --variable INDEX:1 tests\full_pipeline_demo.robot
...
...               Environment variables required (set before running):
...                 GMAIL_ADDRESS, GMAIL_APP_PASSWORD, TEST_RECIPIENT_EMAIL,
...                 EMAIL_TIMEOUT_SECONDS

Library           ../resources/pipeline_keywords.py
Library           SeleniumLibrary
Library           OperatingSystem
Library           Collections
Resource          ./bank_portal.robot
Resource          ./card_management.robot
Resource          ./refund_system.robot

*** Variables ***
${INDEX}          0
${RESULT_FILE}    output/case_result.json

*** Test Cases ***
Run Full Pipeline For One Complaint
    # Run the Python pipeline (intake, emails, scoring, resolution)
    ${result}=    Process One Credit Card Complaint    ${INDEX}

    Log    Pipeline result: ${result}[message]

    # Only continue to browser steps for fraud cases that resolved
    IF    not ${result}[run_browser]
        Log    No browser update needed for this complaint (${result}[result]).
        Pass Execution    Complaint handled without browser steps: ${result}[message]
    END

    # Open browser once for all three system updates
    Open Browser    about:blank    Chrome
    Maximize Browser Window

    # Bank portal is always updated for a resolved fraud case
    Update Bank Portal

    # Read the JSON to decide which other systems to update
    ${json}=    Get File    ${RESULT_FILE}
    ${case}=    Evaluate    json.loads('''${json}''')    json

    ${block_card}=       Get From Dictionary    ${case}    block_card
    ${refund_required}=  Get From Dictionary    ${case}    refund_required

    # Card management - only if card is to be blocked
    IF    ${block_card}
        Update Card Management
    END

    # Refund system - only if a refund is required
    IF    ${refund_required}
        Update Refund System
    END

    Sleep    3s
    Close Browser

    Log    Complaint ${result}[complaint_id] fully processed: ${result}[result]
