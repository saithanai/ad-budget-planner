import streamlit as st
import pandas as pd
import io

st.set_page_config(page_title="Ad Budget Planner", layout="wide")
st.title("🚀 Ad Budget Automation")

# --- Logic Helpers ---
def get_roi_score(roi):
    if roi >= 7: return 5
    if roi >= 5: return 4
    if roi >= 4: return 3
    if roi >= 3: return 2
    if roi > 0: return 1
    return 0

# --- Sidebar ---
total_budget = st.sidebar.number_input("Total Daily Budget (INR)", value=80000)
uploaded_file = st.file_uploader("Upload Performance Data", type=["csv", "xlsx"])

if uploaded_file:
    # Load data
    df = pd.read_csv(uploaded_file) if uploaded_file.name.endswith('.csv') else pd.read_excel(uploaded_file)
    
    # 1. Map Columns (Fixes the KeyError)
    # This checks if the column is 'roi_total' (Myntra) or 'ROI (x)' (Old format)
    roi_col = 'roi_total' if 'roi_total' in df.columns else 'ROI (x)'
    name_col = 'campaign_name' if 'campaign_name' in df.columns else 'Campaign Name'
    spend_col = 'budget_spend' if 'budget_spend' in df.columns else 'Avg Daily Spend (Rs)'
    
    # 2. Category Assignment (Since raw exports don't have 'Category')
    if 'Category' not in df.columns:
        st.sidebar.subheader("Assign Categories")
        unique_camps = df[name_col].unique()
        cat_map = {}
        for camp in unique_camps:
            cat_map[camp] = st.sidebar.selectbox(f"Type for {camp[:25]}...", ["Core", "Organic Hero", "New SKU"], key=camp)
        df['Category'] = df[name_col].map(cat_map)

    # 3. Calculations
    df['ROI Score'] = df[roi_col].apply(get_roi_score)
    splits = {'Core': 0.70, 'Organic Hero': 0.20, 'New SKU': 0.10}
    
    # Calculate budgets per category
    summary = df.groupby(['Category', name_col]).agg({roi_col: 'mean', spend_col: 'sum', 'ROI Score': 'sum'}).reset_index()
    cat_score_sums = summary.groupby('Category')['ROI Score'].sum().to_dict()

    def allocate(row):
        pool = total_budget * splits.get(row['Category'], 0)
        total_cat_score = cat_score_sums.get(row['Category'], 0)
        return (row['ROI Score'] / total_cat_score * pool) if total_cat_score > 0 else 0

    summary['Suggested Budget'] = summary.apply(allocate, axis=1)

    # 4. Display
    st.success(f"Data Processed successfully using column: {roi_col}")
    st.dataframe(summary[[name_col, 'Category', roi_col, 'Suggested Budget']])
    
    # Download
    csv = summary.to_csv(index=False).encode('utf-8')
    st.download_button("📥 Download Plan", data=csv, file_name="daily_plan.csv")
