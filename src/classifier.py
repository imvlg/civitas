
import ast
import pandas as pd


FUNCTION_GROUPS = {
    "education": {
        "education",
        "educational_facility",
        "educational_service",
        "place_of_learning",
        "elementary_school",
        "middle_school",
        "high_school",
        "preschool",
        "specialty_school",
        "college_university",
        "campus_building",
        "tutoring_service",
        "library",
    },

    "healthcare": {
        "health_care",
        "hospital",
        "specialty_hospital",
        "outpatient_care_facility",
        "emergency_department",
        "emergency_or_urgent_care_facility",
        "primary_care_or_general_clinic",
        "dental_clinic",
        "behavioral_or_mental_health_clinic",
        "vision_or_eye_care_clinic",
        "pediatric_clinic",
        "specialized_health_care",
        "specialized_medical_facility",
        "medical_service",
        "diagnostics_imaging_or_lab_service",
        "physical_medicine_and_rehabilitation",
        "reproductive_perinatal_and_womens_care",
        "surgery",
        "pharmacy_and_drug_store",
        "wellness_service",
        "complementary_and_alternative_medicine",
    },

    "transport": {
        "airport",
        "air_transport_facility_or_service",
        "train_station",
        "rail_facility_or_service",
        "public_transit_facility_or_service",
        "taxi_or_ride_share_service",
        "travel_and_transportation",
        "parking",
        "parking_garage",
        "parking_lot",
        "marina",
        "pier",
        "ev_charging_station",
    },

    "commerce": {
        "restaurant",
        "fast_food_restaurant",
        "casual_eatery",
        "cafe",
        "coffee_shop",
        "food_service",
        "food_and_drink",
        "food_court",
        "food_truck_stand",
        "smoothie_juice_bar",
        "non_alcoholic_beverage_venue",
        "bar",
        "lounge",
        "nightlife_venue",
        "alcoholic_beverage_venue",
        "brewery",
        "distillery",
        "winery",

        "shopping",
        "shopping_mall",
        "superstore",
        "department_store",
        "warehouse_club_store",
        "discount_store",
        "convenience_store",
        "market",
        "farmers_market",
        "fashion_and_apparel_store",
        "personal_care_and_beauty_store",
        "personal_or_beauty_service",
        "food_and_beverage_store",
        "hardware_home_and_garden_store",
        "electronics_store",
        "books_music_and_video_store",
        "musical_instrument_and_pro_audio_store",
        "arts_crafts_and_hobby_store",
        "sporting_goods_store",
        "vehicle_parts_store",
        "vehicle_dealer",
        "auto_dealer",
        "animal_and_pet_store",
        "office_supply_store",
        "flowers_and_gifts_store",
        "toys_and_games_store",
        "second_hand_store",
        "specialty_store",

        "automotive_service",
        "vehicle_service",
        "home_service",
        "laundry_service",
        "travel_service",
        "event_or_party_service",
        "professional_service",
        "financial_service",
        "bank_or_credit_union",
        "atm",
        "real_estate_service",
        "housing_or_property_service",
        "attorney_or_law_firm",
        "legal_service",
        "design_service",
        "technical_service",
        "media_service",
        "telecommunications_service",
        "printing_service",
        "shipping_or_delivery_service",
        "rental_service",
        "recreational_equipment_rental",
        "animal_or_pet_service",
        "family_service",
        "hotel",
        "lodging",
        "private_lodging",
        "bed_and_breakfast",
        "resort",
        "campground",
        "rv_park",
        "apartment",
    },

    "public_services": {
        "government_department",
        "government_office",
        "community_and_government",
        "civic_center",
        "civic_organization",
        "embassy",
        "police_station",
        "fire_station",
        "courthouse",
        "jail_or_prison",
        "social_or_community_service",
        "public_utility",
        "electric_utility_provider",
        "water_utility_provider",
        "natural_gas_utility_provider",
        "public_restroom",
        "military_base",
        "military_site",
    },

    "culture_leisure": {
        "arts_and_entertainment",
        "arts_and_crafts_space",
        "art_gallery",
        "cultural_center",
        "museum",
        "science_attraction",
        "planetarium",
        "aquarium",
        "zoo",
        "animal_attraction",
        "amusement_attraction",
        "amusement_park",
        "arcade",
        "casino",
        "gaming_venue",
        "comedy_club",
        "dance_club",
        "event_venue",
        "fairgrounds",
        "festival_venue",
        "movie_theater",
        "theatre_venue",
        "performing_arts_venue",
        "music_venue",
        "radio_station",
        "television_station",
        "ticket_office_or_booth",
        "historic_site",
        "castle",
        "fort",
        "memorial_site",
        "monument",
        "sculpture_statue",
        "street_art",

        "park",
        "national_park",
        "nature_reserve",
        "garden",
        "dog_park",
        "playground",
        "public_fountain",
        "public_plaza",
        "beach",
        "golf_course",
        "sports_and_recreation",
        "sport_or_fitness_facility",
        "sport_or_recreation_club",
        "sport_league",
        "sport_team",
        "sport_court",
        "sport_field",
        "stadium_arena",
        "gym",
        "fitness_studio",
        "swimming_pool",
        "skate_park",
        "skating_rink",
        "recreational_trail_or_path",
        "hot_springs",
        "social_club",
        "community_center",
        "youth_organization",
    },
}


def build_category_lookup():
    lookup = {}

    for function, categories in FUNCTION_GROUPS.items():
        for category in categories:
            if category in lookup:
                raise ValueError(
                    f"Duplicate category '{category}' "
                    f"in '{lookup[category]}' and '{function}'."
                )

            lookup[category] = function

    return lookup


CATEGORY_LOOKUP = build_category_lookup()


def extract_taxonomy_tokens(taxonomy):
    if isinstance(taxonomy, str):
        try:
            taxonomy = ast.literal_eval(taxonomy)
        except (ValueError, SyntaxError):
            return []

    if not isinstance(taxonomy, dict):
        return []

    tokens = []

    primary = taxonomy.get("primary")

    if isinstance(primary, str):
        tokens.append(primary.lower())

    hierarchy = taxonomy.get("hierarchy")

    if isinstance(hierarchy, list):
        tokens.extend(
            item.lower()
            for item in reversed(hierarchy)
            if isinstance(item, str)
        )

    alternates = taxonomy.get("alternates")

    if isinstance(alternates, list):
        tokens.extend(
            item.lower()
            for item in alternates
            if isinstance(item, str)
        )

    return tokens


def classify_row(row):
    basic_category = row.get("basic_category")

    # Prefer the explicit Overture basic_category.
    if isinstance(basic_category, str):
        category = basic_category.strip().lower()

        if category in CATEGORY_LOOKUP:
            return CATEGORY_LOOKUP[category]

    tokens = extract_taxonomy_tokens(row.get("taxonomy"))

    for token in tokens:
        if token in CATEGORY_LOOKUP:
            return CATEGORY_LOOKUP[token]

    return None


def classify_places(gdf):
    if "basic_category" not in gdf.columns:
        raise ValueError(
            "Places dataset is missing the 'basic_category' column."
        )

    result = gdf.copy()

    result["function"] = result.apply(
        classify_row,
        axis=1,
    )

    return result


def classification_summary(gdf):
    if "function" not in gdf.columns:
        raise ValueError(
            "Dataset must be classified before generating a summary."
        )

    total = len(gdf)
    classified = int(gdf["function"].notna().sum())

    return {
        "total": total,
        "classified": classified,
        "unclassified": total - classified,
        "coverage_percent": round(
            classified / total * 100,
            2,
        ) if total else 0,
    }
