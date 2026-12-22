import json
import time
import urllib.request
import urllib.error
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

TOKEN = "DCJADI0NFNEQYFTQFIHSQGHVHFLNUXVLWEPDXETPELWBWGOAAQCSODKTSWILOHYU"
ADMIN_ID = "b0BE8Qf0B21E08f15fbd61ead8957c14"

BASE_URL = "https://botapi.rubika.ir/v3/" + TOKEN + "/"
START_TIME = int(time.time())

# سرور کوچک برای بیدار موندن روی هاست رایگان Render
class DummyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

def run_dummy_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), DummyHandler)
    server.serve_forever()

threading.Thread(target=run_dummy_server, daemon=True).start()

def get_save_path(filename):
    for base in ["/storage/emulated/0/", "."]:
        try:
            full = os.path.join(base, filename)
            with open(full, "a", encoding="utf-8"):
                pass
            return full
        except Exception:
            continue
    return filename

REPORTS_FILE = get_save_path("reports.json")

def load_reports():
    if os.path.exists(REPORTS_FILE):
        try:
            with open(REPORTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_report(report_data):
    reports = load_reports()
    reports.append(report_data)
    if len(reports) > 200:
        reports = reports[-200:]
    try:
        with open(REPORTS_FILE, "w", encoding="utf-8") as f:
            json.dump(reports, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("خطا در ذخیره گزارش:", e, flush=True)

def api_call(method, data=None, max_retries=4):
    url = BASE_URL + method
    payload = json.dumps(data or {}, ensure_ascii=False).encode("utf-8")

    for attempt in range(max_retries):
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (500, 502, 503, 504):
                wait = min(2 ** attempt, 8)
                print(f"⚠️ خطای سرور {e.code} - تلاش {attempt + 1}/{max_retries}، {wait} ثانیه صبر...", flush=True)
                time.sleep(wait)
                continue
            print(f"❌ خطای HTTP {e.code}: {e.reason}", flush=True)
            return None
        except Exception as e:
            wait = min(2 ** attempt, 8)
            print(f"⚠️ خطای اتصال ({e}) - تلاش {attempt + 1}/{max_retries}، {wait} ثانیه صبر...", flush=True)
            time.sleep(wait)
            continue
    return None

def btn(text, btn_id):
    return {"id": btn_id, "type": "Simple", "button_text": text}

def make_keypad(rows):
    return {
        "rows": [{"buttons": row} for row in rows],
        "resize_keyboard": True,
        "on_time_keyboard": False
    }

# ===== منوی دانشجو =====
STUDENT_MAIN_KEYPAD = make_keypad([
    [btn("📁 گزارش مشکل فایل", "report_issue")],
    [btn("📩 ارتباط با مدیر", "contact_admin")]
])

ISSUE_KEYPAD = make_keypad([
    [btn("🎬 مشکل در دانلود ویدیو", "issue_video")],
    [btn("📄 مشکل در دانلود جزوه", "issue_notes")],
    [btn("📌 سایر مشکلات", "issue_other")],
    [btn("🔙 بازگشت به منوی اصلی", "back_main")]
])

FINISH_KEYPAD = make_keypad([
    [btn("✅ پایان و ارسال گزارش", "finish_report")],
    [btn("🔙 انصراف و بازگشت", "back_main")]
])

# ===== منوی مدیریت =====
ADMIN_MAIN_KEYPAD = make_keypad([
    [btn("📊 آمار ربات", "admin_stats"), btn("📋 آخرین گزارش‌ها", "admin_reports")],
    [btn("📂 تفکیک دسته‌ها", "admin_categories"), btn("🧪 تست منوی دانشجو", "admin_test_student")]
])

STUDENT_TEST_KEYPAD = make_keypad([
    [btn("📁 گزارش مشکل فایل", "report_issue")],
    [btn("📩 ارتباط با مدیر", "contact_admin")],
    [btn("🔙 بازگشت به منوی مدیریت", "back_admin_menu")]
])

# ===== کیبوردهای پاسخ مدیر به دانشجو (فقط بخش ارتباط با مدیر) =====
def make_reply_student_keypad(student_chat_id):
    return make_keypad([
        [btn("↩️ پاسخ به این دانشجو", f"reply_student_{student_chat_id}")],
        [btn("🔙 بازگشت به منوی مدیریت", "back_admin_menu")]
    ])

ADMIN_REPLY_KEYPAD = make_keypad([
    [btn("✅ ارسال پاسخ به دانشجو", "send_admin_reply")],
    [btn("🔙 انصراف و بازگشت", "cancel_admin_reply")]
])

CATEGORY_TITLES = {
    "issue_video": "🎬 مشکل در دانلود ویدیو",
    "issue_notes": "📄 مشکل در دانلود جزوه",
    "issue_other": "📌 سایر مشکلات",
    "contact_admin": "📩 ارتباط با مدیر"
}

def send_message(chat_id, text, keypad=None):
    data = {"chat_id": str(chat_id), "text": text}
    if keypad:
        data["chat_keypad"] = keypad
        data["chat_keypad_type"] = "New"
    res = api_call("sendMessage", data)
    if not res or res.get("status") != "OK":
        print("خطا در ارسال پیام:", res, flush=True)
    return res

def forward_message(to_chat_id, from_chat_id, message_id):
    data = {
        "to_chat_id": str(to_chat_id),
        "from_chat_id": str(from_chat_id),
        "message_id": str(message_id)
    }
    res = api_call("forwardMessage", data)
    if res and res.get("status") == "OK":
        print("✅ پیام با forwardMessage ارسال شد", flush=True)
        return res
    print("⚠️ خطای forwardMessage:", res, flush=True)
    return None

def send_file_to_chat(chat_id, file_id, file_type="Image", file_name="", caption=""):
    ft = str(file_type or "Image")
    if ft.lower() in ("image", "photo", "picture"):
        types_to_try = ["Image", "File"]
    elif ft.lower() == "video":
        types_to_try = ["Video", "File"]
    else:
        types_to_try = ["File"]

    for t in types_to_try:
        data = {
            "chat_id": str(chat_id),
            "file_id": str(file_id),
            "file_type": t,
            "text": caption or ""
        }
        res = api_call("sendFile", data)
        if res and res.get("status") == "OK":
            print(f"✅ فایل با sendFile ارسال شد (type={t})", flush=True)
            return res
    return None

def extract_file_info(msg):
    file_id = None
    file_type = None
    file_name = ""

    val = msg.get("file")
    if isinstance(val, dict):
        file_id = val.get("file_id") or val.get("id")
        file_type = val.get("type") or val.get("file_type")
        file_name = val.get("file_name") or val.get("name") or ""
    elif isinstance(val, str) and val:
        file_id = val

    if not file_id:
        for key, default_type in [
            ("image", "Image"), ("video", "Video"),
            ("document", "File"), ("audio", "Audio"),
            ("voice", "Voice"), ("gif", "Gif"), ("sticker", "Sticker")
        ]:
            v = msg.get(key)
            if isinstance(v, dict):
                fid = v.get("file_id") or v.get("id")
                if fid:
                    file_id = fid
                    file_type = v.get("type") or v.get("file_type") or default_type
                    file_name = v.get("file_name") or v.get("name") or ""
                    break
            elif isinstance(v, str) and v:
                file_id = v
                file_type = default_type
                break

    if not file_id and msg.get("file_id"):
        file_id = msg.get("file_id")
        file_type = msg.get("file_type") or msg.get("type")

    if not file_id:
        return None, "File", ""

    ext = os.path.splitext((file_name or "").lower())[1]
    if ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
        file_type = "Image"
    elif ext in (".gif",):
        file_type = "Gif"
    elif ext in (".mp4", ".mkv", ".mov", ".avi", ".webm", ".3gp"):
        file_type = "Video"
    elif ext in (".mp3", ".wav", ".ogg", ".m4a"):
        file_type = "Audio"

    if not file_type:
        file_type = "File"
    if str(file_type).lower() in ("photo", "picture", "image"):
        file_type = "Image"
    elif str(file_type).lower() == "video":
        file_type = "Video"
    elif str(file_type).lower() == "file":
        file_type = "File"

    return file_id, file_type, file_name

user_sessions = {}
admin_test_mode = {}
admin_reply_state = {}
processed_updates = set()
recent_starts = {}

def is_admin(chat_id):
    return str(chat_id) == str(ADMIN_ID)

def send_student_main_menu(chat_id, test_mode=False):
    keypad = STUDENT_TEST_KEYPAD if test_mode else STUDENT_MAIN_KEYPAD
    text = (
        "🧪 حالت تست منوی دانشجو فعال شد.\nبرای بازگشت به منوی مدیریت دکمه پایین را بزنید:"
        if test_mode else
        "سلام دانشجوی عزیز! 👋\nلطفاً یکی از گزینه‌های زیر را انتخاب کنید:"
    )
    send_message(chat_id, text, keypad)

def send_admin_main_menu(chat_id):
    admin_test_mode.pop(chat_id, None)
    admin_reply_state.pop(chat_id, None)
    send_message(
        chat_id,
        "👨‍💼 سلام مدیر عزیز!\nبه پنل مدیریت ربات پشتیبانی خوش آمدید.\nلطفاً یکی از گزینه‌های زیر را انتخاب کنید:",
        ADMIN_MAIN_KEYPAD
    )

def start_report_session(chat_id, sender_id, category, test_mode=False):
    user_sessions[chat_id] = {
        "category": category,
        "sender_id": str(sender_id),
        "items": [],
        "test_mode": test_mode
    }
    title = CATEGORY_TITLES.get(category, "📌 گزارش")
    prompt = (
        f"📂 دسته انتخاب‌شده: {title}\n\n"
        "لطفاً مشکل یا پیام خود را بنویسید.\n"
        "می‌توانید هر تعداد متن، عکس یا فیلم پشت سر هم بفرستید.\n\n"
        "پس از اتمام، روی دکمه «✅ پایان و ارسال گزارش» بزنید:"
    )
    send_message(chat_id, prompt, FINISH_KEYPAD)

def finalize_session(chat_id):
    session = user_sessions.get(chat_id)
    if not session:
        send_message(chat_id, "⚠️ در حال حاضر گزارشی در حال ثبت نیست.", STUDENT_MAIN_KEYPAD)
        return

    items = session.get("items") or []
    if not items:
        send_message(
            chat_id,
            "⚠️ هنوز هیچ پیام یا فایلی ارسال نکرده‌اید!\nابتدا مشکل خود را بنویسید یا عکس/فیلم بفرستید.",
            FINISH_KEYPAD
        )
        return

    category = session.get("category")
    sender_id = session.get("sender_id")
    test_mode = session.get("test_mode", False)
    title = CATEGORY_TITLES.get(category, "📌 گزارش")

    report_data = {
        "time": int(time.time()),
        "chat_id": str(chat_id),
        "sender_id": str(sender_id),
        "category": category,
        "title": title,
        "items_count": len(items),
        "texts": [it.get("text", "") for it in items if it.get("text")],
        "is_test": test_mode
    }
    save_report(report_data)

    header = (
        f"📋 {'[تست مدیر] ' if test_mode else ''}گزارش جدید از دانشجو\n"
        f"📂 دسته: {title}\n"
        f"🆔 آیدی چت دانشجو: {chat_id}\n"
        f"👤 آیدی کاربر: {sender_id}\n"
        f"🔢 تعداد موارد ارسالی: {len(items)}"
    )
    send_message(ADMIN_ID, header)

    for idx, item in enumerate(items, start=1):
        kind = item.get("kind")
        text = (item.get("text") or "").strip()

        if kind == "text":
            send_message(ADMIN_ID, f"💬 پیام {idx}:\n{text}")

        elif kind == "file":
            file_id = item.get("file_id")
            file_type = item.get("file_type") or "Image"
            file_name = item.get("file_name") or ""
            msg_id = item.get("msg_id")
            from_chat = item.get("from_chat_id") or chat_id

            sent = False
            if msg_id and from_chat:
                res = forward_message(ADMIN_ID, from_chat, msg_id)
                if res:
                    sent = True

            if not sent and file_id:
                caption = f"📎 فایل {idx} (نوع: {file_type})"
                if file_name:
                    caption += f"\nنام فایل: {file_name}"
                if text:
                    caption += f"\nتوضیح: {text}"
                res = send_file_to_chat(ADMIN_ID, file_id, file_type, file_name, caption)
                if res:
                    sent = True

            if not sent:
                fallback = f"⚠️ ارسال مستقیم فایل {idx} ناموفق بود.\nنوع: {file_type}\nنام: {file_name}\nfile_id: {file_id}"
                if text:
                    fallback += f"\nتوضیح: {text}"
                send_message(ADMIN_ID, fallback)

    # در بخش «ارتباط با مدیر»، دکمه پاسخ به دانشجو برای مدیر ارسال شود
    if category == "contact_admin" and not test_mode:
        send_message(
            ADMIN_ID,
            f"💬 پایان پیام بخش «ارتباط با مدیر»\n"
            f"🆔 آیدی دانشجو: {chat_id}\n\n"
            "در صورت نیاز می‌توانید با دکمه زیر به همین دانشجو پاسخ دهید:",
            make_reply_student_keypad(chat_id)
        )

    user_sessions.pop(chat_id, None)
    if test_mode and is_admin(chat_id):
        send_student_main_menu(chat_id, test_mode=True)
    else:
        send_message(chat_id, "✅ گزارش شما با موفقیت ثبت و برای مدیر ارسال شد.", STUDENT_MAIN_KEYPAD)

print("در حال اتصال به روبیکا...", flush=True)
me = api_call("getMe", {})
if me and me.get("status") == "OK":
    print("✅ ربات با موفقیت وصل شد!", flush=True)
else:
    print("❌ خطا در توکن یا اتصال:", me, flush=True)

print("در حال پاکسازی پیام‌های قدیمی...", flush=True)
last_offset_id = None
for _ in range(10):
    payload = {"limit": 50}
    if last_offset_id:
        payload["offset_id"] = str(last_offset_id)
    drain_res = api_call("getUpdates", payload)
    if not drain_res or drain_res.get("status") != "OK":
        break
    d = drain_res.get("data") or {}
    upds = d.get("updates") or []
    nxt = d.get("next_offset_id") or d.get("next_id")
    if nxt:
        last_offset_id = str(nxt)
    if not upds:
        break
    time.sleep(0.2)

print("✅ ربات آماده است! حالا توی روبیکا به ربات /start بده...", flush=True)

while True:
    payload = {"limit": 50}
    if last_offset_id:
        payload["offset_id"] = str(last_offset_id)

    res = api_call("getUpdates", payload)
    if not res or res.get("status") != "OK":
        time.sleep(1)
        continue

    data = res.get("data") or {}
    next_offset = data.get("next_offset_id") or data.get("next_id")
    if next_offset:
        last_offset_id = str(next_offset)

    updates = data.get("updates") or []
    for upd in updates:
        upd_type = upd.get("type")
        chat_id = str(upd.get("chat_id") or "")
        upd_time = int(upd.get("update_time") or 0)

        if not chat_id or upd_type == "StoppedBot":
            continue

        if upd_time and upd_time < START_TIME - 10:
            continue

        msg = upd.get("new_message") or {}
        msg_id = str(msg.get("message_id") or "")
        dedup_key = (upd_type, chat_id, upd_time, msg_id)
        if dedup_key in processed_updates:
            continue
        processed_updates.add(dedup_key)
        if len(processed_updates) > 3000:
            processed_updates.clear()

        if upd_type == "StartedBot":
            now = time.time()
            if now - recent_starts.get(chat_id, 0) > 1:
                recent_starts[chat_id] = now
                user_sessions.pop(chat_id, None)
                admin_reply_state.pop(chat_id, None)
                if is_admin(chat_id):
                    send_admin_main_menu(chat_id)
                else:
                    send_student_main_menu(chat_id)
            continue

        if upd_type != "NewMessage":
            continue

        text = (msg.get("text") or "").strip()
        aux = msg.get("aux_data") or {}
        if isinstance(aux, str):
            try:
                aux = json.loads(aux)
            except Exception:
                aux = {}
        btn_id = str(aux.get("button_id") or msg.get("button_id") or "").strip()
        sender_id = str(msg.get("sender_id") or chat_id)
        file_id, file_type, file_name = extract_file_info(msg)

        if not text and not btn_id and not file_id:
            continue

        print(f"📩 پیام | chat_id={chat_id} | متن={text} | btn={btn_id} | فایل={bool(file_id)} ({file_type})", flush=True)

        if text == "/start":
            now = time.time()
            if now - recent_starts.get(chat_id, 0) > 1:
                recent_starts[chat_id] = now
                user_sessions.pop(chat_id, None)
                admin_reply_state.pop(chat_id, None)
                if is_admin(chat_id):
                    send_admin_main_menu(chat_id)
                else:
                    send_student_main_menu(chat_id)
            continue

        if text in ["/id", "/myid", "آیدی من"]:
            send_message(chat_id, f"🆔 آیدی چت شما:\n{chat_id}")
            continue

        if text == "/admin" and is_admin(chat_id):
            user_sessions.pop(chat_id, None)
            admin_reply_state.pop(chat_id, None)
            send_admin_main_menu(chat_id)
            continue

        if text == "/cancel":
            user_sessions.pop(chat_id, None)
            admin_reply_state.pop(chat_id, None)
            if is_admin(chat_id):
                send_admin_main_menu(chat_id)
            else:
                send_student_main_menu(chat_id)
            continue

        # ===== بخش پاسخ مدیر به دانشجو (فقط در بخش ارتباط با مدیر) =====
        if is_admin(chat_id):
            if btn_id.startswith("reply_student_"):
                target_student = btn_id[len("reply_student_"):].strip()
                admin_test_mode.pop(chat_id, None)
                user_sessions.pop(chat_id, None)
                admin_reply_state[chat_id] = {
                    "target": target_student,
                    "items": []
                }
                send_message(
                    chat_id,
                    f"✍️ در حال پاسخ به دانشجو:\n{target_student}\n\n"
                    "لطفاً متن، عکس یا فیلم پاسخ خود را بفرستید.\n"
                    "سپس روی دکمه «✅ ارسال پاسخ به دانشجو» بزنید:",
                    ADMIN_REPLY_KEYPAD
                )
                continue

            reply_state = admin_reply_state.get(chat_id)
            if reply_state:
                if btn_id == "cancel_admin_reply" or text in ["🔙 انصراف و بازگشت", "🔙 بازگشت به منوی مدیریت", "بازگشت به منوی اصلی"]:
                    admin_reply_state.pop(chat_id, None)
                    send_admin_main_menu(chat_id)
                    continue

                if btn_id == "send_admin_reply" or text == "✅ ارسال پاسخ به دانشجو":
                    items_to_send = reply_state.get("items") or []
                    if not items_to_send:
                        send_message(
                            chat_id,
                            "⚠️ هنوز هیچ پاسخی ننوشته یا ارسال نکرده‌اید!\n"
                            "ابتدا متن، عکس یا فیلم پاسخ را بفرستید.",
                            ADMIN_REPLY_KEYPAD
                        )
                        continue

                    target_chat = str(reply_state.get("target") or "").strip()
                    if not target_chat:
                        admin_reply_state.pop(chat_id, None)
                        send_message(chat_id, "⚠️ آیدی دانشجو نامعتبر است.", ADMIN_MAIN_KEYPAD)
                        continue

                    send_message(target_chat, "📩 پاسخ جدید از طرف مدیر:", STUDENT_MAIN_KEYPAD)

                    for idx, it in enumerate(items_to_send, start=1):
                        ikind = it.get("kind")
                        itext = (it.get("text") or "").strip()

                        if ikind == "text":
                            send_message(target_chat, f"💬 {itext}")
                        elif ikind == "file":
                            ifile_id = it.get("file_id")
                            iftype = it.get("file_type") or "Image"
                            ifname = it.get("file_name") or ""
                            imsg_id = it.get("msg_id")
                            sent_ok = False

                            if imsg_id:
                                res_fwd = forward_message(target_chat, chat_id, imsg_id)
                                if res_fwd:
                                    sent_ok = True

                            if not sent_ok and ifile_id:
                                res_file = send_file_to_chat(target_chat, ifile_id, iftype, ifname, itext)
                                if res_file:
                                    sent_ok = True

                            if not sent_ok:
                                send_message(target_chat, f"📎 فایل پاسخ (نوع: {iftype})\n{itext}")

                    # متن ویرایش شده درخواستی
                    send_message(
                        target_chat,
                        "✅ برای ارسال پیام جدید از دکمه «ارتباط با مدیر» استفاده کنید.",
                        STUDENT_MAIN_KEYPAD
                    )
                    admin_reply_state.pop(chat_id, None)
                    send_message(
                        chat_id,
                        f"✅ پاسخ شما با موفقیت برای دانشجو ({target_chat}) ارسال شد.",
                        ADMIN_MAIN_KEYPAD
                    )
                    continue

                if file_id:
                    reply_state["items"].append({
                        "kind": "file",
                        "file_id": file_id,
                        "file_type": file_type,
                        "file_name": file_name,
                        "text": text,
                        "msg_id": msg_id,
                        "from_chat_id": chat_id
                    })
                elif text:
                    reply_state["items"].append({
                        "kind": "text",
                        "text": text
                    })
                else:
                    continue

                cnt = len(reply_state["items"])
                send_message(
                    chat_id,
                    f"✅ مورد شماره {cnt} از پاسخ آماده شد.\n"
                    "می‌توانید پیام، عکس یا فیلم بعدی را بفرستید، یا برای ارسال نهایی روی دکمه زیر بزنید:",
                    ADMIN_REPLY_KEYPAD
                )
                continue

        # ===== بخش مدیریت =====
        if is_admin(chat_id) and not admin_test_mode.get(chat_id):
            if btn_id == "back_admin_menu" or text == "🔙 بازگشت به منوی مدیریت":
                user_sessions.pop(chat_id, None)
                send_admin_main_menu(chat_id)
                continue

            if btn_id == "admin_test_student" or text == "🧪 تست منوی دانشجو":
                user_sessions.pop(chat_id, None)
                admin_test_mode[chat_id] = True
                send_student_main_menu(chat_id, test_mode=True)
                continue

            if btn_id == "admin_stats" or text == "📊 آمار ربات":
                reports = load_reports()
                total = len(reports)
                unique_users = len(set(r.get("chat_id") for r in reports))
                send_message(
                    chat_id,
                    f"📊 آمار کلی ربات:\n\n"
                    f"🔢 کل گزارش‌های ثبت‌شده: {total}\n"
                    f"👥 تعداد دانشجویان گزارش‌دهنده: {unique_users}\n"
                    f"🕒 آخرین بروزرسانی: {time.strftime('%H:%M:%S')}",
                    ADMIN_MAIN_KEYPAD
                )
                continue

            if btn_id == "admin_categories" or text == "📂 تفکیک دسته‌ها":
                reports = load_reports()
                counts = {k: 0 for k in CATEGORY_TITLES}
                for r in reports:
                    cat = r.get("category")
                    if cat in counts:
                        counts[cat] += 1
                msg_text = "📂 تفکیک گزارش‌ها بر اساس دسته:\n\n"
                for k, title in CATEGORY_TITLES.items():
                    msg_text += f"{title}: {counts[k]} مورد\n"
                send_message(chat_id, msg_text, ADMIN_MAIN_KEYPAD)
                continue

            if btn_id == "admin_reports" or text == "📋 آخرین گزارش‌ها":
                reports = load_reports()
                if not reports:
                    send_message(chat_id, "📋 هنوز هیچ گزارشی ثبت نشده است.", ADMIN_MAIN_KEYPAD)
                else:
                    last_reports = reports[-5:][::-1]
                    msg_text = "📋 آخرین ۵ گزارش دریافتی:\n\n"
                    for i, r in enumerate(last_reports, 1):
                        t = time.strftime("%H:%M", time.localtime(r.get("time", 0)))
                        msg_text += (
                            f"{i}. {r.get('title', '')} | {t}\n"
                            f"   👤 {r.get('chat_id', '')} | موارد: {r.get('items_count', 0)}\n\n"
                        )
                    send_message(chat_id, msg_text, ADMIN_MAIN_KEYPAD)
                continue

        # ===== بخش دانشجو (یا حالت تست مدیر) =====
        is_testing = is_admin(chat_id) and admin_test_mode.get(chat_id, False)

        if btn_id == "back_admin_menu" and is_admin(chat_id):
            user_sessions.pop(chat_id, None)
            admin_test_mode.pop(chat_id, None)
            send_admin_main_menu(chat_id)
            continue

        if btn_id == "finish_report" or text == "✅ پایان و ارسال گزارش":
            finalize_session(chat_id)
            continue

        if btn_id == "report_issue" or text in ["📁 گزارش مشکل فایل", "گزارش مشکل فایل"]:
            user_sessions.pop(chat_id, None)
            send_message(chat_id, "لطفاً نوع مشکل خود را انتخاب کنید:", ISSUE_KEYPAD)
            continue

        if btn_id == "contact_admin" or text in ["📩 ارتباط با مدیر", "ارتباط با مدیر"]:
            start_report_session(chat_id, sender_id, "contact_admin", test_mode=is_testing)
            continue

        if btn_id == "issue_video" or text in ["🎬 مشکل در دانلود ویدیو", "مشکل در دانلود ویدیو"]:
            start_report_session(chat_id, sender_id, "issue_video", test_mode=is_testing)
            continue

        if btn_id == "issue_notes" or text in ["📄 مشکل در دانلود جزوه", "مشکل در دانلود جزوه"]:
            start_report_session(chat_id, sender_id, "issue_notes", test_mode=is_testing)
            continue

        if btn_id == "issue_other" or text in ["📌 سایر مشکلات", "سایر مشکلات"]:
            start_report_session(chat_id, sender_id, "issue_other", test_mode=is_testing)
            continue

        if btn_id == "back_main" or text in ["🔙 بازگشت به منوی اصلی", "بازگشت به منوی اصلی", "🔙 انصراف و بازگشت"]:
            user_sessions.pop(chat_id, None)
            if is_admin(chat_id):
                if admin_test_mode.get(chat_id):
                    send_student_main_menu(chat_id, test_mode=True)
                else:
                    send_admin_main_menu(chat_id)
            else:
                send_student_main_menu(chat_id)
            continue

        session = user_sessions.get(chat_id)
        if session:
            if file_id:
                session["items"].append({
                    "kind": "file",
                    "file_id": file_id,
                    "file_type": file_type,
                    "file_name": file_name,
                    "text": text,
                    "msg_id": msg_id,
                    "from_chat_id": chat_id
                })
            elif text:
                session["items"].append({"kind": "text", "text": text})

            count = len(session["items"])
            send_message(
                chat_id,
                f"✅ مورد شماره {count} دریافت شد.\n"
                "می‌توانید پیام، عکس یا فیلم بعدی را بفرستید، یا برای ارسال نهایی روی دکمه زیر بزنید:",
                FINISH_KEYPAD
            )
            continue

        if is_admin(chat_id):
            if admin_test_mode.get(chat_id):
                send_student_main_menu(chat_id, test_mode=True)
            else:
                send_admin_main_menu(chat_id)
        else:
            send_student_main_menu(chat_id)

    time.sleep(1)
