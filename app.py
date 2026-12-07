from supabase import create_client

# Connect to LAVÉ database

SUPABASE_URL = st.secrets["SUPABASE_URL"]
SUPABASE_KEY = st.secrets["SUPABASE_KEY"]

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)

# TEST LAVE DATABASE CONNECTION

try:

    response = (
        supabase
        .table("restrooms")
        .select("id")
        .limit(1)
        .execute()
    )

    st.success("LAVÉ DATABASE CONNECTED!")

except Exception as error:

    st.error("Database connection failed.")
    st.write(str(error))


import streamlit as st
import requests
import folium
import math

from streamlit_geolocation import streamlit_geolocation
from streamlit_folium import st_folium


# --------------------------------
# CONFIGURATION
# --------------------------------

st.set_page_config(
    page_title="LAVÉ",
    page_icon="🚻",
    layout="wide"
)

# --------------------------------
# BRAND DESIGN
# --------------------------------

st.markdown("""
<style>

.stApp {
    background-color: #080808;
    color: white;
}

* {
    font-family: 'Courier New', monospace;
}

h1, h2, h3 {
    color: #B6FF00;
}

.logo-box {
    display: inline-block;
    border: 2px solid #B6FF00;
    color: #B6FF00;
    font-size: 55px;
    padding: 10px 18px;
    margin: 5px;
    animation: appear 0.8s ease forwards;
    opacity: 0;
}

@keyframes appear {
    from {
        opacity: 0;
        transform: translateY(20px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

div.stButton > button {
    background-color: #B6FF00;
    color: black;
    border-radius: 4px;
    font-weight: bold;
}

</style>
""", unsafe_allow_html=True)


# --------------------------------
# SESSION STATE
# --------------------------------

if "entered" not in st.session_state:
    st.session_state.entered = False

if "latitude" not in st.session_state:
    st.session_state.latitude = None

if "longitude" not in st.session_state:
    st.session_state.longitude = None


# --------------------------------
# WELCOME SCREEN
# --------------------------------

# WELCOME SCREEN

if not st.session_state.entered:

    st.markdown("""
<div class="lave-logo">
    <div class="logo-box">L</div>
    <div class="logo-box">A</div>
    <div class="logo-box">V</div>
    <div class="logo-box">É</div>
</div>

<div class="tagline">
    FIND A RESTROOM. WHEREVER YOU ARE.
</div>
""", unsafe_allow_html=True)

    st.write("")

    col1, col2, col3 = st.columns([1, 1, 1])

    with col2:

        if st.button("EXPLORE LAVÉ"):

            st.session_state.entered = True
            st.rerun()

# --------------------------------
# DISTANCE CALCULATOR
# --------------------------------

def calculate_distance(lat1, lon1, lat2, lon2):

    radius = 6371

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return radius * 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )


# --------------------------------
# WORLDWIDE LOCATION SEARCH
# --------------------------------

def search_location(place):

    url = "https://nominatim.openstreetmap.org/search"

    headers = {
        "User-Agent": "LAVE-RestroomFinder/1.0"
    }

    response = requests.get(
        url,
        params={
            "q": place,
            "format": "json",
            "limit": 1
        },
        headers=headers,
        timeout=15
    )

    response.raise_for_status()

    results = response.json()

    if results:

        return (
            float(results[0]["lat"]),
            float(results[0]["lon"])
        )

    return None


# --------------------------------
# FIND RESTROOMS
# --------------------------------

def find_restrooms(lat, lon, radius):

    url = "https://overpass-api.de/api/interpreter"

    query = f"""
    [out:json][timeout:30];

    (
      node["amenity"="toilets"]
      (around:{radius},{lat},{lon});

      way["amenity"="toilets"]
      (around:{radius},{lat},{lon});

      relation["amenity"="toilets"]
      (around:{radius},{lat},{lon});
    );

    out center tags;
    """

    response = requests.post(
        url,
        data={"data": query},
        timeout=45
    )

    response.raise_for_status()

    data = response.json()

    restrooms = []

    for item in data.get("elements", []):

        tags = item.get("tags", {})

        if item["type"] == "node":

            restroom_lat = item.get("lat")
            restroom_lon = item.get("lon")

        else:

            center = item.get("center", {})

            restroom_lat = center.get("lat")
            restroom_lon = center.get("lon")

        if restroom_lat is None or restroom_lon is None:
            continue

        distance = calculate_distance(
            lat,
            lon,
            restroom_lat,
            restroom_lon
        )

        restrooms.append({

            "name": tags.get(
                "name",
                "Public Restroom"
            ),

            "lat": restroom_lat,

            "lon": restroom_lon,

            "distance": round(distance, 2),

            "wheelchair": tags.get(
                "wheelchair",
                "Unknown"
            ),

            "hours": tags.get(
                "opening_hours",
                "Not listed"
            ),

            "fee": tags.get(
                "fee",
                "Unknown"
            ),

            "access": tags.get(
                "access",
                "Not specified"
            ),

            "changing_table": tags.get(
                "changing_table",
                "Unknown"
            )

        })

    return sorted(
        restrooms,
        key=lambda x: x["distance"]
    )


