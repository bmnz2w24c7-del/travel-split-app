import streamlit as st
import pandas as pd
import plotly.express as px
import gspread
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="AI 旅費管理與分帳 App", layout="wide")
st.title("🧳 旅費記帳、分帳與稽核 App（雲端同步版）")
st.caption("資料即時同步至 Google 試算表，多人可同時記帳與結算")

MEMBERS = ["小明", "小華", "小美"]

# --- 連接 Google 試算表 ---
@st.cache_resource
def get_worksheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"], scopes=scopes
    )
    client = gspread.authorize(creds)
    sheet = client.open_by_url(st.secrets["sheet_url"])
    return sheet.sheet1

try:
    ws = get_worksheet()
except Exception as e:
    st.error(f"連接 Google 試算表失敗，請檢查 Secrets 設定與試算表共用權限：{e}")
    st.stop()

def load_expenses():
    records = ws.get_all_records()
    expenses = []
    for idx, r in enumerate(records, start=2):  # 第 1 列是標題，資料從第 2 列開始
        parts = [p.strip() for p in str(r.get("分攤人", "")).split(",") if p.strip()]
        if not r.get("品項") or not parts:
            continue
        expenses.append({
            "row_num": idx,
            "日期": str(r.get("日期", "")),
            "類別": str(r.get("類別", "其他")),
            "品項": str(r.get("品項", "")),
            "金額": int(r.get("金額", 0)),
            "付款人": str(r.get("付款人", MEMBERS[0])),
            "分攤人": parts,
        })
    return expenses

expenses = load_expenses()

# --- 側邊欄：新增消費 ---
with st.sidebar:
    st.header("➕ 新增一筆消費")
    with st.form("add_expense", clear_on_submit=True):
        date = st.date_input("消費日期")
        category = st.selectbox("類別", ["餐飲", "交通", "住宿", "景點", "購物", "其他"])
        item = st.text_input("消費品項", placeholder="例如：晚餐")
        amount = st.number_input("金額 (NT$)", min_value=1, step=10, value=100)
        payer = st.selectbox("付款人", MEMBERS)
        participants = st.multiselect("參與分攤人員", MEMBERS, default=MEMBERS)
        submitted = st.form_submit_button("加入明細表（寫入雲端）")
        if submitted:
            if not item or not participants:
                st.error("請填寫品項並至少選擇一位分攤人！")
            else:
                ws.append_row([
                    date.strftime("%Y/%m/%d"),
                    category,
                    item,
                    int(amount),
                    payer,
                    ",".join(participants),
                ])
                st.success(f"已寫入雲端：{item} (NT${amount})")
                st.rerun()

# --- 分帳計算 ---
rows = []
paid_totals = {m: 0 for m in MEMBERS}
owed_totals = {m: 0 for m in MEMBERS}
type_totals = {"共同支出": 0, "部分分攤": 0, "個人支出": 0}

for i, e in enumerate(expenses, start=1):
    amt = e["金額"]
    parts = [m for m in MEMBERS if m in e["分攤人"]]
    n = len(parts)
    if n == 0:
        continue
    base, rem = divmod(amt, n)
    exp_type = "共同支出" if n == len(MEMBERS) else ("個人支出" if n == 1 else "部分分攤")
    type_totals[exp_type] += amt

    share = {m: 0 for m in MEMBERS}
    for idx, p in enumerate(parts):
        share[p] = base + (1 if idx < rem else 0)
        owed_totals[p] += share[p]
    if e["付款人"] in paid_totals:
        paid_totals[e["付款人"]] += amt

    row = {
        "編號": f"#{i:02d}",
        "日期": e["日期"],
        "類別": e["類別"],
        "消費品項": e["品項"],
        "總金額": amt,
        "付款人": e["付款人"],
        "支出類型": exp_type,
    }
    for m in MEMBERS:
        row[f"{m}應攤"] = share[m]
    rows.append(row)

