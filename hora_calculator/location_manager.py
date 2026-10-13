"""
Location manager for the Vedic Hora Calculator.
Handles selection of preset locations (New Delhi, South Mumbai, Jamshedpur, Andhra Pradesh - Visakhapatnam).
"""

from dataclasses import dataclass
from typing import Optional
from .config import LOCATION_PRESETS, DEFAULT_TIMEZONE


@dataclass
class Location:
    name: str
    latitude: float
    longitude: float
    elevation: float = 0.0
    timezone_str: str = DEFAULT_TIMEZONE

    def __str__(self) -> str:
        lat_dir = "N" if self.latitude >= 0 else "S"
        lon_dir = "E" if self.longitude >= 0 else "W"
        return f"{self.name} ({abs(self.latitude):.4f}° {lat_dir}, {abs(self.longitude):.4f}° {lon_dir})"


def get_location_by_preset_id(preset_id: str) -> Optional[Location]:
    """Retrieves location preset by ID ('1', '2', '3', '4')."""
    preset = LOCATION_PRESETS.get(str(preset_id).strip())
    if not preset:
        return None
    return Location(
        name=preset["name"],
        latitude=preset["latitude"],
        longitude=preset["longitude"],
        elevation=preset.get("elevation", 0.0),
        timezone_str=DEFAULT_TIMEZONE,
    )


def lookup_andhra_pradesh_preset(query: str = "") -> Optional[Location]:
    """
    Returns the Andhra Pradesh preset using Visakhapatnam coordinates.
    """
    return get_location_by_preset_id("4")


def prompt_location_interactive() -> Location:
    """
    Displays the interactive location selection menu and prompts the user.
    Handles options 1, 2, 3, and 4 (Andhra Pradesh - Visakhapatnam).
    """
    menu_text = """
============================================
     HORA & SUKSHMA HORA CALCULATOR
============================================

Select your location:

1. New Delhi
2. South Mumbai
3. Jamshedpur
4. Andhra Pradesh
"""
    print(menu_text)

    while True:
        choice = input("Enter your choice (1-4): ").strip()
        if choice in ("1", "2", "3", "4"):
            loc = get_location_by_preset_id(choice)
            if loc:
                print(f"\nSelected: {loc}")
                return loc
        else:
            print("Invalid choice. Please enter 1, 2, 3, or 4.")
