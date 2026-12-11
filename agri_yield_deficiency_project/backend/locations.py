"""
Real-world Country -> State -> City/District -> Agricultural Zone hierarchy
with realistic agro-climatic baselines and locally suitable crops per soil/climate.
"""
import hashlib

LOCATIONS_DATA = {
    "India": {
        "West Bengal": {
            "Howrah": [
                {"zone_name": "Uluberia Lower Gangetic Alluvial Block", "soil_type": "Alluvial Clay-Loam", "fertility_index": 1.06, "rain_mm": 1480, "temp_c": 27.5, "ph": 6.4, "n": 78, "p": 42, "k": 45, "suitable_crops": ["Rice", "Jute", "Potato", "Ash Gourd", "Mustard"]},
                {"zone_name": "Sankrail-Bally Hooghly Silt Belt", "soil_type": "Deep Riverine Silt-Loam", "fertility_index": 1.12, "rain_mm": 1520, "temp_c": 27.2, "ph": 6.7, "n": 88, "p": 48, "k": 52, "suitable_crops": ["Rice", "Potato", "Tomato", "Ash Gourd", "Banana"]},
                {"zone_name": "Shyampur-Bagnan Coastal Saline Fringe", "soil_type": "Coastal Saline Alluvium", "fertility_index": 0.91, "rain_mm": 1580, "temp_c": 28.0, "ph": 7.4, "n": 60, "p": 32, "k": 38, "suitable_crops": ["Rice", "Ash Gourd", "Mustard", "Millet"]},
            ],
            "Kolkata": [
                {"zone_name": "East Kolkata Peri-Urban Alluvial Belt", "soil_type": "Organic Silty Clay", "fertility_index": 1.09, "rain_mm": 1560, "temp_c": 27.6, "ph": 6.6, "n": 84, "p": 45, "k": 50, "suitable_crops": ["Tomato", "Ash Gourd", "Rice", "Banana"]},
                {"zone_name": "Bhangar-Sonarpur Vegetable Zone", "soil_type": "Gangetic Loam", "fertility_index": 1.05, "rain_mm": 1510, "temp_c": 27.4, "ph": 6.5, "n": 80, "p": 43, "k": 48, "suitable_crops": ["Ash Gourd", "Tomato", "Potato", "Rice"]},
            ],
            "Bardhaman (Purba)": [
                {"zone_name": "Damodar Canal Irrigated Rice Bowl", "soil_type": "Fertile Gangetic Alluvium", "fertility_index": 1.15, "rain_mm": 1400, "temp_c": 27.0, "ph": 6.5, "n": 95, "p": 50, "k": 48, "suitable_crops": ["Rice", "Potato", "Mustard", "Jute"]},
                {"zone_name": "Kalna-Katwa Old Alluvial Plain", "soil_type": "Sandy Clay-Loam", "fertility_index": 1.04, "rain_mm": 1350, "temp_c": 27.4, "ph": 6.3, "n": 76, "p": 40, "k": 44, "suitable_crops": ["Rice", "Jute", "Mustard", "Potato"]},
            ],
            "Nadia": [
                {"zone_name": "Krishnanagar-Ranaghat Vegetable & Gourd Belt", "soil_type": "Calcareous Alluvial Loam", "fertility_index": 1.10, "rain_mm": 1380, "temp_c": 27.2, "ph": 6.8, "n": 84, "p": 46, "k": 54, "suitable_crops": ["Ash Gourd", "Tomato", "Banana", "Jute", "Rice"]},
                {"zone_name": "Kalyani Gangetic Floodplain", "soil_type": "Silty Loam", "fertility_index": 1.07, "rain_mm": 1420, "temp_c": 27.0, "ph": 6.6, "n": 80, "p": 44, "k": 49, "suitable_crops": ["Rice", "Mustard", "Potato", "Ash Gourd"]},
            ],
            "Siliguri (Darjeeling)": [
                {"zone_name": "Terai Foothill Acidic Alluvial Belt", "soil_type": "Sandy Loam (Terai)", "fertility_index": 1.01, "rain_mm": 2400, "temp_c": 23.8, "ph": 5.6, "n": 74, "p": 38, "k": 42, "suitable_crops": ["Tea", "Rice", "Maize", "Potato"]},
                {"zone_name": "Phansidewa-Kharibari Tea & Paddy Fringe", "soil_type": "Acidic Silty Loam", "fertility_index": 0.98, "rain_mm": 2250, "temp_c": 24.2, "ph": 5.5, "n": 70, "p": 36, "k": 40, "suitable_crops": ["Tea", "Maize", "Rice", "Potato"]},
            ],
        },
        "Punjab": {
            "Ludhiana": [
                {"zone_name": "Central Plain Sutlej Irrigated Zone", "soil_type": "Deep Alluvial Loam", "fertility_index": 1.16, "rain_mm": 680, "temp_c": 23.5, "ph": 7.2, "n": 105, "p": 55, "k": 46, "suitable_crops": ["Wheat", "Rice", "Maize", "Potato", "Cotton"]},
                {"zone_name": "Jagraon-Khanna Wheat-Paddy Belt", "soil_type": "Sandy Loam", "fertility_index": 1.08, "rain_mm": 620, "temp_c": 24.0, "ph": 7.4, "n": 92, "p": 48, "k": 42, "suitable_crops": ["Wheat", "Cotton", "Maize", "Mustard"]},
            ],
            "Amritsar": [
                {"zone_name": "Upper Bari Doab Canal Zone", "soil_type": "Loamy Alluvium", "fertility_index": 1.13, "rain_mm": 710, "temp_c": 22.8, "ph": 7.1, "n": 98, "p": 52, "k": 45, "suitable_crops": ["Wheat", "Rice", "Sugarcane", "Potato"]},
                {"zone_name": "Ajnala Ravi Floodplain", "soil_type": "Silty Clay-Loam", "fertility_index": 1.03, "rain_mm": 740, "temp_c": 22.5, "ph": 7.5, "n": 82, "p": 42, "k": 40, "suitable_crops": ["Wheat", "Rice", "Maize"]},
            ],
        },
        "Maharashtra": {
            "Nashik": [
                {"zone_name": "Godavari Basin Irrigated Horticulture Zone", "soil_type": "Medium Black Vertisol", "fertility_index": 1.09, "rain_mm": 820, "temp_c": 25.5, "ph": 7.1, "n": 85, "p": 45, "k": 55, "suitable_crops": ["Tomato", "Sugarcane", "Soybean", "Wheat"]},
                {"zone_name": "Sinnar-Yeola Rainshadow Dryland", "soil_type": "Shallow Basaltic Loam", "fertility_index": 0.90, "rain_mm": 520, "temp_c": 27.2, "ph": 7.6, "n": 58, "p": 30, "k": 38, "suitable_crops": ["Millet", "Chickpea", "Cotton", "Groundnut"]},
            ],
            "Pune": [
                {"zone_name": "Baramati-Indapur Canal Command Zone", "soil_type": "Deep Black Soil", "fertility_index": 1.11, "rain_mm": 650, "temp_c": 26.0, "ph": 7.3, "n": 88, "p": 46, "k": 52, "suitable_crops": ["Sugarcane", "Cotton", "Soybean", "Tomato"]},
                {"zone_name": "Maval Western Ghats Foothill Zone", "soil_type": "Lateritic Red-Brown", "fertility_index": 0.98, "rain_mm": 1650, "temp_c": 24.2, "ph": 5.9, "n": 70, "p": 36, "k": 40, "suitable_crops": ["Rice", "Groundnut", "Millet"]},
            ],
        },
        "Uttar Pradesh": {
            "Varanasi": [
                {"zone_name": "Eastern Ganga Plain Alluvial Zone", "soil_type": "Gangetic Silt-Loam", "fertility_index": 1.08, "rain_mm": 1020, "temp_c": 25.8, "ph": 6.9, "n": 82, "p": 44, "k": 46, "suitable_crops": ["Wheat", "Rice", "Sugarcane", "Chickpea", "Potato"]},
                {"zone_name": "Chiraigaon-Pindra Vegetable Belt", "soil_type": "Sandy Loam", "fertility_index": 1.02, "rain_mm": 980, "temp_c": 26.1, "ph": 7.1, "n": 74, "p": 40, "k": 42, "suitable_crops": ["Tomato", "Ash Gourd", "Potato", "Maize"]},
            ],
            "Lucknow": [
                {"zone_name": "Gomti Central Plain Loam Zone", "soil_type": "Alluvial Loam", "fertility_index": 1.07, "rain_mm": 960, "temp_c": 25.4, "ph": 7.0, "n": 84, "p": 45, "k": 46, "suitable_crops": ["Wheat", "Rice", "Sugarcane", "Mustard"]},
            ],
        },
        "Tamil Nadu": {
            "Thanjavur": [
                {"zone_name": "Cauvery Delta Grand Anicut Canal Zone", "soil_type": "Deep Deltaic Clay-Loam", "fertility_index": 1.14, "rain_mm": 980, "temp_c": 28.5, "ph": 6.8, "n": 92, "p": 48, "k": 54, "suitable_crops": ["Rice", "Banana", "Sugarcane", "Groundnut"]},
                {"zone_name": "Orathanadu Red Lateritic Upland", "soil_type": "Red Sandy Loam", "fertility_index": 0.96, "rain_mm": 860, "temp_c": 29.2, "ph": 6.2, "n": 68, "p": 35, "k": 40, "suitable_crops": ["Groundnut", "Millet", "Maize", "Cotton"]},
            ],
        },
        "Bihar": {
            "Patna": [
                {"zone_name": "Son-Ganga Diara Alluvial Plain", "soil_type": "Calcareous Silt-Loam", "fertility_index": 1.10, "rain_mm": 1120, "temp_c": 26.2, "ph": 7.1, "n": 86, "p": 44, "k": 46, "suitable_crops": ["Wheat", "Rice", "Maize", "Potato", "Chickpea"]},
            ],
        },
        "Karnataka": {
            "Bengaluru Rural": [
                {"zone_name": "Eastern Dry Zone Red Loam Belt", "soil_type": "Red Sandy Clay-Loam", "fertility_index": 1.02, "rain_mm": 830, "temp_c": 24.5, "ph": 6.3, "n": 75, "p": 40, "k": 44, "suitable_crops": ["Millet", "Maize", "Tomato", "Groundnut"]},
            ],
        },
    },
    "United States": {
        "California": {
            "Fresno": [
                {"zone_name": "San Joaquin Central Valley Irrigated Zone", "soil_type": "Alluvial Sandy Loam", "fertility_index": 1.15, "rain_mm": 310, "temp_c": 21.5, "ph": 6.9, "n": 102, "p": 54, "k": 56, "suitable_crops": ["Tomato", "Cotton", "Maize", "Wheat"]},
                {"zone_name": "Westside Semi-Arid Clay Belt", "soil_type": "Saline Clay-Loam", "fertility_index": 0.95, "rain_mm": 240, "temp_c": 22.8, "ph": 7.7, "n": 70, "p": 38, "k": 42, "suitable_crops": ["Cotton", "Wheat", "Millet"]},
            ],
        },
        "Iowa": {
            "Ames": [
                {"zone_name": "Des Moines Lobe Prairie Mollisol Zone", "soil_type": "Rich Black Mollisol", "fertility_index": 1.18, "rain_mm": 890, "temp_c": 18.5, "ph": 6.6, "n": 115, "p": 58, "k": 55, "suitable_crops": ["Maize", "Soybean", "Wheat"]},
                {"zone_name": "Story County Rolling Loam", "soil_type": "Glacial Till Loam", "fertility_index": 1.07, "rain_mm": 870, "temp_c": 18.8, "ph": 6.4, "n": 94, "p": 49, "k": 48, "suitable_crops": ["Soybean", "Maize", "Potato"]},
            ],
        },
    },
    "Bangladesh": {
        "Rajshahi Division": {
            "Rajshahi": [
                {"zone_name": "High Ganges River Floodplain", "soil_type": "Calcareous Silt-Loam", "fertility_index": 1.09, "rain_mm": 1480, "temp_c": 26.5, "ph": 6.8, "n": 84, "p": 45, "k": 48, "suitable_crops": ["Rice", "Wheat", "Potato", "Jute", "Ash Gourd"]},
                {"zone_name": "Barind Tract Drought-Prone Terrace", "soil_type": "Grey Terrace Clay", "fertility_index": 0.94, "rain_mm": 1320, "temp_c": 27.2, "ph": 5.8, "n": 62, "p": 33, "k": 37, "suitable_crops": ["Rice", "Chickpea", "Mustard", "Millet"]},
            ],
        },
        "Dhaka Division": {
            "Gazipur": [
                {"zone_name": "Madhupur Tract Red-Brown Terrace", "soil_type": "Acidic Clay-Loam", "fertility_index": 0.99, "rain_mm": 1950, "temp_c": 26.9, "ph": 5.7, "n": 72, "p": 38, "k": 42, "suitable_crops": ["Rice", "Banana", "Ash Gourd", "Tomato"]},
                {"zone_name": "Old Brahmaputra Floodplain", "soil_type": "Silty Loam", "fertility_index": 1.08, "rain_mm": 2050, "temp_c": 26.6, "ph": 6.4, "n": 85, "p": 44, "k": 47, "suitable_crops": ["Rice", "Jute", "Potato", "Mustard"]},
            ],
        },
    },
    "Brazil": {
        "Mato Grosso": {
            "Sorriso": [
                {"zone_name": "Cerrado Oxisol High-Yield Belt", "soil_type": "Deep Red Oxisol", "fertility_index": 1.12, "rain_mm": 1850, "temp_c": 26.0, "ph": 5.8, "n": 90, "p": 48, "k": 52, "suitable_crops": ["Soybean", "Maize", "Cotton", "Sugarcane"]},
            ],
        },
    },
    "Australia": {
        "New South Wales": {
            "Wagga Wagga": [
                {"zone_name": "Riverina Murrumbidgee Irrigated Plain", "soil_type": "Red-Brown Earth", "fertility_index": 1.09, "rain_mm": 570, "temp_c": 19.5, "ph": 6.4, "n": 86, "p": 46, "k": 48, "suitable_crops": ["Wheat", "Rice", "Cotton", "Chickpea"]},
            ],
        },
    },
}


