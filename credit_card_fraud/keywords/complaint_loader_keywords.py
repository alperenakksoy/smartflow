"""
complaint_loader_keywords.py
=============================
Robot Framework bridge onto llm_complaint_loader.py so that tests and
production robots pull the SAME live LLM output (from the
complaints_queue table / case_management.db) instead of hand-typed
fixture dictionaries.

Add to your robot Settings:
    Library    ../resources/llm_complaint_loader.py
    Library    complaint_loader_keywords.py
"""

from resources import llm_complaint_loader as lcl
from robot.api.deco import keyword, library


@library(scope="GLOBAL")
class complaint_loader_keywords:
    """Loads real credit-card complaints that the LLM classification
    layer already wrote to complaints_queue, keyed by complaint_id."""

    @keyword("Load Credit Card Complaint By Id")
    def load_credit_card_complaint_by_id(self, complaint_id):
        complaint = lcl.load_one_by_id(complaint_id)
        if complaint is None:
            raise ValueError(
                f"No credit card complaint found in complaints_queue "
                f"for complaint_id={complaint_id!r}. Either it hasn't "
                f"been processed by the LLM pipeline yet, or its "
                f"product is not 'Credit card'."
            )
        return complaint

    @keyword("Load Latest Credit Card Complaint")
    def load_latest_credit_card_complaint(self):
        complaint = lcl.load_latest_credit_card_complaint()
        if complaint is None:
            raise ValueError(
                "No credit card complaint available in complaints_queue. "
                "Run the poller / LLM pipeline first."
            )
        return complaint
