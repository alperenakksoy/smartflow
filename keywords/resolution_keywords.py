"""
resolution_keywords.py
=======================
Robot Framework keyword library for DT-06 Case Resolution.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import resolution_actions as ra
from robot.api.deco import keyword, library


@library(scope="GLOBAL")
class resolution_keywords:
    """Robot Framework keyword library for DT-06 Case Resolution."""

    @keyword("Evaluate Case Resolution")
    def evaluate_case_resolution(self, complaint_type, investigation_outcome,
                                  compliance_violation=None):
        return ra.evaluate_resolution(
            complaint_type, investigation_outcome, compliance_violation
        )

    @keyword("Execute Case Resolution")
    def execute_case_resolution(self, complaint_id, complaint_type,
                                 investigation_outcome,
                                 compliance_violation=None,
                                 consumer_email=None):
        return ra.execute_resolution(
            complaint_id, complaint_type, investigation_outcome,
            compliance_violation, consumer_email
        )

    @keyword("Resolve From Branch Action")
    def resolve_from_branch_action(self, complaint_id, complaint_type,
                                    branch_action, compliance_flags_fired,
                                    consumer_email=None):
        return ra.resolution_from_branch_action(
            complaint_id, complaint_type, branch_action,
            compliance_flags_fired, consumer_email
        )