import streamlit as st
import folium
from branca.element import MacroElement, Template
from streamlit_folium import st_folium
from data import HOSPITALS
from hardware_data import enrich_hospitals, total_teladoc_devices, unmapped_site_counts


class RegionLegend(MacroElement):
    """Leaflet control legend with high-contrast labels over the basemap."""

    def __init__(self, regions: dict):
        super().__init__()
        self._name = "RegionLegend"
        rows = "".join(
            f'<div class="nw-legend-row">'
            f'<span class="nw-legend-pin" style="background:{color};"></span>'
            f'<span class="nw-legend-label">{region}</span>'
            f"</div>"
            for region, color in regions.items()
        )
        self._template = Template(
            """
            {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.control({position: 'bottomleft'});
            {{ this.get_name() }}.onAdd = function(map) {
                var div = L.DomUtil.create('div', 'nw-map-legend');
                div.innerHTML = `
                    <style>
                      .nw-map-legend {
                        background: #ffffff;
                        color: #111111;
                        padding: 10px 14px;
                        border-radius: 8px;
                        border: 1px solid #b0b0b0;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.28);
                        font: 600 12px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                        margin: 10px;
                        min-width: 110px;
                      }
                      .nw-map-legend .nw-legend-title {
                        font-weight: 700;
                        color: #111111;
                        margin-bottom: 6px;
                        font-size: 12px;
                      }
                      .nw-map-legend .nw-legend-row {
                        display: flex;
                        align-items: center;
                        gap: 8px;
                        margin: 4px 0;
                      }
                      .nw-map-legend .nw-legend-pin {
                        width: 12px;
                        height: 12px;
                        border-radius: 50% 50% 50% 0;
                        transform: rotate(-45deg);
                        flex: 0 0 12px;
                        border: 1px solid rgba(0,0,0,0.2);
                        box-sizing: border-box;
                      }
                      .nw-map-legend .nw-legend-label {
                        color: #111111;
                        font-weight: 600;
                        font-size: 12px;
                      }
                    </style>
                    <div class="nw-legend-title">Region</div>
                    """
            + rows
            + """
                `;
                return div;
            };
            {{ this.get_name() }}.addTo({{ this._parent.get_name() }});
            {% endmacro %}
            """
        )


def pinpoint_icon(color: str, faded: bool = False) -> folium.DivIcon:
    """Colored map pin anchored at the tip."""
    opacity = 0.55 if faded else 1.0
    html = f"""
    <div style="opacity: {opacity}; line-height: 0;">
      <svg width="28" height="40" viewBox="0 0 28 40" xmlns="http://www.w3.org/2000/svg"
           style="display:block; filter: drop-shadow(0 1px 2px rgba(0,0,0,0.35));">
        <path d="M14 0C6.268 0 0 6.268 0 14c0 10.5 14 26 14 26s14-15.5 14-26C28 6.268 21.732 0 14 0z"
              fill="{color}" stroke="#ffffff" stroke-width="1.75"/>
        <circle cx="14" cy="14" r="5" fill="#ffffff"/>
      </svg>
    </div>
    """
    return folium.DivIcon(
        html=html,
        icon_size=(28, 40),
        icon_anchor=(14, 40),
        class_name="nw-pinpoint",
    )

st.set_page_config(
    page_title="Northwell Telehealth Footprint",
    page_icon="🏥",
    layout="wide"
)

