*** Settings ***
Library    SeleniumLibrary
Library    OperatingSystem
Library    Collections

*** Variables ***
${REFUND_URL}     file:///C:/Users/yinmi/Credit%20card%20fraud%20Rpa/refund_system.html
${RESULT_FILE}    output/case_result.json
${BROWSER}        Chrome

*** Keywords ***
Update Refund System
    ${json}=    Get File    ${RESULT_FILE}
    ${case}=    Evaluate    json.loads('''${json}''')    json

    ${complaint_id}=    Get From Dictionary    ${case}    complaint_id
    ${customer_id}=     Get From Dictionary    ${case}    customer_id
    ${amount}=          Get From Dictionary    ${case}    total_amount
    ${refund}=          Get From Dictionary    ${case}    refund_required

    Go To    ${REFUND_URL}
    Wait Until Page Contains Element    id=complaintId    10s

    Input Text    id=complaintId     ${complaint_id}
    Sleep    1.5s
    Input Text    id=customerId      ${customer_id}
    Sleep    1.5s
    ${card_number}=     Get From Dictionary    ${case}    card_number
    Input Text    id=cardNumber      ${card_number}
    Sleep    1.5s
    Input Text    id=refundAmount    ${amount}
    Sleep    1.5s
    
    IF    ${amount} > 1000
        Click Button    id=approvalBtn
        Sleep    3s
    END

    IF    ${refund}
        Click Button    id=processRefundBtn
        Sleep    3s
    END

    Click Button    id=saveRefundBtn
    Sleep    6s