def _infer_crops_for_climate(rain_mm: float, temp_c: float, ph: float):
    crops = []
    if rain_mm >= 1100 and temp_c >= 22:
        crops.extend(["Rice", "Jute", "Banana", "Ash Gourd"])
    if temp_c <= 24:
        crops.extend(["Wheat", "Potato", "Mustard"])
    if rain_mm < 850 and temp_c >= 23:
        crops.extend(["Millet", "Cotton", "Groundnut", "Chickpea"])
    if ph < 5.9 and rain_mm >= 1600:
        crops.append("Tea")
    if not crops:
        crops.extend(["Maize", "Soybean", "Tomato", "Wheat"])
    # Deduplicate while preserving order
    return list(dict.fromkeys(crops))[:5]


def _generate_dynamic_zones(country: str, state: str, city: str):
    seed = int(hashlib.md5(f"{country}|{state}|{city}".encode("utf-8")).hexdigest()[:8], 16)
    base_rain = 600 + (seed % 1100)
    base_temp = round(16.0 + ((seed >> 4) % 160) / 10.0, 1)
    base_ph = round(5.8 + ((seed >> 8) % 18) / 10.0, 1)
    base_n = 68 + ((seed >> 12) % 30)
    base_p = 35 + ((seed >> 16) % 18)
    base_k = 38 + ((seed >> 20) % 18)

    z1_rain, z1_ph = base_rain + 80, round(min(7.5, base_ph + 0.2), 1)
    z2_rain, z2_ph = base_rain, base_ph
    z3_rain, z3_ph = max(250, base_rain - 120), round(max(5.2, base_ph - 0.3), 1)

    return [
        {
            "zone_name": f"{city} Riverine / Irrigated Alluvial Belt",
            "soil_type": "Alluvial Silt-Loam",
            "fertility_index": 1.10,
            "rain_mm": z1_rain,
            "temp_c": base_temp,
            "ph": z1_ph,
            "n": base_n + 12,
            "p": base_p + 6,
            "k": base_k + 6,
            "suitable_crops": _infer_crops_for_climate(z1_rain, base_temp, z1_ph),
        },
        {
            "zone_name": f"{city} Central Upland Cropping Zone",
            "soil_type": "Medium Clay-Loam",
            "fertility_index": 1.02,
            "rain_mm": z2_rain,
            "temp_c": base_temp,
            "ph": z2_ph,
            "n": base_n,
            "p": base_p,
            "k": base_k,
            "suitable_crops": _infer_crops_for_climate(z2_rain, base_temp, z2_ph),
        },
        {
            "zone_name": f"{city} Rainfed / Fringe Terrace",
            "soil_type": "Sandy Loam",
            "fertility_index": 0.93,
            "rain_mm": z3_rain,
            "temp_c": round(min(38.0, base_temp + 0.6), 1),
            "ph": z3_ph,
            "n": max(30, base_n - 14),
            "p": max(18, base_p - 8),
            "k": max(20, base_k - 8),
            "suitable_crops": _infer_crops_for_climate(z3_rain, base_temp + 0.6, z3_ph),
        },
    ]


def get_all_zones_flat():
    zones = []
    for country, states in LOCATIONS_DATA.items():
        for state, cities in states.items():
            for city, zlist in cities.items():
                for z in zlist:
                    zones.append({"country": country, "state": state, "city": city, **z})
    return zones


def get_city_zones(country: str, state: str, city: str):
    zlist = LOCATIONS_DATA.get(country, {}).get(state, {}).get(city)
    if zlist:
        return zlist
    return _generate_dynamic_zones(country or "India", state or "General", city or "Local")


def find_zone(country: str, state: str, city: str, zone_name: str):
    zlist = get_city_zones(country, state, city)
    for z in zlist:
        if z["zone_name"] == zone_name:
            return z
    return zlist[0]
