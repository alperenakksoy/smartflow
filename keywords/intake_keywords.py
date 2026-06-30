"""
intake_keywords.py
===================
Robot Framework library wrapping intake_actions.py - same one-keyword-
per-BPMN-task pattern as already_paid_keywords.py.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import intake_actions as ia
from robot.api.deco import keyword, library


@library(scope="GLOBAL")
class intake_keywords:
    """Robot Framework keyword library for DT-01 Intake Validation."""

    @keyword("Validate Complaint Intake")
    def validate_complaint_intake(self, complaint):
        return ia.validate_complaint_intake(complaint)

    @keyword("Request Missing Information")
    def request_missing_information(self, complaint_id, missing_fields):
        return ia.request_missing_information(complaint_id, missing_fields)
