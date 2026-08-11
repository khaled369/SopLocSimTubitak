import json
class Clock:
    """
    A class representing the internal clock of a device.
    Attributes: offset, skew, reference_time
    Methods: get_local_time(global_time), synchronize(reference_clock)
    Purpose: Represents the internal clock of a device, including offset and skew.
    """
    def __init__(self, offset=0.0, skew=1.0):
        self.offset = offset
        self.skew = skew

    def get_local_time(self, global_time):
        return self.offset + self.skew * global_time
    
    def to_dict(self):
        """Convert Clock object to dictionary for JSON serialization."""
        return {
            'offset': float(self.offset),
            'skew': float(self.skew)
        }

    @classmethod
    def from_dict(cls, d):
        """Create Clock object from dictionary."""
        return cls(
            offset=float(d['offset']),
            skew=float(d['skew'])
        )

    def to_json(self):
        """Convert Clock object to JSON string."""
        return json.dumps(self.to_dict())

    @classmethod
    def from_json(cls, json_str):
        """Create Clock object from JSON string."""
        return cls.from_dict(json.loads(json_str))

    def __repr__(self):
        """String representation of Clock object."""
        return f"Clock(offset={self.offset}, skew={self.skew})"