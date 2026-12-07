import streamlit as st
import requests
import folium
import math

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
# SUPABASE DATABASE CONNECTION
# ==========================================

@st.cache_resource
def connect_database():

    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]

    return create_client(url, key)


try:

    supabase = connect_database()
    database_connected = True
    database_error = None

except Exception as error:

    supabase = None
    database_connected = False
    database_error = str(error)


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

.logo-box:nth-child(1) {
    animation-delay: 0.2s;
}

.logo-box:nth-child(2) {
    animation-delay: 0.5s;
}

.logo-box:nth-child(3) {
    animation-delay: 0.8s;
}

.logo-box:nth-child(4) {
    animation-delay: 1.1s;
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
    width: 100%;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# SESSION STATE
# ==========================================

if "entered" not in st.session_state:
    st.session_state.entered = False

if "latitude" not in st.session_state:
    st.session_state.latitude = None

if "longitude" not in st.session_state:
    st.session_state.longitude = None

if "restrooms" not in st.session_state:
    st.session_state.restrooms = []

if "search_performed" not in st.session_state:
    st.session_state.search_performed = False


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
        timeout=20
    )

    response.raise_for_status()

    results = response.json()

    if results:

        return (
            float(results[0]["lat"]),
            float(results[0]["lon"])
        )

    return None


# ==========================================
# OPENSTREETMAP RESTROOM SEARCH
# ==========================================

def find_openstreetmap_restrooms(lat, lon, radius):

    servers = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"
    ]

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

    last_error = None

    for server in servers:

        try:

            response = requests.post(
                server,
                data={"data": query},
                headers={
                    "User-Agent": "LAVE-RestroomFinder/1.0"
                },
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
                    ),

                    "source": "OpenStreetMap"

                })

            return restrooms

        except (requests.RequestException, ValueError) as error:

            last_error = error

    raise RuntimeError(
        f"All restroom search services failed: {last_error}"
    )


# ==========================================
# LAVE DATABASE SEARCH
# ==========================================

def find_lave_restrooms(lat, lon, radius):

    if supabase is None:
        return []

    response = (
        supabase
        .table("restrooms")
        .select("*")
        .limit(1000)
        .execute()
    )

    restrooms = []

    for item in response.data:

        distance = calculate_distance(
            lat,
            lon,
            float(item["latitude"]),
            float(item["longitude"])
        )

        if distance * 1000 > radius:
            continue

        restrooms.append({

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

    return restrooms


# ==========================================
# REMOVE DUPLICATES
# ==========================================

def combine_restrooms(lave_data, osm_data):

    combined = list(lave_data)

    for osm in osm_data:

        duplicate = False

        for existing in combined:

            distance = calculate_distance(
                osm["lat"],
                osm["lon"],
                existing["lat"],
                existing["lon"]
            )

            if distance < 0.05:

                duplicate = True
                break

        if not duplicate:

            combined.append(osm)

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

    # DATABASE STATUS

    if database_connected:

        st.success("LAVÉ DATABASE CONNECTED")

    else:

        st.warning(
            "LAVÉ DATABASE CONNECTION UNAVAILABLE"
        )

        with st.expander("Database connection details"):

            st.write(database_error)

    st.divider()

    map_column, search_column = st.columns([1.3, 1])

    # ======================================
    # SEARCH PANEL
    # ======================================

    with search_column:

        st.subheader("FIND A RESTROOM")

        # Automatic location permission request

        st.write("YOUR CURRENT LOCATION")

        location = streamlit_geolocation()

        if isinstance(location, dict):

            lat = location.get("latitude")
            lon = location.get("longitude")

            if lat is not None and lon is not None:

                st.session_state.latitude = lat
                st.session_state.longitude = lon

                st.success("Location detected!")

        # Manual location search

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

                    st.session_state.search_performed = False

                    st.success("Location found!")

                else:

                    st.warning("Location not found.")

            except requests.RequestException as error:

                st.error("Location search unavailable.")

                st.write(str(error))

        # Search radius

        radius = st.selectbox(
            "SEARCH DISTANCE",
            [500, 1000, 2000, 5000, 10000],
            index=4,
            format_func=lambda x: (
                f"{x / 1000:g} km"
                if x >= 1000
                else f"{x} meters"
            )
        )

        # Find nearby restrooms

        if st.button("FIND NEARBY RESTROOMS"):

            lat = st.session_state.latitude
            lon = st.session_state.longitude

            if lat is None or lon is None:

                st.warning(
                    "Please allow location access or search for a city."
                )

            else:

                with st.spinner(
                    "Searching worldwide restroom data..."
                ):

                    try:

                        lave_data = find_lave_restrooms(
                            lat,
                            lon,
                            radius
                        )

                        osm_data = find_openstreetmap_restrooms(
                            lat,
                            lon,
                            radius
                        )

                        st.session_state.restrooms = combine_restrooms(
                            lave_data,
                            osm_data
                        )

                        st.session_state.search_performed = True

                    except Exception as error:

                        st.error(
                            "Restroom search temporarily unavailable."
                        )

                        st.write(
                            "Technical details:",
                            str(error)
                        )

    # ======================================
    # MAP DISPLAY
    # ======================================

    with map_column:

        st.subheader("INTERACTIVE MAP")

        lat = st.session_state.latitude
        lon = st.session_state.longitude

        if lat is not None and lon is not None:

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

            for restroom in st.session_state.restrooms:

                folium.Marker(

                    location=[
                        restroom["lat"],
                        restroom["lon"]
                    ],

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

        else:

            st.info(
                "Your map will appear once your location is detected "
                "or a location is searched."
            )

    # ======================================
    # RESTROOM LISTINGS
    # ======================================

    if st.session_state.search_performed:

        st.divider()

        st.subheader("NEARBY RESTROOMS")

        results = st.session_state.restrooms

        if results:

            st.success(
                f"LAVÉ found {len(results)} restroom listings."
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
                        f"Information source: {restroom['source']}"
                    )

                    st.divider()

        else:

            st.warning(
                "No restroom listings were found in this area. "
                "Try another location or search radius."
            )

    # ======================================
    # FOOTER
    # ======================================

    st.caption(
        "LAVÉ | FIND A RESTROOM. WHEREVER YOU ARE."
    )

    st.caption(
        "Map data © OpenStreetMap contributors."
    )
