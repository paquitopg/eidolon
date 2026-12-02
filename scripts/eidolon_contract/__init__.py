"""Contrat de données Candidate → Evidence → Alert (voir docs/data/contrat.md)."""
from .model import (CONTRACT_VERSION, Alert, Candidate, Decision, Evidence, Observation, Precision,
                    Provenance, Reason, Review, Source, Status, Strength, alert_day, read_jsonl, write_jsonl)

__all__ = ["CONTRACT_VERSION", "Alert", "Candidate", "Decision", "Evidence", "Observation", "Precision",
           "Provenance", "Reason", "Review", "Source", "Status", "Strength", "alert_day", "read_jsonl",
           "write_jsonl"]
