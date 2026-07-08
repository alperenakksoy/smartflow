from resources import identification_actions as ia
from robot.api.deco import keyword, library

@library(scope="GLOBAL")
class identification_keywords:

    @keyword("Verify Identity")
    def verify_identity(self,
                        complaint_id,
                        documents_received,
                        id_matches_bank_records):

        return ia.verify_identity(
            complaint_id,
            documents_received,
            id_matches_bank_records
        )

    @keyword("Request Identity Documents")
    def request_identity_documents(self,
                                   complaint_id,
                                   missing_docs):

        return ia.request_identity_documents(
            complaint_id,
            missing_docs
        )