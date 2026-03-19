import streamlit as st
import google.generativeai as genai
from supabase import create_client, Client
import math

# --- 1. 初始化連線 (這些 Key 部署時要填入 Streamlit Secrets) ---
GEMINI_KEY = st.secrets["GEMINI_API_KEY"]
SUPABASE_URL = st.secrets["SUPABASE_URL"]
SUPABASE_KEY = st.secrets["SUPABASE_KEY"]

genai.configure(api_key=GEMINI_KEY)
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# --- 2. 核心遊戲邏輯 ---
def level_up(p):
    p["lv"] += 1
    p["exp"] = 0
    p["next_lv_exp"] = int(50 * math.pow(p["lv"], 2.8))
    for s in p["stats"]: p["stats"][s] += 1
    p["status"] = {"hp": 100 + (p["lv"]*20), "en": 50 + (p["lv"]*10), "sat": 100}
    return p

# --- 3. 網頁介面 UI ---
st.set_page_config(page_title="藍霧重構：封測網頁版", layout="wide")

if "step" not in st.session_state:
    st.session_state.step = "INVITE" # 初始步驟

# 階段 A：邀請碼與登入
if st.session_state.step == "INVITE":
    st.title("🌌 藍霧重構：倖存者入口")
    code_in = st.text_input("請輸入邀請碼")
    email_in = st.text_input("輸入你的 Email (作為存檔帳號)")
    
    if st.button("啟動腦波連結"):
        # 驗證邀請碼
        res = supabase.table("invite_codes").select("*").eq("code", code_in).eq("is_used", False).execute()
        if res.data:
            st.session_state.user_email = email_in
            st.session_state.is_unlimited = res.data[0]['is_unlimited']
            # 標記邀請碼已使用
            supabase.table("invite_codes").update({"is_used": True, "used_by_email": email_in}).eq("code", code_in).execute()
            st.session_state.step = "CREATE"
            st.rerun()
        else:
            st.error("邀請碼無效或已被使用。")

# 階段 B：角色自定義
elif st.session_state.step == "CREATE":
    st.subheader("👤 倖存者初始化")
    name = st.text_input("你的姓名")
    job = st.selectbox("前世職業", ["城市乞丐", "醫學生", "安保人員"])
    if st.button("完成重構"):
        # 初始屬性分配
        stats = {"STR": 8, "CON": 8, "AGI": 8, "PER": 8}
        if job == "城市乞丐": stats.update({"AGI": 12, "PER": 12})
        elif job == "醫學生": stats.update({"CON": 10, "PER": 11})
        else: stats.update({"STR": 12, "CON": 10})
        
        player_obj = {
            "name": name, "lv": 1, "exp": 0, "next_lv_exp": 100,
            "stats": stats, "status": {"hp": 100, "en": 50, "sat": 100}
        }
        # 存入資料庫
        supabase.table("players").insert({
            "user_email": st.session_state.user_email,
            "name": name, "job": job, "stats": stats, "status": player_obj["status"]
        }).execute()
        
        st.session_state.player = player_obj
        st.session_state.step = "GAME"
        st.rerun()

# 階段 C：遊戲主循環
elif st.session_state.step == "GAME":
    p = st.session_state.player
    st.sidebar.title("📊 狀態面板")
    st.sidebar.write(f"**等級**：LV {p['lv']} | **回合**：{'無限' if st.session_state.is_unlimited else '20'}")
    st.sidebar.progress(min(p['exp']/p['next_lv_exp'], 1.0), text=f"EXP: {p['exp']}")
    
    # 聊天介面
    action = st.chat_input("在藍霧中，你想採取什麼行動？")
    if action:
        # 1. 呼叫 AI
        model = genai.GenerativeModel('gemini-1.5-flash')
        prompt = f"你是藍霧重構引擎。玩家屬性：{p['stats']}。行動：{action}。請用台灣繁體描述 Day 1 劇情，嚴禁提到適格者。"
        response = model.generate_content(prompt)
        st.write(response.text)
        
        # 2. 數據變動 (範例)
        p["exp"] += 25
        if p["exp"] >= p["next_lv_exp"]:
            p = level_up(p)
            st.success("等級提升！狀態已恢復。")
        st.session_state.player = p