"""Threshold configuration.

DEFAULT_THRESHOLD = 0.15 is the ticket default, confirmed by the
calibration grid run (report/calibration_report.md, selected row
t = 0.15: 20/20 fabricated caught, 0/20 positives false-flagged).
"""

DEFAULT_THRESHOLD = 0.15  # calibrated: report/calibration_report.md, row t=0.15

ITEM_TYPES = ("point", "resolution", "action_item", "lead")  # 要点/决议/行动项/对接线索
