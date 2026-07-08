*** Settings ***
Library    SeleniumLibrary
Library    OperatingSystem
Library    Collections
Library    ../keywords/file_url_keywords.py

*** Variables ***
${RESULT_FILE}       output/case_result.json
${BROWSER}           Chrome

*** Keywords ***
Update Bank Portal
    ${json}=    Get File    ${RESULT_FILE}
    ${case}=    Evaluate    json.loads('''${json}''')    json

    ${complaint_id}=    Get From Dictionary    ${case}    complaint_id
    ${fraud_score}=     Get From Dictionary    ${case}    fraud_score
    ${decision}=        Get From Dictionary    ${case}    decision

    ${bank_portal_url}=    Get Local File Url    ${CURDIR}/../bank_portal.html
    Go To    ${bank_portal_url}
    Wait Until Page Contains Element    id=complaintId    10s
    Sleep    1.5s

    Clear Element Text    id=complaintId
    Input Text    id=complaintId    ${complaint_id}
    Sleep    1.5s

    Clear Element Text    id=fraudScore
    Input Text    id=fraudScore    ${fraud_score}
    Sleep    1.5s

    Select From List By Label    id=decision      ${decision}
    Select From List By Label    id=caseStatus    Closed
    Sleep    1.5s
    
    Click Button    id=saveCaseBtn
    Sleep    6s
