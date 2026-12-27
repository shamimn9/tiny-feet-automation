from dataclasses import dataclass
@dataclass
class Result:
    success: bool
    message: str
    remote_id: str|None=None
