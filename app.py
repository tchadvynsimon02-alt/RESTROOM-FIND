import math
import requests
import folium
import streamlit as st

from supabase import create_client
from streamlit_geolocation import streamlit_geolocation
from streamlit_folium import st_folium

st.set_page_config(page_title="LAVÉ", page_icon="🚻", layout="wide", initial_sidebar_state="collapsed")

# Session state
defaults = {
    "entered": False,
    "latitude": None,
    "longitude": None,
    "restrooms": [],
    "search_performed": False,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# Branding
st.markdown("""
<style>
.stApp { background: #080808; color: white; }
* { font-family: 'Courier New', monospace; }
.logo-container { display:flex; justify-content:center; gap:12px; margin-top:130px; }
.logo-box {
    width:85px; height:90px; border:2px solid #B6FF00;
    display:flex; align-items:center; justify-content:center;
    color:#B6FF00; font-size:55px; animation:appear .8s ease forwards; opacity:0;
}
.logo-box:nth-child(1) {animation-delay:.2s;}
.logo-box:nth-child(2) {animation-delay:.5s;}
.logo-box:nth-child(3) {animation-delay:.8s;}
.logo-box:nth-child(4) {animation-delay:1.1s;}
@keyframes appear {
    from {opacity:0; transform:translateY(20px);}
    to {opacity:1; transform:translateY(0);}
}
.tagline {text-align:center; color:white; letter-spacing:3px; margin-top:30px; font-size:14px;}
div.stButton > button {background:#B6FF00; color:black; border:none; border-radius:4px; font-weight:bold; width:100%;}
h1, h2, h3 {color:#B6FF00;}
</style>
""", unsafe_allow_html=True)

# Supabase connection
@st.cache_resource
def connect_database():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

try:
    supabase = connect_database()
    database_connected = True
except Exception:
    supabase = None
    database_connected = False

# Welcome screen
if not st.session_state.entered:
    st.markdown("""
    <div class="logo-container">
        <div class="logo-box">L</div><div class="logo-box">A</div>
        <div class="logo-box">V</div><div class="logo-box">É</div>
    </div>
    <div class="tagline">FIND A RESTROOM. WHEREVER YOU ARE.</div>
    """, unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1, 1])
    with center:
        if st.button("EXPLORE LAVÉ"):
            st.session_state.entered = True
            st.rerun()
    st.stop()

# Distance calculation
def calculate_distance(lat1, lon1, lat2, lon2):
    radius = 6371
    lat1, lat2 = math.radians(float(lat1)), math.radians(float(lat2))
    dlat = math.radians(float(lat2) - float(lat1))
    dlon = math.radians(float(lon2) - float(lon1))
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def display_value(value, fallback="Not listed"):
    return fallback if value is None or str(value).strip() == "" else str(value)

def yes_no_unknown(value):
    if value is True:
        return "Yes"
    if value is False:
        return "No"
    value = str(value).strip().lower()
    if value in ("yes", "true", "1"):
        return "Yes"
    if value in ("no", "false", "0"):
        return "No"
    return "Unknown"

# Worldwide location search
def search_location(place):
    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": place, "format": "json", "limit": 1},
        headers={"User-Agent": "LAVE-RestroomFinder/1.0"},
        timeout=20,
    )
    response.raise_for_status()
    results = response.json()
    if not results:
        return None
    return float(results[0]["lat"]), float(results[0]["lon"])

