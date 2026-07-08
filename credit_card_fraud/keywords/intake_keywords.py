from resources import intake_actions as ia
from robot.api.deco import keyword, library

@library(scope="GLOBAL")
class intake_keywords:

    @keyword("Route Complaint")
    def route_complaint(self, complaint):
        return ia.route_complaint(complaint)

    @keyword("Request Missing Complaint Information")
    def request_missing_complaint_information(self, complaint_id, missing_fields):
        return ia.request_missing_complaint_information(
            complaint_id,
            missing_fields
        )

    @keyword("Generate Closure Notice")
    def generate_closure_notice(self, complaint_id, reason):
        return ia.generate_closure_notice(
            complaint_id,
            reason
        )
        