# hr_hub.py  –  Expanded DIY Chef-Style Home Run Hub
# Run daily:  streamlit run hr_hub.py
# Install once:  pip install streamlit requests pandas numpy

import streamlit as st
import requests
import pandas as pd
import numpy as np
from datetime import date, datetime
from math import exp

st.set_page_config(
    page_title="DIY Home Run Hub v2",
    layout="wide",
    page_icon="⚾"
)

st.title("⚾ DIY Chef’s Home Run Hub")
st.caption(f"Live for {date.today().strftime('%A, %B %d, %Y')} • re-run any time for fresh data")

# ---------- 1. Today’s Schedule (MLB Stats API – free, no key) ----------
@st.cache_data(ttl=1800)  # refresh every 30 min
def get_todays_games():
    today_str = date.today().isoformat()
    url = f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&date={today_str}&hydrate=team,probablePitcher"
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        data = r.json()
        games = []
        for d in data.get("dates", []):
            for g in d.get("games", []):
                away = g["teams"]["away"]["team"]["abbreviation"]
                home = g["teams"]["home"]["team"]["abbreviation"]
                away_name = g["teams"]["away"]["team"]["name"]
                home_name = g["teams"]["home"]["team"]["name"]
                venue = g["venue"]["name"]
                time_et = g.get("gameDate", "")[:16].replace("T", " ")
                # Probable pitchers if available
                away_p = g["teams"]["away"].get("probablePitcher", {}).get("fullName", "TBD")
                home_p = g["teams"]["home"].get("probablePitcher", {}).get("fullName", "TBD")
                games.append({
                    "Away": away,
                    "Home": home,
                    "Matchup": f"{away} @ {home}",
                    "Time (ET)": time_et,
                    "Venue": venue,
                    "Away SP": away_p,
                    "Home SP": home_p,
                    "gamePk": g["gamePk"]
                })
        return pd.DataFrame(games)
    except Exception as e:
        st.error(f"Schedule fetch failed: {e}")
        return pd.DataFrame()

schedule = get_todays_games()
st.subheader("Today’s Slate")
if not schedule.empty:
    st.dataframe(schedule[["Matchup", "Time (ET)", "Venue", "Away SP", "Home SP"]], use_container_width=True)
else:
    st.warning("No games found or API issue – check later.")

# ---------- 2. Basic HR Probability Scorer ----------
def logistic_hr_prob(base_power=0.12, platoon_boost=0.0, park_factor=1.0,
                     pitcher_hr_rate=0.03, recent_form=0.0, order_boost=0.0):
    """
    Very simple logistic model.
    base_power  = season HR/PA or recent barrel rate proxy (0.08–0.20 typical)
    platoon_boost = +0.02 to +0.05 if favorable matchup
    park_factor = 0.85–1.25 (Coors ~1.25, Petco ~0.85)
    pitcher_hr_rate = opponent SP HR/BF
    recent_form = last 7–14 days adjustment
    order_boost = +0.01–0.03 for 1–4 hole
    """
    logit = (
        -2.8
        + 8.0 * base_power
        + 12.0 * platoon_boost
        + 1.5 * (park_factor - 1.0)
        - 25.0 * (pitcher_hr_rate - 0.03)
        + 4.0 * recent_form
        + 3.0 * order_boost
    )
    return 1 / (1 + exp(-logit))

def grade_from_prob(p):
    if p >= 0.28: return "A+"
    if p >= 0.24: return "A"
    if p >= 0.20: return "B+"
    if p >= 0.16: return "B"
    if p >= 0.13: return "C+"
    return "C"

# ---------- 3. Example Top Plays (replace with real lineups + Statcast) ----------
# These are illustrative rankings for Aug 14 based on known power hitters + matchups.
# Once lineups drop, feed real players + their rolling barrel%/EV + park + SP HR rate.

