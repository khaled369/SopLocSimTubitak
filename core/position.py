import numpy as np
import json

class Position:
    """
    A class representing a 3D position.
    Attributes: x, y, z (or lat, lon, alt)
    Methods: distance_to(other), as_vector()
    Purpose: Encapsulates spatial information and geometric operations.
    """
    def update(self, delta_t, new_timestamp=None):
        if delta_t is None and new_timestamp is None:
            raise ValueError("Either delta_t or new_timestamp must be provided")
        
        if new_timestamp is not None and delta_t is None:
            delta_t = new_timestamp - self.timestamp
        self.x += self.velX * delta_t
        self.y += self.velY * delta_t
        if self.z is not None and self.velZ is not None:
            self.z += self.velZ * delta_t
        self.timestamp += delta_t
    
    def __init__(self, pos=None, vel=None, timestamp=0, *, x=None, y=None, z=None,
                 velX=0, velY=0, velZ=0, timstamp=None):
        """Create a position from vectors or explicit Cartesian coordinates."""
        if timstamp is not None:
            timestamp = timstamp
        if pos is not None:
            pos = np.asarray(pos, dtype=float)
            if pos.shape != (3,):
                raise ValueError("pos must contain exactly three coordinates")
            self.x, self.y, self.z = pos
            if vel is not None:
                vel = np.asarray(vel, dtype=float)
                if vel.shape != (3,):
                    raise ValueError("vel must contain exactly three components")
                self.velX, self.velY, self.velZ = vel
            else:
                self.velX = self.velY = self.velZ = 0.0
        elif x is not None and y is not None:
            self.x, self.y, self.z = float(x), float(y), None if z is None else float(z)
            self.velX, self.velY, self.velZ = float(velX), float(velY), float(velZ)
        else:
            raise ValueError("provide either pos or x and y")
        self.timestamp = float(timestamp)

    def fromWGS84(self, longitude, latitude):
        from utils.utils import wgs84_to_cartesian
        self.x, self.y, self.z = wgs84_to_cartesian(longitude, latitude)    

    def toWGS84(self):
        from utils.utils import cartesian_to_wgs84
        return cartesian_to_wgs84(self.x, self.y, self.z)

    def distance_to(self, other):
        if self.z is None or other.z is None:
            return ((self.x - other.x)**2 + (self.y - other.y)**2)**0.5
        else:
            return ((self.x - other.x)**2 + (self.y - other.y)**2 + (self.z - other.z)**2)**0.5
        

    def to_dict(self):
        """Convert Position object to dictionary for JSON serialization."""
        return {
            'x': float(self.x),
            'y': float(self.y),
            'z': float(self.z) if self.z is not None else None,
            'velX': float(self.velX),
            'velY': float(self.velY),
            'velZ': float(self.velZ),
            'timestamp': float(self.timestamp)
        }

    @classmethod
    def from_dict(cls, d):
        """Create Position object from dictionary."""
        # Handle both position formats (array and direct values)
        if 'x' in d:
            return cls(
                x=float(d['x']),
                y=float(d['y']),
                z=float(d['z']) if d.get('z') is not None else None,
                velX=float(d.get('velX', 0)),
                velY=float(d.get('velY', 0)),
                velZ=float(d.get('velZ', 0)),
                timestamp=float(d.get('timestamp', 0))
            )
        else:
            pos = np.asarray(d['pos'], dtype=float)
            vel = np.asarray(d['vel'], dtype=float) if 'vel' in d else None
            return cls(pos=pos, vel=vel, timestamp=float(d.get('timestamp', 0)))

    def to_json(self):
        """Convert Position object to JSON string."""
        return json.dumps(self.to_dict())

    @classmethod
    def from_json(cls, json_str):
        """Create Position object from JSON string."""
        return cls.from_dict(json.loads(json_str))

    def __repr__(self):
        """String representation of Position object."""
        return f"Position(x={self.x}, y={self.y}, z={self.z}, velX={self.velX}, velY={self.velY}, velZ={self.velZ}, timestamp={self.timestamp})"
