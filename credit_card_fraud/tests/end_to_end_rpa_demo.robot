*** Settings ***
Library    SeleniumLibrary
Library    OperatingSystem
Library    Collections
Library    Process

Resource    ./fraud_pipeline.resource
Resource    ./bank_portal.robot
Resource    ./card_management.robot
Resource    ./refund_system.robot


*** Variables ***
${RESULT_FILE}    output/case_result.json


*** Test Cases ***
Run Complete Credit Card Fraud RPA Demo
    Setup Fraud Database
    Run Fraud Decision Pipeline

    Open Browser    about:blank    Chrome
    Maximize Browser Window

    Update Bank Portal

    ${json}=    Get File    ${RESULT_FILE}
    ${case}=    Evaluate    json.loads('''${json}''')    json

    ${block_card}=    Get From Dictionary    ${case}    block_card
    ${refund}=        Get From Dictionary    ${case}    refund_required

    IF    ${block_card}
        Update Card Management
    END

    IF    ${refund}
        Update Refund System
    END

    Generate Final Reports

    Sleep    20s
    Close Browser


*** Keywords ***
Generate Final Reports
    ${result}=    Run Process    py    .\\scripts\\generate_outputs.py    shell=True
    Log    ${result.stdout}
    Log    ${result.stderr}
    Should Be Equal As Integers    ${result.rc}    0