example_picks = [
    # rank, player, team, vs, base_power, platoon, park, pitcher_hr, form, order, signal
    (1, "Shohei Ohtani", "LAD", "MIL", 0.18, 0.03, 1.05, 0.035, 0.02, 0.03, "3-SIGNAL • HR DUE"),
    (2, "Mike Trout", "LAA", "KC", 0.16, 0.02, 1.00, 0.040, 0.01, 0.02, "RvR • 2nd"),
    (3, "Kyle Schwarber", "PHI", "MIN*", 0.17, 0.04, 0.95, 0.045, 0.03, 0.03, "LvR • Elite barrel"),
    (4, "Griffin Conine", "MIA", "CIN", 0.15, 0.03, 1.10, 0.030, 0.04, 0.02, "Great American boost"),
    (5, "Wilyer Abreu", "BOS", "PIT", 0.14, 0.03, 0.95, 0.038, 0.02, 0.02, "LvR"),
    (6, "Pete Crow-Armstrong", "CHC", "STL", 0.13, 0.02, 1.15, 0.042, 0.03, 0.01, "Wrigley wind?"),
    (7, "Munetaka Murakami", "CWS", "DET", 0.15, 0.02, 1.00, 0.035, 0.01, 0.02, "Power vs RHP"),
    (8, "Julio Rodríguez", "SEA", "HOU", 0.13, 0.01, 1.05, 0.032, 0.01, 0.02, "Solid"),
    (9, "Corey Seager", "TEX", "ATH", 0.14, 0.02, 0.95, 0.040, 0.00, 0.02, "LvR"),
    (10, "Matt Olson", "ATL", "ARI", 0.15, 0.01, 1.00, 0.038, 0.02, 0.02, "Home"),
]

ranked = []
for rank, player, team, vs, bp, plat, park, phr, form, order, signal in example_picks:
    prob = logistic_hr_prob(bp, plat, park, phr, form, order)
    ranked.append({
        "Rank": rank,
        "Player": player,
        "Team": team,
        "Matchup": vs,
        "HR Grade": grade_from_prob(prob),
        "HR %": f"{prob*100:.0f}%",
        "Signal": signal,
        "Prob": prob
    })

df_ranked = pd.DataFrame(ranked).sort_values("Prob", ascending=False).reset_index(drop=True)
df_ranked["Rank"] = range(1, len(df_ranked)+1)

st.subheader("TOP HOME RUN PLAYS")
st.markdown("**CHEF’S TOP PICK** (example – replace with your live model)")
top = df_ranked.iloc[0]
st.success(f"👑 **{top['Player']} ({top['Team']})**  →  {top['HR Grade']}  {top['HR %']}  •  {top['Signal']}")

st.dataframe(
    df_ranked[["Rank", "Player", "Team", "Matchup", "HR Grade", "HR %", "Signal"]],
    use_container_width=True,
    hide_index=True
)

# ---------- 4. How to make it fully live & accurate ----------
with st.expander("🔧 Upgrade path – make this as good as the real app"):
    st.markdown("""
    **1. Confirmed lineups** (add after ~2 hrs before first pitch)  
    ```python
    # For each gamePk:
    lineup_url = f"https://statsapi.mlb.com/api/v1/schedule?gamePk={gamePk}&hydrate=lineups"
    ```

    **2. Real Statcast features** (best free source)  
    ```bash
    pip install pybaseball
    ```
    Then pull last 14–30 days barrel%, avg EV, hard-hit%, HR/PA vs LHP/RHP for every starter.

    **3. Park factors + weather**  
    - Park HR factors: easy static dict or FanGraphs  
    - Wind/temp: Open-Meteo API (free)

    **4. Better model**  
    Swap the logistic for the open-source XGBoost from  
    https://github.com/SJTreadway/mlb_py (already trained on 2020-2025 Statcast).

    **5. Auto-update**  
    Deploy free on Streamlit Community Cloud + GitHub Actions cron (runs every morning).
    """)

st.markdown("---")
st.caption("This is a transparent, expandable starting point. The original Chef T model uses private simulations + live Statcast. Feed it real data and it will look and feel very close to the screenshot you shared.")import streamlit as st

st.title("🎈 My new app")
st.write(
    "Let's start building! For help and inspiration, head over to [docs.streamlit.io](https://docs.streamlit.io/)."
)