# --------------------------------
# MAIN APPLICATION
# --------------------------------

if st.session_state.entered:

    st.markdown(
        "<h1>LAVÉ.</h1>",
        unsafe_allow_html=True
    )

    st.caption("RESTROOM DISCOVERY WORLDWIDE")

    # Automatically request browser location
    st.subheader("YOUR LOCATION")

    location = streamlit_geolocation()

    if isinstance(location, dict):

        lat = location.get("latitude")
        lon = location.get("longitude")

        if lat is not None and lon is not None:

            st.session_state.latitude = lat
            st.session_state.longitude = lon

    st.divider()

    map_column, search_column = st.columns(
        [1.3, 1]
    )

    with search_column:

        st.subheader("FIND A RESTROOM")

        with st.form("location_search"):

            place = st.text_input(
                "Search anywhere",
                placeholder="City, address, landmark..."
            )

            search_button = st.form_submit_button(
                "SEARCH LOCATION"
            )

        if search_button and place:

            try:

                coordinates = search_location(place)

                if coordinates:

                    st.session_state.latitude = coordinates[0]
                    st.session_state.longitude = coordinates[1]

                    st.success("Location found!")

                else:

                    st.warning("Location not found.")

            except requests.RequestException:

                st.error("Location search temporarily unavailable.")

        st.divider()

        radius = st.selectbox(
            "SEARCH DISTANCE",
            [500, 1000, 2000, 5000, 10000],
            index=4,
            format_func=lambda x: f"{x / 1000:g} km"
            if x >= 1000 else f"{x} meters"
        )

        if st.button("FIND NEAR ME"):

            st.info(
                "Allow location access in your browser "
                "to use your current position."
            )

    # --------------------------------
    # MAP DISPLAY
    # --------------------------------

    with map_column:

        st.subheader("INTERACTIVE MAP")

        lat = st.session_state.latitude
        lon = st.session_state.longitude

        if lat is not None and lon is not None:

            try:

                restrooms = find_restrooms(
                    lat,
                    lon,
                    radius
                )

                map_object = folium.Map(
                    location=[lat, lon],
                    zoom_start=15,
                    tiles="CartoDB dark_matter"
                )

                # User location

                folium.Marker(
                    [lat, lon],
                    tooltip="Your Location",
                    icon=folium.Icon(
                        color="blue",
                        icon="user",
                        prefix="fa"
                    )
                ).add_to(map_object)

                # Restroom markers

                for restroom in restrooms:

                    folium.Marker(

                        location=[
                            restroom["lat"],
                            restroom["lon"]
                        ],

                        tooltip=restroom["name"],

                        popup=f"""
                        <b>{restroom['name']}</b><br>
                        Distance: {restroom['distance']} km<br>
                        Wheelchair: {restroom['wheelchair']}<br>
                        Hours: {restroom['hours']}
                        """,

                        icon=folium.DivIcon(
                            html="""
                            <div style="
                                background:#B6FF00;
                                width:34px;
                                height:34px;
                                border-radius:50%;
                                display:flex;
                                align-items:center;
                                justify-content:center;
                                border:2px solid white;
                                color:black;
                                font-size:17px;
                            ">🚻</div>
                            """
                        )

                    ).add_to(map_object)

                st_folium(
                    map_object,
                    width=None,
                    height=600,
                    use_container_width=True,
                    key="lave_map"
                )

                st.success(
                    f"{len(restrooms)} restroom listings found."
                )

                # --------------------------------
                # RESTROOM LISTINGS
                # --------------------------------

                st.subheader("NEARBY RESTROOMS")

                for restroom in restrooms:

                    with st.container():

                        st.markdown(
                            f"### {restroom['name']}"
                        )

                        st.write(
                            f"Distance: {restroom['distance']} km"
                        )

                        st.write(
                            f"Accessibility: {restroom['wheelchair']}"
                        )

                        st.write(
                            f"Opening hours: {restroom['hours']}"
                        )

                        st.write(
                            f"Fee: {restroom['fee']}"
                        )

                        st.divider()

            except requests.RequestException:

                st.error(
                    "The restroom database is temporarily "
                    "unavailable. Please try again."
                )

        else:

            st.info(
                "LAVÉ needs your location to display "
                "nearby restrooms. You can also search "
                "for a city or address."
            )

    st.caption(
        "LAVÉ | Restroom discovery wherever you go."
    )

    st.caption(
        "Map data © OpenStreetMap contributors."
    )
