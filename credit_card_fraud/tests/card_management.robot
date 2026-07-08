*** Settings ***
Library    SeleniumLibrary
Library    OperatingSystem
Library    Collections

*** Variables ***
${CARD_URL}       file:///C:/Users/yinmi/Credit%20card%20fraud%20Rpa/card_management.html
${RESULT_FILE}    output/case_result.json
${BROWSER}        Chrome

*** Keywords ***
Update Card Management
    ${json}=    Get File    ${RESULT_FILE}
    ${case}=    Evaluate    json.loads('''${json}''')    json

    ${customer_id}=     Get From Dictionary    ${case}    customer_id
    ${card_number}=     Get From Dictionary    ${case}    card_number
    ${block_card}=      Get From Dictionary    ${case}    block_card
    ${replacement}=     Get From Dictionary    ${case}    replacement_card

    Go To    ${CARD_URL}
    Wait Until Page Contains Element    id=customerId    10s

    Input Text    id=customerId    ${customer_id}
    Sleep    1.5s

    Input Text    id=cardNumber    ${card_number}
    Sleep    1.5s

    IF    ${block_card}
        Click Button    id=blockCardBtn
        Sleep    2s
    END

    Sleep    3s

    IF    ${replacement}
        Click Button    id=replacementBtn
        Sleep    1.5s
    END

    Sleep    3s
    Click Button    id=saveBtn
    Sleep    6s
