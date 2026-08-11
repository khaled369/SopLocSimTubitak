import math

def cartesian_to_wgs84(x, y, z):
    """
    Convert Cartesian coordinates (x, y, z) to WGS84 coordinates (longitude, latitude)
    
    Parameters:
    x (float): x-coordinate in meters
    y (float): y-coordinate in meters
    z (float): z-coordinate in meters
    
    Returns:
    tuple: (longitude, latitude) in degrees
    """
    longitude = math.atan2(y, x) * 180 / math.pi
    latitude = math.atan2(z, math.sqrt(x**2 + y**2)) * 180 / math.pi
    return longitude, latitude


def wgs84_to_cartesian(longitude, latitude):
    """
    Convert WGS84 coordinates (longitude, latitude) to Cartesian coordinates (x, y, z)
    
    Parameters:
    longitude (float): longitude in degrees or array of 3 values degrees, minutes, and seconds
    latitude (float): latitude in degrees or array of 3 values degrees, minutes, and seconds
    
    Returns:
    tuple: (x, y, z) in meters
    """
    if len(longitude)==3: 
        longitude = longitude[0] + longitude[1]/60 + longitude[2]/3600
    if len(latitude)==3: 
        latitude = latitude[0] + latitude[1]/60 + latitude[2]/3600

    R = 6378137  # Earth's radius in meters
    longitude_rad = math.radians(longitude)
    latitude_rad = math.radians(latitude)
    x = math.cos(latitude_rad) * math.cos(longitude_rad) * R
    y = math.cos(latitude_rad) * math.sin(longitude_rad) * R
    z = math.sin(latitude_rad) * R
    return x, y, z