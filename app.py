import streamlit as st
import random
import time
import json
import os
import base64
from questions import MODE_INFO, REACTIONS, CHARACTERS

RECORDS_FILE = "records.json"

st.set_page_config(page_title="Квиз: Коты-аристократы", page_icon="🐱")

# Перевод локальной картинки в base64 для фонового рисунка CSS
def get_base64_image(image_path):
    if not os.path.exists(image_path):
        return ""
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode()
import unicodedata

# Умный поиск файла картинки в папке (игнорирует регистр букв и нюансы кириллицы в Linux)
def find_image_file(target_name):
    if not target_name:
        return None
    if os.path.exists(target_name):
        return target_name
    clean_target = unicodedata.normalize("NFC", os.path.basename(target_name)).lower()
    for fname in os.listdir("."):
        if unicodedata.normalize("NFC", fname).lower() == clean_target:
            return fname
    return None

if "mode" not in st.session_state:
    st.session_state.mode = None

# Динамические стили: в меню — светлый кремовый фон, в игре — фото images/фон.jpg + матовая карточка
bg_image_b64 = get_base64_image("фон.jpg")

if st.session_state.mode is None or not bg_image_b64:
    bg_css = """
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #fffaf2 !important;
    }
    """
else:
    bg_css = f"""
    .stApp, [data-testid="stAppViewContainer"] {{
        background-image: url("data:image/jpeg;base64,{bg_image_b64}") !important;
        background-size: cover !important;
        background-position: center !important;
        background-attachment: fixed !important;
    }}
    [data-testid="stHeader"] {{
        background-color: transparent !important;
    }}
    /* Полупрозрачная светлая карточка по центру, чтобы текст идеально читался поверх фото */
    [data-testid="stMainBlockContainer"] {{
        background-color: rgba(255, 250, 242, 0.90) !important;
        border-radius: 20px !important;
        padding: 2rem 2.2rem !important;
        margin-top: 1.5rem !important;
        box-shadow: 0 8px 30px rgba(44, 34, 30, 0.25) !important;
    }}
    """

st.markdown(f"""
<meta name="google" content="notranslate">
<link href="https://googleapis.com" rel="stylesheet">
<style>
    {bg_css}
    h1, h2, h3, p, span, label, div {{
        color: #2c221e;
    }}
    .stTextInput input {{
        background-color: #ffffff !important;
        color: #2c221e !important;
        border: 1px solid #e0c394 !important;
        border-radius: 10px !important;
    }}
    /* Светлые персиково-пудровые кнопки со шрифтом Playfair Display */
    button[data-testid="stBaseButton-secondary"], .stButton > button {{
        font-family: 'Playfair Display', serif !important;
        font-size: 1.15rem !important;
        font-weight: 700 !important;
        background-color: #f6d5b8 !important;
        color: #2c221e !important;
        border: 1px solid #dfb48c !important;
        border-radius: 12px !important;
        padding: 0.55rem 1.2rem !important;
        box-shadow: 0 2px 6px rgba(44, 34, 30, 0.12) !important;
    }}
    button[data-testid="stBaseButton-secondary"] p, .stButton > button p {{
        font-family: 'Playfair Display', serif !important;
        color: #2c221e !important;
        font-size: 1.15rem !important;
    }}
    button[data-testid="stBaseButton-secondary"]:hover, .stButton > button:hover {{
        background-color: #eec098 !important;
        border-color: #cfa074 !important;
    }}
</style>
""", unsafe_allow_html=True)

# --- РАБОТА С ТАБЛИЦЕЙ РЕКОРДОВ ---
def load_records():
    if not os.path.exists(RECORDS_FILE):
        return {"VIP": [], "Лайт": [], "Всезнайка": []}
    try:
        with open(RECORDS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"VIP": [], "Лайт": [], "Всезнайка": []}

