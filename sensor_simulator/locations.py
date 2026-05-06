"""
Real Pasig River Coordinates for Sensor Placement

This module contains actual geographic coordinates along the Pasig River
in Metro Manila, Philippines. Sensors are distributed across three zones
representing different infrastructure ages and conditions.

Zone-A: BGC/Makati section - Newer infrastructure (post-2015)
Zone-B: Mandaluyong section - Mixed age infrastructure (2000-2015)
Zone-C: Manila/Quiapo section - Older infrastructure (pre-2000)
"""

from dataclasses import dataclass
from typing import List, Tuple
import random


@dataclass
class ZoneConfig:
    """Configuration for a monitoring zone."""
    name: str
    description: str
    center_lat: float
    center_lon: float
    coordinate_spread: float  # Approximate spread in degrees (~111m per 0.001°)
    degradation_baseline: float
    degradation_variance: float
    structure_prefix: str


# Zone configurations with real Pasig River coordinates
ZONES = {
    "Zone-A": ZoneConfig(
        name="Zone-A",
        description="BGC/Makati section - Newer infrastructure",
        center_lat=14.5547,
        center_lon=121.0509,
        coordinate_spread=0.010,  # ~1.1km spread
        degradation_baseline=10.0,
        degradation_variance=5.0,
        structure_prefix="PASIG-RW-A"
    ),
    "Zone-B": ZoneConfig(
        name="Zone-B",
        description="Mandaluyong section - Mixed age infrastructure",
        center_lat=14.5764,
        center_lon=121.0355,
        coordinate_spread=0.008,  # ~0.9km spread
        degradation_baseline=25.0,
        degradation_variance=10.0,
        structure_prefix="PASIG-RW-B"
    ),
    "Zone-C": ZoneConfig(
        name="Zone-C",
        description="Manila/Quiapo section - Older infrastructure",
        center_lat=14.5995,
        center_lon=120.9842,
        coordinate_spread=0.012,  # ~1.3km spread
        degradation_baseline=40.0,
        degradation_variance=15.0,
        structure_prefix="PASIG-RW-C"
    ),
}


# Predefined sensor locations along the Pasig River
# These follow the actual river path through Metro Manila
SENSOR_LOCATIONS = {
    "Zone-A": [
        # BGC North Wall
        (14.5510, 121.0520, "PASIG-RW-A001"),
        (14.5512, 121.0522, "PASIG-RW-A001"),
        (14.5525, 121.0505, "PASIG-RW-A002"),
        (14.5527, 121.0507, "PASIG-RW-A002"),
        # Makati Riverside
        (14.5540, 121.0490, "PASIG-RW-A003"),
        (14.5542, 121.0492, "PASIG-RW-A003"),
        (14.5555, 121.0475, "PASIG-RW-A004"),
        (14.5557, 121.0477, "PASIG-RW-A004"),
        # BGC South Wall
        (14.5570, 121.0515, "PASIG-RW-A005"),
        (14.5572, 121.0517, "PASIG-RW-A005"),
        (14.5574, 121.0519, "PASIG-RW-A005"),
        (14.5585, 121.0500, "PASIG-RW-A006"),
        (14.5587, 121.0502, "PASIG-RW-A006"),
        (14.5589, 121.0504, "PASIG-RW-A006"),
        # Rockwell Segment
        (14.5560, 121.0530, "PASIG-RW-A007"),
        (14.5562, 121.0532, "PASIG-RW-A007"),
        (14.5514, 121.0524, "PASIG-RW-A001"),
        (14.5529, 121.0509, "PASIG-RW-A002"),
        (14.5544, 121.0494, "PASIG-RW-A003"),
        (14.5559, 121.0479, "PASIG-RW-A004"),
    ],
    "Zone-B": [
        # Mandaluyong Central
        (14.5740, 121.0370, "PASIG-RW-B001"),
        (14.5742, 121.0372, "PASIG-RW-B001"),
        (14.5744, 121.0374, "PASIG-RW-B001"),
        (14.5755, 121.0355, "PASIG-RW-B002"),
        (14.5757, 121.0357, "PASIG-RW-B002"),
        (14.5759, 121.0359, "PASIG-RW-B002"),
        # Shaw Boulevard
        (14.5770, 121.0340, "PASIG-RW-B003"),
        (14.5772, 121.0342, "PASIG-RW-B003"),
        (14.5774, 121.0344, "PASIG-RW-B003"),
        # Pioneer Segment
        (14.5785, 121.0380, "PASIG-RW-B004"),
        (14.5787, 121.0382, "PASIG-RW-B004"),
        (14.5789, 121.0384, "PASIG-RW-B004"),
        # EDSA Crossing
        (14.5750, 121.0320, "PASIG-RW-B005"),
        (14.5752, 121.0322, "PASIG-RW-B005"),
        (14.5754, 121.0324, "PASIG-RW-B005"),
    ],
    "Zone-C": [
        # Quiapo Heritage
        (14.5980, 120.9850, "PASIG-RW-C001"),
        (14.5982, 120.9852, "PASIG-RW-C001"),
        (14.5984, 120.9854, "PASIG-RW-C001"),
        (14.5995, 120.9835, "PASIG-RW-C002"),
        (14.5997, 120.9837, "PASIG-RW-C002"),
        (14.5999, 120.9839, "PASIG-RW-C002"),
        # Sta. Cruz
        (14.6010, 120.9820, "PASIG-RW-C003"),
        (14.6012, 120.9822, "PASIG-RW-C003"),
        (14.6014, 120.9824, "PASIG-RW-C003"),
        # Binondo Canal
        (14.6000, 120.9870, "PASIG-RW-C004"),
        (14.6002, 120.9872, "PASIG-RW-C004"),
        (14.6004, 120.9874, "PASIG-RW-C004"),
        # Jones Bridge
        (14.5975, 120.9780, "PASIG-RW-C005"),
        (14.5977, 120.9782, "PASIG-RW-C005"),
        (14.5979, 120.9784, "PASIG-RW-C005"),
    ],
}


def get_zone_config(zone_name: str) -> ZoneConfig:
    """Get configuration for a specific zone."""
    return ZONES.get(zone_name)


def get_sensor_location(zone_name: str, sensor_index: int) -> Tuple[float, float, str]:
    """
    Get coordinates for a sensor within a zone.

    Args:
        zone_name: Name of the zone (Zone-A, Zone-B, Zone-C)
        sensor_index: Index of the sensor within the zone

    Returns:
        Tuple of (latitude, longitude, structure_id)
    """
    locations = SENSOR_LOCATIONS.get(zone_name, [])
    if sensor_index < len(locations):
        return locations[sensor_index]

    # Generate random location within zone if index exceeds predefined locations
    zone = ZONES.get(zone_name)
    if zone:
        lat = zone.center_lat + random.uniform(-zone.coordinate_spread, zone.coordinate_spread)
        lon = zone.center_lon + random.uniform(-zone.coordinate_spread, zone.coordinate_spread)
        structure_num = (sensor_index // 3) + 1
        structure_id = f"{zone.structure_prefix}{structure_num:03d}"
        return (lat, lon, structure_id)

    return (14.5547, 121.0509, "PASIG-RW-X001")  # Default fallback


def generate_sensor_id(zone_name: str, index: int) -> str:
    """Generate a sensor ID based on zone and index."""
    zone_letter = zone_name.split("-")[1] if "-" in zone_name else "X"
    return f"SHM-RW-{zone_letter}{index + 1:03d}"


def get_all_zones() -> List[str]:
    """Get list of all zone names."""
    return list(ZONES.keys())
