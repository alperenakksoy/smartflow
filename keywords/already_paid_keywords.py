"""
already_paid_keywords.py
=========================
Robot Framework library that wraps operational_actions.py's Already Paid
branch functions as Robot keywords. This is the file Camunda's external
task worker (or a Robot Framework Camunda connector) actually calls when
the BPMN engine reaches a Service Task in the Already Paid branch.

One keyword per BPMN Service Task, by design - this makes the mapping
from diagram to code traceable for anyone reviewing the project:

    BPMN Service Task                  ->  Robot Keyword
    -----------------------------------------------------------------
    Review payment records             ->  Review Payment Records
    Check transaction history          ->  Check Transaction History
    Check settlement records           ->  Check Settlement Records
    [Payment verified?] gateway        ->  Evaluate Payment Verified
    Update account status /
      Stop collection activity         ->  Update Account Status And Stop Collection
    Mark debt outstanding              ->  Mark Debt Outstanding
"""

import sys
import os
import json

# operational_actions.py lives in the same keywords/ folder as this file
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import operational_actions as oa
from robot.api.deco import keyword, library


@library(scope="GLOBAL")
class already_paid_keywords:
    """Robot Framework keyword library for the Already Paid BPMN branch."""

    @keyword("Review Payment Records")
    def review_payment_records(self, complaint_id):
        """
        Maps to BPMN Service Task 'Review payment records'.
        Returns the payment record lookup result as a Robot dictionary.
        """
        result = oa.review_payment_records(complaint_id)
        return result

    @keyword("Check Transaction History")
    def check_transaction_history(self, complaint_id):
        """Maps to BPMN Service Task 'Check transaction history'."""
        result = oa.check_transaction_history(complaint_id)
        return result

    @keyword("Check Settlement Records")
    def check_settlement_records(self, complaint_id):
        """Maps to BPMN Service Task 'Check settlement records'."""
        result = oa.check_settlement_records(complaint_id)
        return result

    @keyword("Evaluate Payment Verified")
    def evaluate_payment_verified(self, payment_record_result, settlement_result):
        """
        Maps to the BPMN exclusive gateway 'Payment verified?'.
        Returns one of: 'verified', 'not_verified', 'ambiguous'.

        NOTE: Robot Framework passes dictionaries through as-is when
        chaining keywords within the same test/task, so payment_record_result
        and settlement_result should be the direct return values of
        Review Payment Records / Check Settlement Records above.
        """
        return oa.is_payment_verified(payment_record_result, settlement_result)

    @keyword("Mark Debt Outstanding")
    def mark_debt_outstanding(self, complaint_id, payment_record_result):
        """Maps to BPMN Service Task 'Mark debt outstanding' (No path)."""
        return oa.mark_debt_outstanding(complaint_id, payment_record_result)

    @keyword("Update Account Status And Stop Collection")
    def update_account_status_and_stop_collection(self, complaint_id, payment_record_result):
        """
        Maps to BPMN Service Tasks 'Update account status' +
        'Stop collection activity' (Yes path), combined as one atomic
        write - see operational_actions.py docstring for why.
        """
        return oa.update_account_status_and_stop_collection(complaint_id, payment_record_result)

    @keyword("Route To Human Review")
    def route_to_human_review(self, complaint_id, reason="Ambiguous payment match"):
        """Used when Evaluate Payment Verified returns 'ambiguous'."""
        return oa.create_human_review_case(complaint_id, reason=reason)

    @keyword("Run Already Paid Branch")
    def run_already_paid_branch(self, complaint_id):
        """
        Convenience keyword: runs the entire Already Paid branch in one
        call (all 3 lookups + gateway + terminal action), matching
        operational_actions.run_already_paid_branch(). Use this for quick
        end-to-end testing; use the individual keywords above when you
        want Camunda to control each step as a separate external task.
        """
        return oa.run_already_paid_branch(complaint_id)

    @keyword("Read Complaint Ids From Csv")
    def read_complaint_ids_from_csv(self, path):
        """
        Reads the complaint_id column from a mock data CSV (e.g.
        mock_payment_records.csv) and returns a list of IDs. Implemented
        in Python rather than Robot Framework string-splitting keywords,
        which proved unreliable for this - csv.DictReader handles quoting
        and edge cases correctly, plain string splitting does not.
        """
        import csv
        with open(path, newline="", encoding="utf-8") as f:
            return [row["complaint_id"] for row in csv.DictReader(f)]