def save_records(records):
    with open(RECORDS_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

def is_top_5(mode, score, total_time):
    records = load_records()
    board = records.get(mode, [])
    if len(board) < 5:
        return True
    board_sorted = sorted(board, key=lambda x: (-x["score"], x["time"]))
    worst = board_sorted[4]
    return (-score, total_time) < (-worst["score"], worst["time"])

def add_record(mode, name, score, total, total_time):
    records = load_records()
    board = records.get(mode, [])
    board.append({
        "name": name.strip(),
        "score": score,
        "total": total,
        "time": round(total_time, 1)
    })
    board = sorted(board, key=lambda x: (-x["score"], x["time"]))[:5]
    records[mode] = board
    save_records(records)

def show_leaderboard(mode):
    records = load_records()
    board = records.get(mode, [])
    if not board:
        st.caption("Пока нет рекордов в этом режиме — станьте первым!")
    else:
        for i, item in enumerate(board, start=1):
            st.write(f"**{i}. {item['name']}** — {item['score']}/{item['total']} за **{item['time']} сек**")

# --- ИГРОВАЯ ЛОГИКА ---
def normalize_text(text):
    return text.strip().lower().replace("ё", "е")

def start_mode(mode_name, time_limit):
    if mode_name == "VIP":
        pool = [c for c in CHARACTERS if c["group"] == "vip"]
    elif mode_name == "Лайт":
        pool = [c for c in CHARACTERS if c["group"] in ("vip", "light")]
    else:
        pool = CHARACTERS.copy()
        
    random.shuffle(pool)
    st.session_state.mode = mode_name
    st.session_state.time_limit = time_limit
    st.session_state.quiz_list = pool
    st.session_state.step = 0
    st.session_state.score = 0
    st.session_state.total_time = 0.0
    st.session_state.answered = False
    st.session_state.last_correct = False
    st.session_state.time_expired = False
    st.session_state.warning_msg = ""
    st.session_state.record_saved = False
    st.session_state.q_start_time = time.time()

def back_to_menu():
    st.session_state.mode = None

def evaluate_answer(auto_timeout=False):
    step = st.session_state.step
    user_text = st.session_state.get(f"input_{step}", "")
    clean_answer = normalize_text(user_text)
    
    if not auto_timeout and clean_answer == "":
        st.session_state.warning_msg = "Сначала впишите имя персонажа!"
        return
        
    spent = min(float(st.session_state.time_limit), time.time() - st.session_state.q_start_time)
    st.session_state.total_time += spent
    
    st.session_state.warning_msg = ""
    st.session_state.answered = True
    st.session_state.time_expired = auto_timeout
    
    current_q = st.session_state.quiz_list[step]
    valid_answers = [normalize_text(ans) for ans in current_q["answers"]]
    
    if clean_answer != "" and clean_answer in valid_answers:
        st.session_state.score += 1
        st.session_state.last_correct = True
    else:
        st.session_state.last_correct = False

def next_question():
    st.session_state.step += 1
    st.session_state.answered = False
    st.session_state.time_expired = False
    st.session_state.warning_msg = ""
    st.session_state.q_start_time = time.time()

# ==========================================
# ЭКРАН 1: ВЫБОР РЕЖИМА И ТАБЛИЦА РЕКОРДОВ
# ==========================================
if st.session_state.mode is None:
    st.title("🐱 Квиз: «Коты-аристократы»")
    st.write("Выберите уровень сложности:")
    st.divider()
    
    col1, col2 = st.columns([1, 2])
    with col1:
        st.button("👑 VIP (30 сек)", use_container_width=True, on_click=start_mode, args=("VIP", 30))
    with col2:
        st.info(MODE_INFO[0])
        
    col3, col4 = st.columns([1, 2])
    with col3:
        st.button("🐾 Лайт (20 сек)", use_container_width=True, on_click=start_mode, args=("Лайт", 20))
    with col4:
        st.info(MODE_INFO[1])
        
    col5, col6 = st.columns([1, 2])
    with col5:
        st.button("🎓 Всезнайка (13 сек)", use_container_width=True, on_click=start_mode, args=("Всезнайка", 13))
    with col6:
        st.info(MODE_INFO[2])

    st.divider()
    st.subheader("🏆 Топ-5 рекордов")
    tab1, tab2, tab3 = st.tabs(["👑 VIP", "🐾 Лайт", "🎓 Всезнайка"])
    with tab1:
        show_leaderboard("VIP")
    with tab2:
        show_leaderboard("Лайт")
    with tab3:
        show_leaderboard("Всезнайка")

# ==========================================
# ЭКРАН 2: ИГРА С ТАЙМЕРОМ И КАДРАМИ ПЕРСОНАЖЕЙ
# ==========================================
elif st.session_state.step < len(st.session_state.quiz_list):
    total = len(st.session_state.quiz_list)
    step = st.session_state.step
    current_q = st.session_state.quiz_list[step]

    top_left, top_right = st.columns([1, 2])

    with top_left:
        if not st.session_state.answered:
            @st.fragment(run_every=1)
            def live_timer():
                elapsed = int(time.time() - st.session_state.q_start_time)
                remaining = max(0, st.session_state.time_limit - elapsed)
                if remaining > 5:
                    st.markdown(f"### ⏱️ {remaining} сек")
                else:
                    st.markdown(f"### 🔥 {remaining} сек")
                if remaining == 0 and not st.session_state.answered:
                    evaluate_answer(auto_timeout=True)
                    st.rerun()
            live_timer()
        else:
            st.markdown("### ⏸️ Стоп")

    with top_right:
        st.caption(f"Режим: **{st.session_state.mode}** | Вопрос {step + 1} из {total} | Верно: {st.session_state.score}")

    st.progress(step / total)

    with st.container(key=f"q_box_{step}"):
        st.subheader(current_q["question"])

    st.text_input(
        "Кто это? Введите имя:",
        disabled=st.session_state.answered,
        key=f"input_{step}",
        placeholder="Напишите имя персонажа..."
    )

    if st.session_state.warning_msg:
        st.warning(st.session_state.warning_msg)

    if not st.session_state.answered:
        st.button("Проверить", on_click=evaluate_answer, args=(False,))
    else:
        res_col, img_col = st.columns([2, 1])
        with res_col:
            if st.session_state.time_expired:
                if st.session_state.last_correct:
                    st.success(f"⏰ Время вышло, но ответ засчитан! Верно: **{current_q['display_answer']}**.")
                else:
                    st.error(f"⏰ Время вышло! Правильный ответ: **{current_q['display_answer']}**.")
            else:
                if st.session_state.last_correct:
                    st.success(f"✅ Верно! Это **{current_q['display_answer']}**.")
                else:
                    st.error(f"❌ Неверно! Правильный ответ: **{current_q['display_answer']}**.")

            st.button("Следующий персонаж ➔", on_click=next_question)

        with img_col:
            real_img = find_image_file(current_q.get("image", ""))
            if real_img:
                st.image(real_img, width=180)
# ==========================================
# ЭКРАН 3: ФИНАЛ С РЕАКЦИЯМИ ЛАФАЙЕТА И ТОП-5
# ==========================================
else:
    st.progress(1.0)
    mode = st.session_state.mode
    total = len(st.session_state.quiz_list)
    score = st.session_state.score
    total_time = round(st.session_state.total_time, 1)
    percent = (score / total) * 100

    st.title("🏁 Итоги квиза")
    st.subheader(f"Режим «{mode}»: {score} из {total} ({percent:.0f}%) за {total_time} сек")

    if percent < 50:
        reaction = REACTIONS["low"]
        st.error(f"**{reaction['text']}**")
    elif percent < 75:
        reaction = REACTIONS["mid"]
        st.warning(f"**{reaction['text']}**")
    elif percent < 100:
        reaction = REACTIONS["high"]
        st.info(f"**{reaction['text']}**")
    else:
        st.balloons()
        reaction = REACTIONS["perfect"]
        st.success(f"**{reaction['text']}**")

    real_reaction_img = find_image_file(reaction.get("image", ""))
    if real_reaction_img:
        st.image(real_reaction_img, width=280)

    if is_top_5(mode, score, total_time) and not st.session_state.record_saved:
        st.divider()
        st.success("🎉 Вы попали в Топ-5 этого режима! Впишите имя для таблицы рекордов:")
        rec_name = st.text_input("Ваше имя:", placeholder="Например, Кот Томас", key="rec_name_input")
        if st.button("Сохранить рекорд"):
            if rec_name.strip() == "":
                st.warning("Введите имя, чтобы попасть в таблицу!")
            else:
                add_record(mode, rec_name, score, total, total_time)
                st.session_state.record_saved = True
                st.rerun()

    st.divider()
    st.subheader(f"🏆 Топ-5: режим «{mode}»")
    show_leaderboard(mode)

    st.divider()
    col_again, col_menu = st.columns(2)
    with col_again:
        st.button(
            "Пройти этот режим заново",
            use_container_width=True,
            on_click=start_mode,
            args=(mode, st.session_state.time_limit)
        )
    with col_menu:
        st.button(
            "Выбрать другой уровень",
            use_container_width=True,
            on_click=back_to_menu
        )