# OpenStreetMap restroom search
def search_openstreetmap(lat, lon, radius):
    servers = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]
    query = f"""
    [out:json][timeout:45];
    (
      node["amenity"="toilets"](around:{radius},{lat},{lon});
      way["amenity"="toilets"](around:{radius},{lat},{lon});
      relation["amenity"="toilets"](around:{radius},{lat},{lon});
    );
    out center tags;
    """
    errors = []
    for server in servers:
        try:
            response = requests.post(
                server,
                data={"data": query},
                headers={"User-Agent": "LAVE-RestroomFinder/1.0"},
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()
            results = []
            for item in data.get("elements", []):
                tags = item.get("tags", {})
                if item["type"] == "node":
                    lat2, lon2 = item.get("lat"), item.get("lon")
                else:
                    center = item.get("center", {})
                    lat2, lon2 = center.get("lat"), center.get("lon")
                if lat2 is None or lon2 is None:
                    continue
                address_parts = [
                    tags.get("addr:housenumber"),
                    tags.get("addr:street"),
                    tags.get("addr:city"),
                ]
                results.append({
                    "name": tags.get("name", "Public Restroom"),
                    "lat": float(lat2),
                    "lon": float(lon2),
                    "distance": round(calculate_distance(lat, lon, lat2, lon2), 2),
                    "address": ", ".join(x for x in address_parts if x) or "Address not listed",
                    "city": tags.get("addr:city", "Not listed"),
                    "country": tags.get("addr:country", "Not listed"),
                    "wheelchair": tags.get("wheelchair", "Unknown"),
                    "baby_changing": tags.get("changing_table", "Unknown"),
                    "hours": tags.get("opening_hours", "Not listed"),
                    "fee": tags.get("fee", "Unknown"),
                    "access_type": tags.get("access", "Not listed"),
                    "source": "OpenStreetMap",
                })
            return results
        except Exception as error:
            errors.append(str(error))
    raise RuntimeError("OpenStreetMap services failed: " + " | ".join(errors))

# LAVÉ database search
def search_database(lat, lon, radius):
    if supabase is None:
        return []
    response = supabase.table("restrooms").select("*").limit(1000).execute()
    results = []
    for item in response.data:
        if item.get("latitude") is None or item.get("longitude") is None:
            continue
        restroom_lat = float(item["latitude"])
        restroom_lon = float(item["longitude"])
        distance = calculate_distance(lat, lon, restroom_lat, restroom_lon)
        if distance * 1000 <= radius:
            results.append({
                "name": item.get("name") or "LAVÉ Restroom",
                "lat": restroom_lat,
                "lon": restroom_lon,
                "distance": round(distance, 2),
                "address": item.get("address") or "Address not listed",
                "city": item.get("city") or "Not listed",
                "country": item.get("country") or "Not listed",
                "wheelchair": item.get("wheelchair_accessible", "Unknown"),
                "baby_changing": item.get("baby_changing", "Unknown"),
                "hours": item.get("opening_hours") or "Not listed",
                "fee": item.get("fee") or "Unknown",
                "access_type": item.get("access_type") or "Not listed",
                "cleanliness_rating": item.get("cleanliness_rating"),
                "verification_status": item.get("verification_status", "unverified"),
                "source": "LAVÉ Database",
            })
    return results

# Expandable restroom information card
def show_restroom_card(restroom):
    title = f"🚻 {display_value(restroom.get('name'), 'Public Restroom')}  ·  {restroom.get('distance', '?')} km"
    with st.expander(title):
        st.markdown(f"### {display_value(restroom.get('name'), 'Public Restroom')}")
        st.write(f"**Distance:** {restroom.get('distance', '?')} km")
        st.write(f"**Address:** {display_value(restroom.get('address'))}")
        st.write(f"**City:** {display_value(restroom.get('city'))}")
        st.write(f"**Country:** {display_value(restroom.get('country'))}")
        st.divider()
        left, right = st.columns(2)
        with left:
            st.write(f"**Opening hours:** {display_value(restroom.get('hours'))}")
            st.write(f"**Wheelchair accessible:** {yes_no_unknown(restroom.get('wheelchair'))}")
            st.write(f"**Baby changing:** {yes_no_unknown(restroom.get('baby_changing'))}")
        with right:
            st.write(f"**Fee:** {display_value(restroom.get('fee'), 'Unknown')}")
            st.write(f"**Access:** {display_value(restroom.get('access_type'))}")
            if restroom.get("cleanliness_rating") is not None:
                st.write(f"**Cleanliness rating:** {restroom['cleanliness_rating']}")
        st.divider()
        st.caption(f"Source: {display_value(restroom.get('source'), 'Unknown')}")
        if restroom.get("verification_status"):
            status = str(restroom["verification_status"]).replace("_", " ").title()
            st.caption(f"Verification: {status}")
        st.caption("Some details may not be available or independently verified.")

# Main app
st.markdown("<h1>LAVÉ.</h1>", unsafe_allow_html=True)
st.caption("RESTROOM DISCOVERY WORLDWIDE")
if database_connected:
    st.success("LAVÉ DATABASE CONNECTED")
else:
    st.warning("LAVÉ DATABASE CONNECTION UNAVAILABLE")

map_column, search_column = st.columns([1.3, 1])

with search_column:
    st.subheader("FIND A RESTROOM")
    location = streamlit_geolocation()
    if isinstance(location, dict) and location.get("latitude") is not None:
        st.session_state.latitude = location["latitude"]
        st.session_state.longitude = location["longitude"]
        st.success("Location detected!")

    with st.form("search_form"):
        place = st.text_input("Search anywhere", placeholder="Boston, Toronto, London...")
        search_button = st.form_submit_button("SEARCH LOCATION")

    if search_button and place:
        try:
            coordinates = search_location(place)
            if coordinates:
                st.session_state.latitude, st.session_state.longitude = coordinates
                st.session_state.search_performed = False
                st.session_state.restrooms = []
                st.success("Location found!")
            else:
                st.warning("Location not found.")
        except requests.RequestException as error:
            st.error(f"Location search failed: {error}")

    radius = st.selectbox(
        "SEARCH RADIUS",
        [1000, 2000, 5000, 10000, 20000],
        index=3,
        format_func=lambda x: f"{x / 1000:g} km",
    )

    if st.button("FIND RESTROOMS NEARBY"):
        lat, lon = st.session_state.latitude, st.session_state.longitude
        if lat is None or lon is None:
            st.warning("Please share your location or search a city.")
        else:
            try:
                with st.spinner("Searching for restrooms..."):
                    database_results = search_database(lat, lon, radius)
                    osm_results = search_openstreetmap(lat, lon, radius)
                    combined = list(database_results)
                    for restroom in osm_results:
                        duplicate = any(
                            calculate_distance(
                                restroom["lat"], restroom["lon"],
                                existing["lat"], existing["lon"]
                            ) < 0.05
                            for existing in combined
                        )
                        if not duplicate:
                            combined.append(restroom)
                    st.session_state.restrooms = sorted(combined, key=lambda x: x["distance"])
                    st.session_state.search_performed = True
                    st.session_state.osm_count = len(osm_results)
                    st.session_state.database_count = len(database_results)
            except Exception as error:
                st.error("Restroom search failed.")
                st.code(str(error))

with map_column:
    st.subheader("INTERACTIVE MAP")
    lat, lon = st.session_state.latitude, st.session_state.longitude
    if lat is not None and lon is not None:
        map_object = folium.Map(location=[lat, lon], zoom_start=14, tiles="CartoDB dark_matter")
        folium.Marker([lat, lon], tooltip="Your Location").add_to(map_object)
        for restroom in st.session_state.restrooms:
            folium.Marker(
                [restroom["lat"], restroom["lon"]],
                tooltip=restroom["name"],
                popup=f"{restroom['name']} - {restroom['distance']} km",
                icon=folium.DivIcon(html="""
                    <div style="background:#B6FF00;width:36px;height:36px;border-radius:50%;
                    display:flex;align-items:center;justify-content:center;border:2px solid white;
                    font-size:18px;">🚻</div>
                """),
            ).add_to(map_object)
        st_folium(map_object, height=600, use_container_width=True, key="lave_map")
    else:
        st.info("Search for a location to display the map.")

# Results and information cards
if st.session_state.search_performed:
    st.divider()
    st.subheader("RESTROOM RESULTS")
    count_col1, count_col2 = st.columns(2)
    with count_col1:
        st.metric("OpenStreetMap listings", st.session_state.get("osm_count", 0))
    with count_col2:
        st.metric("LAVÉ database listings", st.session_state.get("database_count", 0))

    if st.session_state.restrooms:
        st.caption("Select a restroom below to expand its information card.")
        for restroom in st.session_state.restrooms:
            show_restroom_card(restroom)
    else:
        st.warning("No restroom listings found in this area.")

st.caption("LAVÉ | FIND A RESTROOM. WHEREVER YOU ARE.")
st.caption("Map data © OpenStreetMap contributors.")
