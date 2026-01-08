from dataclasses import dataclass

@dataclass
class CallOutcome:
    q1_interested: str  # YES/NO
    q2_attending: str   # YES/NO
    notes: str