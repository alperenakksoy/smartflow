"""
compliance_keywords.py
=======================
Robot Framework library wrapping compliance_actions.py - same
one-keyword-per-BPMN-task pattern as already_paid_keywords.py and
intake_keywords.py.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import compliance_actions as ca
from robot.api.deco import keyword, library


@library(scope="GLOBAL")
class compliance_keywords:
    """Robot Framework keyword library for DT-03 Compliance Assessment."""

    @keyword("Evaluate Compliance Flags")
    def evaluate_compliance_flags(self, ner_result):
        return ca.evaluate_compliance_flags(ner_result)

    @keyword("Execute Compliance Actions")
    def execute_compliance_actions(self, complaint_id, ner_result):
        return ca.execute_compliance_actions(complaint_id, ner_result)
