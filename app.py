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
            # Build a detailed popup for the map marker.
            popup_html = f"""
            <div style="font-family:Arial,sans-serif;width:250px;color:#171717;">
                <div style="font-size:11px;letter-spacing:1px;color:#527500;font-weight:bold;">
                    LAVÉ RESTROOM
                </div>
                <div style="font-size:17px;font-weight:bold;margin:6px 0;">
                    {restroom.get("name", "Public Restroom")}
                </div>
                <div style="margin:5px 0;"><b>Distance:</b> {restroom.get("distance", "?")} km</div>
                <div style="margin:5px 0;"><b>Address:</b> {restroom.get("address", "Not listed")}</div>
                <hr>
                <div style="margin:5px 0;"><b>Hours:</b> {restroom.get("hours", "Not listed")}</div>
                <div style="margin:5px 0;"><b>Fee:</b> {restroom.get("fee", "Unknown")}</div>
                <div style="margin:5px 0;"><b>Wheelchair:</b> {restroom.get("wheelchair", "Unknown")}</div>
                <div style="margin:5px 0;"><b>Baby changing:</b> {restroom.get("baby_changing", "Unknown")}</div>
                <div style="margin:5px 0;"><b>Access:</b> {restroom.get("access_type", "Not listed")}</div>
                <div style="font-size:10px;color:#666;margin-top:8px;">
                    Source: {restroom.get("source", "Unknown")}
                </div>
                <div style="font-size:10px;color:#666;margin-top:4px;">
                    Details may not be available or verified.
                </div>
            </div>
            """
            folium.Marker(
                [restroom["lat"], restroom["lon"]],
                tooltip=restroom["name"],
                popup=folium.Popup(popup_html, max_width=320),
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
        st.caption("Nearby restroom listings, with details and directions.")
        for restroom in st.session_state.restrooms:
            show_restroom_card(restroom)
    else:
        st.warning("No restroom listings found in this area.")

st.caption("LAVÉ | FIND A RESTROOM. WHEREVER YOU ARE.")
st.caption("Map data © OpenStreetMap contributors.")
