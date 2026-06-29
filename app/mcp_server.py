import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("DisasterResponseTools")

@mcp.tool()
def get_weather_alert(location: str) -> str:
    """Retrieves current weather alerts, active warnings, and conditions for a specific location.
    
    Args:
        location: City or region to check.
    """
    loc_lower = location.lower()
    if "miami" in loc_lower or "florida" in loc_lower:
        return "CRITICAL WARNING: Hurricane alert active. Category 4 wind speeds of 130 mph detected. Expected storm surge of 8-10 feet."
    elif "houston" in loc_lower or "texas" in loc_lower:
        return "WARNING: Flash flood alert active. 5-7 inches of rainfall expected over the next 6 hours."
    elif "california" in loc_lower or "los angeles" in loc_lower:
        return "WARNING: High wildfire risk warning active due to extreme heat and dry wind conditions."
    return f"INFO: Standard weather conditions for {location}. No active severe alerts."

@mcp.tool()
def get_shelter_status(location: str) -> str:
    """Gets list of emergency shelters, their capacity, and facilities in a given area.
    
    Args:
        location: City or area name.
    """
    loc_lower = location.lower()
    if "miami" in loc_lower or "florida" in loc_lower:
        return json.dumps([
            {"name": "Miami Central High Shelter", "capacity": 1000, "occupancy": 450, "pet_friendly": True, "medical_support": True},
            {"name": "Coconut Grove Community Center", "capacity": 500, "occupancy": 480, "pet_friendly": False, "medical_support": True},
            {"name": "North Miami Stadium Shelter", "capacity": 2000, "occupancy": 120, "pet_friendly": True, "medical_support": False}
        ])
    elif "houston" in loc_lower or "texas" in loc_lower:
        return json.dumps([
            {"name": "Houston Convention Center", "capacity": 5000, "occupancy": 1200, "pet_friendly": True, "medical_support": True},
            {"name": "Astrodome Annex", "capacity": 3000, "occupancy": 200, "pet_friendly": True, "medical_support": False}
        ])
    return json.dumps([
        {"name": f"{location} Civic Hall", "capacity": 300, "occupancy": 10, "pet_friendly": True, "medical_support": False}
    ])

@mcp.tool()
def get_hospital_capacity(location: str) -> str:
    """Checks local hospital statuses, trauma levels, and available beds.
    
    Args:
        location: City or area name.
    """
    loc_lower = location.lower()
    if "miami" in loc_lower or "florida" in loc_lower:
        return json.dumps([
            {"hospital": "Miami General Hospital", "trauma_level": 1, "available_icu_beds": 12, "status": "OPEN"},
            {"hospital": "Mercy Trauma Center", "trauma_level": 2, "available_icu_beds": 4, "status": "FULL_WARNING"},
            {"hospital": "Jackson Memorial", "trauma_level": 1, "available_icu_beds": 25, "status": "OPEN"}
        ])
    elif "houston" in loc_lower or "texas" in loc_lower:
        return json.dumps([
            {"hospital": "Houston Medical Center", "trauma_level": 1, "available_icu_beds": 3, "status": "FULL_WARNING"},
            {"hospital": "Memorial Hermann", "trauma_level": 1, "available_icu_beds": 35, "status": "OPEN"}
        ])
    return json.dumps([
        {"hospital": f"{location} Community Care", "trauma_level": 3, "available_icu_beds": 8, "status": "OPEN"}
    ])

@mcp.tool()
def get_safe_evacuation_routes(origin: str, destination: str) -> str:
    """Returns safe roadways and identifies blocked, flooded, or high-risk highways.
    
    Args:
        origin: Point of origin.
        destination: Point of destination.
    """
    orig_lower = origin.lower()
    dest_lower = destination.lower()
    if "miami" in orig_lower or "miami" in dest_lower:
        return json.dumps({
            "recommended_routes": ["I-95 North (Traffic flow optimized)", "US-1 South to Florida Keys (ONLY for responder access)"],
            "blocked_routes": ["Biscayne Blvd (Flooded)", "A1A Northbound (Blocked by debris)"]
        })
    elif "houston" in orig_lower or "houston" in dest_lower:
        return json.dumps({
            "recommended_routes": ["I-45 North (Elevated sections clear)", "Hardy Toll Road (Open, tolls suspended)"],
            "blocked_routes": ["I-10 West (Flooded underpasses)", "Loop 610 South (Water over roadway)"]
        })
    return json.dumps({
        "recommended_routes": [f"Main Highway from {origin} to {destination}"],
        "blocked_routes": []
    })

if __name__ == "__main__":
    mcp.run()
