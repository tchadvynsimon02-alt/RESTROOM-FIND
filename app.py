import streamlit as st
import requests
import folium
import math
import time

from supabase import create_client
from streamlit_geolocation import streamlit_geolocation
from streamlit_folium import st_folium


# ==========================================
# LAVE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="LAVÉ",
    page_icon="🚻",
    layout="wide"
)

# ==========================================
# BRAND DESIGN
# ==========================================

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

.logo-box:nth-child(1) {animation-delay: .2s;}
.logo-box:nth-child(2) {animation-delay: .5s;}
.logo-box:nth-child(3) {animation-delay: .8s;}
.logo-box:nth-child(4) {animation-delay: 1.1s;}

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
    width: 100%;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# SUPABASE CONNECTION
# ==========================================

@st.cache_resource
def connect_database():

    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]

    return create_client(url, key)


try:
    supabase = connect_database()
    database_connected = True

except Exception as error:
    supabase = None
    database_connected = False
    database_error = str(error)


# ==========================================
# SESSION STATE
# ==========================================

defaults = {
    "entered": False,
    "latitude": None,
    "longitude": None,
    "restrooms": [],
    "search_performed": False,
    "search_location_name": ""
}

for key, value in defaults.items():

    if key not in st.session_state:
        st.session_state[key] = value


# ==========================================
# WELCOME SCREEN
# ==========================================

if not st.session_state.entered:

    st.markdown("""
<div style="text-align:center; margin-top:120px;">

    <span class="logo-box">L</span>
    <span class="logo-box">A</span>
    <span class="logo-box">V</span>
    <span class="logo-box">É</span>

    <p style="letter-spacing:3px; margin-top:30px;">
    FIND A RESTROOM. WHEREVER YOU ARE.
    </p>

</div>
""", unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1, 1])

    with col2:

        if st.button("EXPLORE LAVÉ"):

            st.session_state.entered = True
            st.rerun()


# ==========================================
# DISTANCE CALCULATION
# ==========================================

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


# ==========================================
# WORLDWIDE LOCATION SEARCH
# ==========================================

def search_location(place):

    url = "https://nominatim.openstreetmap.org/search"

    response = requests.get(
        url,
        params={
            "q": place,
            "format": "json",
            "limit": 1
        },
        headers={
            "User-Agent": "LAVE-RestroomFinder/1.0"
        },
        timeout=20
    )

    response.raise_for_status()

    results = response.json()

    if not results:
        return None

    return (
        float(results[0]["lat"]),
        float(results[0]["lon"])
    )


# ==========================================
# OPENSTREETMAP RESTROOM SEARCH
# ==========================================