st.markdown("""
<style>
    .main .block-container { padding-top: 1.5rem; padding-bottom: 1rem; }
    .stMultiSelect [data-baseweb="tag"] { background-color: #185FA5; }
    h1 { font-size: 1.6rem; font-weight: 600; }
    .metric-card {
        background: #f8f9fa;
        border: 1px solid #e0e0e0;
        border-radius: 10px;
        padding: 0.75rem 1rem;
        text-align: center;
    }
    .metric-card .num { font-size: 1.6rem; font-weight: 700; color: #185FA5; }
    .metric-card .label { font-size: 0.78rem; color: #555; margin-top: 2px; }
    .tag {
        display: inline-block;
        background: #e8f0fb;
        color: #185FA5;
        border-radius: 20px;
        padding: 3px 10px;
        font-size: 0.78rem;
        margin: 2px;
    }
    .tag-tbd {
        background: #f0f0f0;
        color: #888;
    }
    .hospital-card {
        background: white;
        border: 1px solid #e0e0e0;
        border-radius: 10px;
        padding: 1rem 1.1rem;
        margin-bottom: 0.6rem;
    }
    .hospital-card h4 { margin: 0 0 6px 0; font-size: 0.95rem; color: #1a1a1a; }
    .region-badge {
        display: inline-block;
        font-size: 0.7rem;
        padding: 2px 8px;
        border-radius: 20px;
        margin-bottom: 8px;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

REGION_COLORS = {
    "Western":  "#185FA5",
    "Central":  "#0F6E56",
    "Eastern":  "#854F0B",
    "Nuvance":  "#6b6b6b",
    "External": "#993C1D",
}

REGION_HEX = {
    "Western":  "#185FA5",
    "Central":  "#1D9E75",
    "Eastern":  "#EF9F27",
    "Nuvance":  "#888780",
    "External": "#D85A30",
}

BADGE_BG = {
    "Western":  "#e8f0fb",
    "Central":  "#e1f5ee",
    "Eastern":  "#faeeda",
    "Nuvance":  "#f1efe8",
    "External": "#faece7",
}

# ── Sidebar filters ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### Filters")

    all_regions = sorted(set(h["region"] for h in HOSPITALS))
    selected_regions = st.multiselect("Region", all_regions, default=all_regions)

    all_services = sorted(set(
        s for h in HOSPITALS for s in h["services"] if s != "TBD"
    ))
    selected_services = st.multiselect("Filter by service", all_services)

    st.markdown("---")
    unmapped = unmapped_site_counts()
    if unmapped:
        parts = ", ".join(f"{site} ({n})" for site, n in sorted(unmapped.items()))
        st.caption(f"Carts at non-map sites: {parts}")

    st.markdown("### About")
    st.caption(
        "Northwell Health hospital-based telehealth footprint across all regions. "
        "Hover over pins for details. Teladoc TV Pro cart counts from hardware inventory (Aug 2026)."
    )

# ── Filter logic ─────────────────────────────────────────────────────────────
filtered = [h for h in HOSPITALS if h["region"] in selected_regions]
if selected_services:
    filtered = [h for h in filtered if any(s in h["services"] for s in selected_services)]
filtered = enrich_hospitals(filtered)

# ── Header + metrics ─────────────────────────────────────────────────────────
st.markdown("## 🏥 Northwell Health — Telehealth Footprint")

total_hospitals = len(filtered)
total_services = len(set(s for h in filtered for s in h["services"] if s != "TBD"))
active_regions = len(set(h["region"] for h in filtered))
teladoc_carts = total_teladoc_devices(filtered)

c1, c2, c3, c4, c5 = st.columns(5)
for col, num, label in [
    (c1, total_hospitals, "Hospitals shown"),
    (c2, teladoc_carts, "Teladoc TV Pro carts"),
    (c3, total_services, "Unique services"),
    (c4, active_regions, "Regions"),
    (c5, len([h for h in filtered if "TBD" not in h["services"]]), "Fully active"),
]:
    col.markdown(f"""
    <div class="metric-card">
        <div class="num">{num}</div>
        <div class="label">{label}</div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Map + sidebar layout ─────────────────────────────────────────────────────
map_col, list_col = st.columns([3, 1.1])

with map_col:
    m = folium.Map(
        location=[40.85, -73.6],
        zoom_start=9,
        tiles=None,
        control_scale=True,
        attributionControl=False,
    )
    # Colorful street basemap (replaces gray CartoDB Positron)
    folium.TileLayer(
        tiles="https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
        attr=" ",
        name="CartoDB Voyager",
        max_zoom=19,
    ).add_to(m)

    for h in filtered:
        color = REGION_HEX.get(h["region"], "#333333")
        tbd = h["services"] == ["TBD"]

        services_html = "".join(
            f'<span style="display:inline-block;background:#e8f0fb;color:#185FA5;'
            f'border-radius:20px;padding:2px 9px;font-size:11px;margin:2px;">{s}</span>'
            for s in h["services"]
        ) if not tbd else '<span style="color:#888;font-size:12px;">Programs TBD</span>'

        devices = h.get("teladoc_devices", 0)
        if devices:
            device_html = (
                f'<div style="font-size:12px;color:#185FA5;margin-top:8px;font-weight:600;">'
                f"{devices} Teladoc TV Pro cart{'s' if devices != 1 else ''}</div>"
            )
        else:
            device_html = (
                '<div style="font-size:12px;color:#888;margin-top:8px;">'
                "No Teladoc carts listed</div>"
            )

        popup_html = f"""
        <div style="font-family:sans-serif;min-width:220px;max-width:280px;">
            <div style="font-weight:700;font-size:14px;margin-bottom:6px;color:#1a1a1a;">{h['name']}</div>
            <div style="font-size:11px;color:#666;margin-bottom:8px;font-weight:600;text-transform:uppercase;
                letter-spacing:0.05em;">{h['region']} Region</div>
            {device_html}
            <div style="border-top:1px solid #eee;padding-top:8px;margin-top:8px;">{services_html}</div>
        </div>
        """

        folium.Marker(
            location=[h["lat"], h["lng"]],
            icon=pinpoint_icon(color, faded=tbd),
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=h["name"],
        ).add_to(m)

    m.add_child(RegionLegend(REGION_HEX))

    st_folium(m, height=520, use_container_width=True)

with list_col:
    st.markdown("**Hospitals**")
    if not filtered:
        st.info("No hospitals match the current filters.")
    for h in filtered:
        badge_bg = BADGE_BG.get(h["region"], "#eee")
        badge_fg = REGION_COLORS.get(h["region"], "#333")
        tbd = h["services"] == ["TBD"]
        tags = "".join(
            f'<span class="tag{"" if not tbd else " tag-tbd"}">{s}</span>'
            for s in h["services"][:6]
        )
        more = f'<span style="font-size:0.75rem;color:#888;"> +{len(h["services"])-6} more</span>' if len(h["services"]) > 6 else ""
        devices = h.get("teladoc_devices", 0)
        if devices:
            device_meta = (
                f'<div style="font-size:0.75rem;color:#185FA5;margin-top:4px;">'
                f"{devices} Teladoc TV Pro cart{'s' if devices != 1 else ''}</div>"
            )
        else:
            device_meta = (
                '<div style="font-size:0.75rem;color:#888;margin-top:4px;">'
                "No Teladoc carts listed</div>"
            )
        st.markdown(f"""
        <div class="hospital-card">
            <span class="region-badge" style="background:{badge_bg};color:{badge_fg};">{h['region']}</span>
            <h4>{h['name']}</h4>
            <div>{tags}{more}</div>
            {device_meta}
        </div>""", unsafe_allow_html=True)
