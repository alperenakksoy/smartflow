from resources import transaction_actions as ta
from robot.api.deco import keyword, library

@library(scope="GLOBAL")
class transaction_keywords:

    @keyword("Retrieve Disputed Transactions")
    def retrieve_disputed_transactions(self,
                                       complaint_id,
                                       transaction_info):

        return ta.retrieve_disputed_transactions(
            complaint_id,
            transaction_info
        )

    @keyword("Request Transaction Information")
    def request_transaction_information(self,
                                        complaint_id):

        return ta.request_transaction_information(
            complaint_id
        )