import streamlit as st
import pandas as pd
import io

# ─── Page Config ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="DRR Budget Planner",
    page_icon="💰",
    layout="wide",
)

# ─── Helpers ────────────────────────────────────────────────────────────────
CATEGORY_MAP = {
    "Core": "Core",
    "Organic Hero": "Organic Hero",
    "New SKU": "New SKU",
}

TREND_LABELS = {
    "Scale Up":  ("🚀", "#1a9641"),
    "Maintain":  ("✅", "#2b83ba"),
    "Optimise":  ("⚠️",  "#fdae61"),
    "Review":    ("🔴", "#d7191c"),
}

def roi_score(roi: float) -> int:
    if roi >= 7:   return 5
    if roi >= 5:   return 4
    if roi >= 4:   return 3
    if roi >= 3:   return 2
    if roi >  0:   return 1
    return 0

def trend_signal(roi: float) -> str:
    if roi >= 6:              return "Scale Up"
    if 4 <= roi < 6:          return "Maintain"
    if 2.5 <= roi < 4:        return "Optimise"
    return "Review"

@st.cache_data
def load_data(uploaded_file) -> pd.DataFrame:
    """Load uploaded xlsx/csv, skip title row, use row 2 as header."""
    name = uploaded_file.name.lower()
    if name.endswith(".xlsx") or name.endswith(".xls"):
        # Try 'Raw Performance Data' sheet first; fall back to first sheet
        xf = pd.ExcelFile(uploaded_file)
        sheet = "Raw Performance Data" if "Raw Performance Data" in xf.sheet_names else xf.sheet_names[0]
        df = pd.read_excel(uploaded_file, sheet_name=sheet, header=1)
    else:
        df = pd.read_csv(uploaded_file, skiprows=1)
    return df

def allocate_budgets(df: pd.DataFrame, total_budget: float,
                     core_pct: float, hero_pct: float, sku_pct: float) -> pd.DataFrame:
    pool_map = {
        "Core":         total_budget * core_pct / 100,
        "Organic Hero": total_budget * hero_pct / 100,
        "New SKU":      total_budget * sku_pct  / 100,
    }

    df = df.copy()
    df["ROI Score"]    = df["ROI (x)"].apply(roi_score)
    df["Trend Signal"] = df["ROI (x)"].apply(trend_signal)

    rows = []
    for cat, pool in pool_map.items():
        sub = df[df["Category"] == cat].copy()
        total_score = sub["ROI Score"].sum()
        if total_score > 0:
            sub["Suggested Budget (Rs)"] = (sub["ROI Score"] / total_score * pool).round(0).astype(int)
        else:
            sub["Suggested Budget (Rs)"] = 0
        rows.append(sub)

    return pd.concat(rows, ignore_index=True)

# ─── Sidebar ────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/budget.png", width=64)
    st.title("Budget Settings")

    uploaded = st.file_uploader(
        "Upload Performance Data (.xlsx or .csv)",
        type=["xlsx", "xls", "csv"],
        help="File must have 'Campaign Name', 'Category', 'ROI (x)', 'Avg Daily Spend (Rs)' columns.",
    )

    st.divider()
    total_budget = st.number_input(
        "Total Daily Budget (₹)",
        min_value=1_000,
        max_value=10_000_000,
        value=80_000,
        step=1_000,
        format="%d",
    )

    st.markdown("**Pool Splits (%)**")
    core_pct = st.slider("Core",         0, 100, 70, 5)
    hero_pct = st.slider("Organic Hero", 0, 100, 20, 5)
    sku_pct  = st.slider("New SKU",      0, 100, 10, 5)

    split_total = core_pct + hero_pct + sku_pct
    if split_total != 100:
        st.warning(f"⚠️ Splits add up to **{split_total}%** — please adjust to 100%.")

# ─── Main ────────────────────────────────────────────────────────────────────
st.title("💰 DRR Daily Budget Planner")
st.caption("Myntra Ads · ROI-weighted campaign budget allocation")

if uploaded is None:
    st.info("👈  Upload your performance data file from the sidebar to get started.")
    st.stop()

if split_total != 100:
    st.error("Pool splits must sum to 100% before allocation can run.")
    st.stop()

# Load & validate
raw_df = load_data(uploaded)
required_cols = {"Campaign Name", "Category", "ROI (x)", "Avg Daily Spend (Rs)"}
missing = required_cols - set(raw_df.columns)
if missing:
    st.error(f"Missing columns in your file: {missing}")
    st.stop()

