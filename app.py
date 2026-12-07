import streamlit as st
import time

st.set_page_config(
    page_title="LAVÉ",
    page_icon="🚻",
    layout="wide"
)

# BRAND STYLING

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Courier+Prime&display=swap');

.stApp {
    background-color: #080808;
    color: white;
}

* {
    font-family: 'Courier New', monospace;
}

.lave-logo {
    display: flex;
    justify-content: center;
    gap: 10px;
    margin-top: 130px;
}

.logo-box {
    border: 2px solid #B6FF00;
    color: #B6FF00;
    font-size: 65px;
    font-family: 'Courier New', monospace;
    padding: 12px 20px;
    animation: appear 0.8s ease forwards;
    opacity: 0;
}

.logo-box:nth-child(1) {animation-delay: 0.2s;}
.logo-box:nth-child(2) {animation-delay: 0.5s;}
.logo-box:nth-child(3) {animation-delay: 0.8s;}
.logo-box:nth-child(4) {animation-delay: 1.1s;}

@keyframes appear {
    from {
        opacity: 0;
        transform: translateY(25px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.tagline {
    text-align: center;
    color: white;
    font-size: 15px;
    margin-top: 30px;
    letter-spacing: 3px;
}

div.stButton > button {
    background-color: #B6FF00;
    color: black;
    border: none;
    border-radius: 3px;
    font-weight: bold;
    width: 100%;
    padding: 12px;
}

</style>
""", unsafe_allow_html=True)


# SESSION STATE

if "entered" not in st.session_state:
    st.session_state.entered = False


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


# MAIN APPLICATION

else:

    st.markdown(
        "<h1 style='color:#B6FF00;'>LAVÉ.</h1>",
        unsafe_allow_html=True
    )

    st.caption("RESTROOM DISCOVERY WORLDWIDE")

    st.divider()

    map_column, search_column = st.columns([1.3, 1])

    with map_column:

        st.subheader("YOUR MAP")

        st.info(
            "Your interactive worldwide restroom map "
            "will appear here."
        )

    with search_column:

        st.subheader("FIND A RESTROOM")

        search = st.text_input(
            "Search location",
            placeholder="City, address, landmark..."
        )

        st.button("SEARCH")

        st.button("FIND NEAR ME")

        st.divider()

        st.subheader("DISCOVER")

        st.write("🚻 Nearby Restrooms")
        st.write("♿ Accessible Facilities")
        st.write("🍼 Family Facilities")
        st.write("🕒 Open Now")

        st.caption("LAVÉ | EVERYWHERE YOU GO.")
