from resources import fraud_investigation_actions as fia
from robot.api.deco import keyword, library

@library(scope="GLOBAL")
class fraud_investigation_keywords:

    @keyword("Retrieve Transaction Location")
    def retrieve_transaction_location(self,
                                      transactions):

        return fia.retrieve_transaction_location(
            transactions
        )

    @keyword("Retrieve Customer Location Profile")
    def retrieve_customer_location_profile(self,
                                           complaint_id):

        return fia.retrieve_customer_location_profile(
            complaint_id
        )

    @keyword("Retrieve Merchant Information")
    def retrieve_merchant_information(self,
                                      transactions):

        return fia.retrieve_merchant_information(
            transactions
        )

    @keyword("Calculate Fraud Score")
    def calculate_fraud_score(self,
                              case_data):

        return fia.calculate_fraud_score(
            case_data
        )

    @keyword("Determine Fraud Outcome")
    def determine_fraud_outcome(self,
                                complaint_id,
                                fraud_score,
                                total_amount,
                                card_compromised):

        return fia.determine_fraud_outcome(
            complaint_id,
            fraud_score,
            total_amount,
            card_compromised
        )

    @keyword("Process Automatic Refund")
    def process_automatic_refund(self,
                                 complaint_id,
                                 amount):

        return fia.process_automatic_refund(
            complaint_id,
            amount
        )

    @keyword("Escalate To Manager")
    def escalate_to_manager(self,
                            complaint_id,
                            amount):

        return fia.escalate_to_manager(
            complaint_id,
            amount
        )

    @keyword("Block Card And Issue Replacement")
    def block_card_and_issue_replacement(self,
                                         complaint_id):

        return fia.block_card_and_issue_replacement(
            complaint_id
        )

    @keyword("Reject Fraud Claim")
    def reject_fraud_claim(self,
                           complaint_id,
                           fraud_score):

        return fia.reject_fraud_claim(
            complaint_id,
            fraud_score
        )

    @keyword("Send Final Response To Consumer And CFPB")
    def send_final_response_to_consumer_and_cfpb(
            self,
            complaint_id,
            resolution_action,
            fraud_score):

        return fia.send_final_response(
            complaint_id,
            resolution_action,
            fraud_score
        )