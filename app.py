import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="AI 旅費管理與分帳 App", layout="wide")
st.title("🧳 旅費記帳、分帳與稽核 App")
st.caption("依據 AI 財務管理團隊架構製作：資料管理 → 分帳計算 → 最少轉帳規劃 → 獨立稽核 → 視覺化報告")

if "expenses" not in st.session_state:
    st.session_state.members = ["小明", "小華", "小美"]
    st.session_state.expenses = [
        {"日期": "2026/12/25", "類別": "交通", "品項": "高鐵票(台北->台南,3張)", "金額": 4350, "付款人": "小明", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/25", "類別": "交通", "品項": "租車費(2天)", "金額": 2400, "付款人": "小華", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/25", "類別": "餐飲", "品項": "午餐(牛肉湯)", "金額": 600, "付款人": "小美", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/25", "類別": "景點", "品項": "安平古堡門票(3人)", "金額": 210, "付款人": "小明", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/25", "類別": "住宿", "品項": "民宿訂金", "金額": 2000, "付款人": "小華", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/26", "類別": "餐飲", "品項": "晚餐(海鮮餐廳)", "金額": 1850, "付款人": "小美", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/26", "類別": "購物", "品項": "伴手禮(鳳梨酥)", "金額": 960, "付款人": "小明", "分攤人": ["小明", "小美"]},
        {"日期": "2026/12/26", "類別": "餐飲", "品項": "下午茶(咖啡廳)", "金額": 420, "付款人": "小美", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/26", "類別": "餐飲", "品項": "夜市小吃(花園夜市)", "金額": 780, "付款人": "小華", "分攤人": ["小華", "小美"]},
        {"日期": "2026/12/27", "類別": "住宿", "品項": "民宿尾款", "金額": 2600, "付款人": "小華", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/27", "類別": "交通", "品項": "加油", "金額": 680, "付款人": "小美", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/27", "類別": "餐飲", "品項": "午餐(台南小吃)", "金額": 540, "付款人": "小美", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/27", "類別": "交通", "品項": "高鐵票(台南->台北,3張)", "金額": 4350, "付款人": "小明", "分攤人": ["小明", "小華", "小美"]},
        {"日期": "2026/12/27", "類別": "購物", "品項": "個人購物(衣物)", "金額": 1290, "付款人": "小美", "分攤人": ["小美"]},
    ]

members = st.session_state.members

with st.sidebar:
    st.header("➕ 新增一筆消費")
    with st.form("add_expense", clear_on_submit=True):
        date = st.date_input("消費日期")
        category = st.selectbox("類別", ["餐飲", "交通", "住宿", "景點", "購物", "其他"])
        item = st.text_input("消費品項", placeholder="例如：晚餐")
        amount = st.number_input("金額 (NT$)", min_value=1, step=10, value=100)
        payer = st.selectbox("付款人", members)
        participants = st.multiselect("參與分攤人員", members, default=members)
        submitted = st.form_submit_button("加入明細表")
        if submitted:
            if not item or not participants:
                st.error("請填寫品項並至少選擇一位分攤人！")
            else:
                st.session_state.expenses.append({
                    "日期": date.strftime("%Y/%m/%d"),
                    "類別": category,
                    "品項": item,
                    "金額": int(amount),
                    "付款人": payer,
                    "分攤人": participants
                })
                st.success(f"已新增：{item} (NT${amount})")

rows = []
paid_totals = {m: 0 for m in members}
owed_totals = {m: 0 for m in members}
type_totals = {"共同支出": 0, "部分分攤": 0, "個人支出": 0}

for i, e in enumerate(st.session_state.expenses, start=1):
    amt = e["金額"]
    parts = [m for m in members if m in e["分攤人"]]
    n = len(parts)
    base, rem = divmod(amt, n)
    exp_type = "共同支出" if n == len(members) else ("個人支出" if n == 1 else "部分分攤")
    type_totals[exp_type] += amt

    share = {m: 0 for m in members}
    for idx, p in enumerate(parts):
        share[p] = base + (1 if idx < rem else 0)
        owed_totals[p] += share[p]
    paid_totals[e["付款人"]] += amt

    row = {"編號": f"#{i:02d}", "日期": e["日期"], "類別": e["類別"], "消費品項": e["品項"], "總金額": amt, "付款人": e["付款人"], "支出類型": exp_type}
    for m in members:
        row[f"{m}應攤"] = share[m]
    rows.append(row)

df = pd.DataFrame(rows)
net = {m: paid_totals[m] - owed_totals[m] for m in members}
debtors = sorted([[m, -val] for m, val in net.items() if val < 0], key=lambda x: x[1], reverse=True)
creditors = sorted([[m, val] for m, val in net.items() if val > 0], key=lambda x: x[1], reverse=True)

transfers = []
i = j = 0
while i < len(debtors) and j < len(creditors):
    pay_amt = min(debtors[i][1], creditors[j][1])
    if pay_amt > 0:
        transfers.append({"轉出人 (付款)": debtors[i][0], "轉入人 (收款)": creditors[j][0], "建議轉帳金額 (NT$)": pay_amt})
    debtors[i][1] -= pay_amt
    creditors[j][1] -= pay_amt
    if debtors[i][1] == 0: i += 1
    if creditors[j][1] == 0: j += 1

total_expense = sum(e["金額"] for e in st.session_state.expenses)
audit_diff = sum(paid_totals.values()) - sum(owed_totals.values())

col1, col2, col3, col4 = st.columns(4)
col1.metric("總支出", f"NT${total_expense:,}")
col2.metric("消費筆數", f"{len(df)} 筆")
col3.metric("最少轉帳筆數", f"{len(transfers)} 筆")
col4.metric("稽核差額", f"NT${audit_diff}", delta="平衡通過" if audit_diff == 0 else "異常")

tab1, tab2, tab3 = st.tabs(["📋 標準化明細表", "💸 分帳結算與轉帳清單", "📊 視覺化分析報告"])

with tab1:
    st.subheader("Data Manager：標準化消費明細表")
    if len(st.session_state.expenses) > 0:
        st.dataframe(df, use_container_width=True, hide_index=True)

        # --- 新增：刪除消費功能 ---
        st.divider()
        st.subheader("🗑️ 刪除消費紀錄")
        del_options = [
            f"#{idx+1:02d}｜{e['日期']}｜{e['品項']}｜NT${e['金額']}（{e['付款人']}付）"
            for idx, e in enumerate(st.session_state.expenses)
        ]
        c_sel, c_btn = st.columns([4, 1])
        with c_sel:
            selected_idx = st.selectbox(
                "選擇要刪除的消費項目",
                options=range(len(del_options)),
                format_func=lambda idx: del_options[idx],
                label_visibility="collapsed"
            )
        with c_btn:
            if st.button("確認刪除", type="primary", use_container_width=True):
                removed = st.session_state.expenses.pop(selected_idx)
                st.success(f"已刪除：{removed['品項']}")
                st.rerun()
    else:
        st.info("目前沒有任何消費紀錄，請從左側欄新增一筆消費！")

with tab2:
    st.subheader("Expense Calculator：個人收付淨額")
    summary_df = pd.DataFrame([{"成員": m, "實際付款總額": paid_totals[m], "應負擔總額": owed_totals[m], "淨額 (實付 - 應攤)": net[m], "結算狀態": "應收款" if net[m] > 0 else ("應付款" if net[m] < 0 else "已結清")} for m in members])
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
