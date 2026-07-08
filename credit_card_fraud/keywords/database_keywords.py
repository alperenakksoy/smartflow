from resources import db_utils as db
from robot.api.deco import keyword, library

@library(scope="GLOBAL")
class database_keywords:

    @keyword("Setup Fraud Database")
    def setup_fraud_database(self):

        return db.setup_database()

    @keyword("Update Case")
    def update_case(self,
                    complaint_id,
                    case_status=None,
                    fraud_score=None,
                    resolution=None):

        return db.update_fraud_case(
            complaint_id,
            case_status,
            fraud_score,
            resolution
        )