df = raw_df[list(required_cols)].dropna(subset=["Campaign Name", "Category", "ROI (x)"])
result = allocate_budgets(df, total_budget, core_pct, hero_pct, sku_pct)

# ─── Pool Summary Cards ──────────────────────────────────────────────────────
st.subheader("📊 Pool Allocation Summary")
c1, c2, c3, c4 = st.columns(4)

pool_core = total_budget * core_pct / 100
pool_hero = total_budget * hero_pct / 100
pool_sku  = total_budget * sku_pct  / 100

c1.metric("🏷️ Total Budget",    f"₹{total_budget:,.0f}")
c2.metric(f"⚙️ Core ({core_pct}%)",         f"₹{pool_core:,.0f}")
c3.metric(f"🌿 Organic Hero ({hero_pct}%)", f"₹{pool_hero:,.0f}")
c4.metric(f"🆕 New SKU ({sku_pct}%)",       f"₹{pool_sku:,.0f}")

st.divider()

# ─── Per-pool allocation bars ────────────────────────────────────────────────
st.subheader("📈 Budget by Category")
for cat, pool_budget in [("Core", pool_core), ("Organic Hero", pool_hero), ("New SKU", pool_sku)]:
    with st.expander(f"{cat}  —  ₹{pool_budget:,.0f} allocated", expanded=(cat == "Core")):
        sub = result[result["Category"] == cat][
            ["Campaign Name", "ROI (x)", "ROI Score", "Suggested Budget (Rs)", "Trend Signal"]
        ].sort_values("Suggested Budget (Rs)", ascending=False)

        total_alloc = sub["Suggested Budget (Rs)"].sum()
        st.caption(f"{len(sub)} campaigns · ₹{total_alloc:,} allocated")

        # colour the trend column
        def style_trend(val):
            _, color = TREND_LABELS.get(val, ("", "#555"))
            return f"color: {color}; font-weight: 600"

        styled = sub.style.applymap(style_trend, subset=["Trend Signal"]) \
                          .format({"Suggested Budget (Rs)": "₹{:,.0f}", "ROI (x)": "{:.2f}"}) \
                          .hide(axis="index")
        st.dataframe(styled, use_container_width=True)

st.divider()

# ─── Full Searchable Table ───────────────────────────────────────────────────
st.subheader("🔍 Full Campaign Table")
search = st.text_input("Search campaigns", placeholder="Type campaign name or category…")

display_cols = ["Campaign Name", "Category", "ROI (x)", "Avg Daily Spend (Rs)", "Suggested Budget (Rs)", "Trend Signal"]
final = result[display_cols].copy()

if search:
    mask = final["Campaign Name"].str.contains(search, case=False, na=False) | \
           final["Category"].str.contains(search, case=False, na=False)
    final = final[mask]

st.dataframe(
    final.style
         .format({"ROI (x)": "{:.2f}", "Suggested Budget (Rs)": "₹{:,.0f}", "Avg Daily Spend (Rs)": "₹{:,.0f}"})
         .hide(axis="index"),
    use_container_width=True,
    height=450,
)

st.caption(f"Showing {len(final)} of {len(result)} campaigns")

# ─── Download ────────────────────────────────────────────────────────────────
st.divider()
export_df = result[display_cols].copy()
export_df.rename(columns={"Suggested Budget (Rs)": "Suggested Budget (INR)",
                           "Avg Daily Spend (Rs)": "Avg Daily Spend (INR)"}, inplace=True)

buffer = io.BytesIO()
export_df.to_csv(buffer, index=False)
buffer.seek(0)

st.download_button(
    label="⬇️  Download Allocation CSV",
    data=buffer,
    file_name="budget_allocation.csv",
    mime="text/csv",
    use_container_width=True,
)

# ─── Legend ──────────────────────────────────────────────────────────────────
with st.expander("ℹ️ Scoring & Signal Legend"):
    st.markdown("""
| Trend Signal | ROI Range | Action |
|---|---|---|
| 🚀 Scale Up  | ROI ≥ 6   | Increase spend aggressively |
| ✅ Maintain  | ROI 4–6   | Keep current pace |
| ⚠️ Optimise  | ROI 2.5–4 | Review targeting & creatives |
| 🔴 Review    | ROI < 2.5 | Pause or restructure |

**ROI Score (0–5) used for proportional budget splitting:**  
≥7 → 5 · ≥5 → 4 · ≥4 → 3 · ≥3 → 2 · >0 → 1
""")