def search_openstreetmap(lat, lon, radius):

    servers = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"
    ]

    query = f"""
    [out:json][timeout:45];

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

    errors = []

    for server in servers:

        try:

            response = requests.post(
                server,
                data={"data": query},
                headers={
                    "User-Agent": "LAVE-RestroomFinder/1.0"
                },
                timeout=60
            )

            response.raise_for_status()

            data = response.json()

            results = []

            for item in data.get("elements", []):

                tags = item.get("tags", {})

                if item["type"] == "node":

                    lat2 = item.get("lat")
                    lon2 = item.get("lon")

                else:

                    center = item.get("center", {})

                    lat2 = center.get("lat")
                    lon2 = center.get("lon")

                if lat2 is None or lon2 is None:
                    continue

                distance = calculate_distance(
                    lat, lon, lat2, lon2
                )

                results.append({

                    "name": tags.get(
                        "name", "Public Restroom"
                    ),

                    "lat": lat2,
                    "lon": lon2,

                    "distance": round(distance, 2),

                    "wheelchair": tags.get(
                        "wheelchair", "Unknown"
                    ),

                    "hours": tags.get(
                        "opening_hours", "Not listed"
                    ),

                    "fee": tags.get(
                        "fee", "Unknown"
                    ),

                    "access": tags.get(
                        "access", "Not specified"
                    ),

                    "changing_table": tags.get(
                        "changing_table", "Unknown"
                    ),

                    "source": "OpenStreetMap"

                })

            return results

        except Exception as error:

            errors.append(f"{server}: {error}")

    raise RuntimeError(
        "All OpenStreetMap services failed: "
        + " | ".join(errors)
    )


# ==========================================
# LAVE DATABASE SEARCH
# ==========================================

def search_lave_database(lat, lon, radius):

    if supabase is None:
        return []

    response = (
        supabase
        .table("restrooms")
        .select("*")
        .limit(1000)
        .execute()
    )

    results = []

    for item in response.data:

        if item.get("latitude") is None:
            continue

        if item.get("longitude") is None:
            continue

        distance = calculate_distance(
            lat,
            lon,
            float(item["latitude"]),
            float(item["longitude"])
        )

        if distance * 1000 <= radius:

            results.append({

                "name": item.get("name") or "LAVÉ Restroom",

                "lat": float(item["latitude"]),
                "lon": float(item["longitude"]),

                "distance": round(distance, 2),

                "wheelchair": item.get(
                    "wheelchair_accessible"
                ),

                "hours": item.get(
                    "opening_hours"
                ) or "Not listed",

                "fee": item.get("fee"),

                "access": item.get(
                    "access_type"
                ) or "Not specified",

                "changing_table": item.get(
                    "baby_changing"
                ),

                "source": "LAVÉ Database"

            })

    return results


# ==========================================
# COMBINE BOTH DATA SOURCES
# ==========================================

def combine_results(database_results, map_results):

    combined = list(database_results)

    for restroom in map_results:

        duplicate = False

        for existing in combined:

            distance = calculate_distance(
                restroom["lat"],
                restroom["lon"],
                existing["lat"],
                existing["lon"]
            )

            if distance < 0.05:

                duplicate = True
                break

        if not duplicate:
            combined.append(restroom)

    return sorted(
        combined,
        key=lambda x: x["distance"]
    )


# ==========================================
# MAIN APPLICATION
# ==========================================

if st.session_state.entered:

    st.markdown(
        "<h1>LAVÉ.</h1>",
        unsafe_allow_html=True
    )

    st.caption("RESTROOM DISCOVERY WORLDWIDE")

    if database_connected:
        st.success("LAVÉ DATABASE CONNECTED")

    else:
        st.warning(
            "LAVÉ DATABASE CONNECTION UNAVAILABLE"
        )

    st.divider()

    map_column, search_column = st.columns([1.3, 1])

    # ======================================
    # SEARCH PANEL
    # ======================================

    with search_column:

        st.subheader("FIND A RESTROOM")

        st.write("YOUR CURRENT LOCATION")

        location = streamlit_geolocation()

        if isinstance(location, dict):

            lat = location.get("latitude")
            lon = location.get("longitude")

            if lat is not None and lon is not None:

                st.session_state.latitude = lat
                st.session_state.longitude = lon

                st.success("Location detected!")

        st.divider()

        with st.form("worldwide_search"):

            place = st.text_input(
                "Search any location",
                placeholder="Boston, Toronto, London..."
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

                    st.session_state.search_location_name = place

                    st.success(f"Location found: {place}")

                else:

                    st.warning("Location not found.")

            except Exception as error:

                st.error("Location search failed.")
                st.write(str(error))

        radius = st.selectbox(
            "SEARCH RADIUS",
            [1000, 2000, 5000, 10000, 20000],
            index=3,
            format_func=lambda x: f"{x / 1000:g} km"
        )

        if st.button("FIND RESTROOMS NEARBY"):

            lat = st.session_state.latitude
            lon = st.session_state.longitude

            if lat is None or lon is None:

                st.warning(
                    "Please allow location access or search for a city."
                )

            else:

                with st.spinner(
                    "LAVÉ is searching for nearby restrooms..."
                ):

                    try:

                        database_results = search_lave_database(
                            lat, lon, radius
                        )

                        map_results = search_openstreetmap(
                            lat, lon, radius
                        )

                        final_results = combine_results(
                            database_results,
                            map_results
                        )

                        st.session_state.restrooms = final_results

                        st.session_state.search_performed = True

                        st.session_state.database_count = len(database_results)

                        st.session_state.osm_count = len(map_results)

                    except Exception as error:

                        st.error(
                            "Restroom search encountered an error."
                        )

                        st.code(str(error))

    # ======================================
    # INTERACTIVE MAP
    # ======================================

    with map_column:

        st.subheader("INTERACTIVE MAP")

        lat = st.session_state.latitude
        lon = st.session_state.longitude

        if lat is not None and lon is not None:

            map_object = folium.Map(
                location=[lat, lon],
                zoom_start=14,
                tiles="CartoDB dark_matter"
            )

            folium.Marker(
                [lat, lon],
                tooltip="Your Location",
                icon=folium.Icon(
                    color="blue",
                    icon="user",
                    prefix="fa"
                )
            ).add_to(map_object)

            for restroom in st.session_state.restrooms:

                folium.Marker(

                    [restroom["lat"], restroom["lon"]],

                    tooltip=restroom["name"],

                    popup=f"""
                    <b>{restroom['name']}</b><br>
                    Distance: {restroom['distance']} km<br>
                    Source: {restroom['source']}<br>
                    Accessibility: {restroom['wheelchair']}
                    """,

                    icon=folium.DivIcon(
                        html="""
                        <div style="
                            background:#B6FF00;
                            width:36px;
                            height:36px;
                            border-radius:50%;
                            display:flex;
                            align-items:center;
                            justify-content:center;
                            border:2px solid white;
                            font-size:18px;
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

        else:

            st.info(
                "Search for a location to display the map."
            )

    # ======================================
    # SEARCH RESULTS
    # ======================================

    if st.session_state.search_performed:

        st.divider()

        st.subheader("RESTROOM RESULTS")

        st.write(
            "OpenStreetMap listings:",
            st.session_state.osm_count
        )

        st.write(
            "LAVÉ database listings:",
            st.session_state.database_count
        )

        results = st.session_state.restrooms

        if results:

            st.success(
                f"Found {len(results)} restroom listings!"
            )

            for restroom in results:

                with st.container():

                    st.markdown(
                        f"### 🚻 {restroom['name']}"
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

                    st.write(
                        f"Access: {restroom['access']}"
                    )

                    st.caption(
                        f"Source: {restroom['source']}"
                    )

                    st.divider()

        else:

            st.warning(
                "No restroom listings were returned. "
                "Try another location or search radius."
            )

    st.caption(
        "LAVÉ | FIND A RESTROOM. WHEREVER YOU ARE."
    )

    st.caption(
        "Map data © OpenStreetMap contributors."
    )