df = pd.DataFrame(rows)
net = {m: paid_totals[m] - owed_totals[m] for m in MEMBERS}
debtors = sorted([[m, -val] for m, val in net.items() if val < 0], key=lambda x: x[1], reverse=True)
creditors = sorted([[m, val] for m, val in net.items() if val > 0], key=lambda x: x[1], reverse=True)

transfers = []
i = j = 0
while i < len(debtors) and j < len(creditors):
    pay_amt = min(debtors[i][1], creditors[j][1])
    if pay_amt > 0:
        transfers.append({
            "轉出人 (付款)": debtors[i][0],
            "轉入人 (收款)": creditors[j][0],
            "建議轉帳金額 (NT$)": pay_amt,
        })
    debtors[i][1] -= pay_amt
    creditors[j][1] -= pay_amt
    if debtors[i][1] == 0:
        i += 1
    if creditors[j][1] == 0:
        j += 1

total_expense = sum(e["金額"] for e in expenses)
audit_diff = sum(paid_totals.values()) - sum(owed_totals.values())

col1, col2, col3, col4 = st.columns(4)
col1.metric("總支出", f"NT${total_expense:,}")
col2.metric("消費筆數", f"{len(df)} 筆")
col3.metric("最少轉帳筆數", f"{len(transfers)} 筆")
col4.metric("稽核差額", f"NT${audit_diff}", delta="平衡通過" if audit_diff == 0 else "異常")

tab1, tab2, tab3 = st.tabs(["📋 標準化明細表", "💸 分帳結算與轉帳清單", "📊 視覺化分析報告"])

with tab1:
    st.subheader("Data Manager：標準化消費明細表")
    if len(expenses) > 0:
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.divider()
        st.subheader("🗑️ 刪除消費紀錄")
        del_options = [
            f"#{idx+1:02d}｜{e['日期']}｜{e['品項']}｜NT${e['金額']}（{e['付款人']}付）"
            for idx, e in enumerate(expenses)
        ]
        c_sel, c_btn = st.columns([4, 1])
        with c_sel:
            selected_idx = st.selectbox(
                "選擇要刪除的消費項目",
                options=range(len(del_options)),
                format_func=lambda idx: del_options[idx],
                label_visibility="collapsed",
            )
        with c_btn:
            if st.button("確認刪除", type="primary", use_container_width=True):
                target_row = expenses[selected_idx]["row_num"]
                target_item = expenses[selected_idx]["品項"]
                ws.delete_rows(target_row)
                st.success(f"已從雲端刪除：{target_item}")
                st.rerun()
    else:
        st.info("目前雲端資料庫沒有任何消費紀錄，請從左側欄新增第一筆消費！")

with tab2:
    st.subheader("Expense Calculator：個人收付淨額")
    summary_df = pd.DataFrame([
        {
            "成員": m,
            "實際付款總額": paid_totals[m],
            "應負擔總額": owed_totals[m],
            "淨額 (實付 - 應攤)": net[m],
            "結算狀態": "應收款" if net[m] > 0 else ("應付款" if net[m] < 0 else "已結清"),
        }
        for m in MEMBERS
    ])
    st.dataframe(summary_df, use_container_width=True, hide_index=True)
    st.subheader("Payment Planner：最佳化轉帳清單")
    st.info("注意：本系統僅提供轉帳建議，不會自動執行轉帳。")
    if transfers:
        st.dataframe(pd.DataFrame(transfers), use_container_width=True, hide_index=True)
    else:
        st.success("目前所有人都已結清，無需轉帳！")

with tab3:
    if total_expense > 0:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("支出結構占比")
            st.plotly_chart(px.pie(names=list(type_totals.keys()), values=list(type_totals.values()), hole=0.45), use_container_width=True)
        with c2:
            st.subheader("個人實付 vs 應負擔比較")
            compare_df = summary_df.melt(id_vars="成員", value_vars=["實際付款總額", "應負擔總額"], var_name="項目", value_name="金額")
            st.plotly_chart(px.bar(compare_df, x="成員", y="金額", color="項目", barmode="group"), use_container_width=True)
    else:
        st.info("尚無消費資料可供繪製圖表。")
