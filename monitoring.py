"""
SDMA Solar - MONITOR BOT
- Sirf unhi logo ko reply karta hai jinhein message bheja tha
- Conversation history yaad rakhta hai
- Personal contacts ko reply nahi karta
- Dono bots alag windows mein chalte hain
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright
from ai_responder import handle_incoming_message

# Sender ne jinhe message bheja unka file
SENT_FILE      = Path("sent_numbers.json")
REPLIED_FILE   = Path("replied_messages.json")
# Conversation history
CONV_FILE      = Path("conversations.json")

CHECK_INTERVAL = 12  # seconds


# ============================================
# DATA HELPERS
# ============================================

def load_sent_numbers() -> set:
    """Jinhe message bheja tha unki list"""
    try:
        if SENT_FILE.exists():
            data = json.loads(SENT_FILE.read_text())
            # Normalize karo - sirf digits + 91 prefix
            normalized = set()
            for p in data:
                digits = ''.join(filter(str.isdigit, str(p)))
                if len(digits) == 10:
                    digits = "91" + digits
                normalized.add(digits)
            return normalized
    except Exception:
        pass
    return set()


def normalize_phone(phone: str) -> str:
    """Phone ko standard format mein"""
    digits = ''.join(filter(str.isdigit, str(phone)))
    if len(digits) == 10:
        digits = "91" + digits
    return digits


def load_replied() -> dict:
    try:
        if REPLIED_FILE.exists():
            return json.loads(REPLIED_FILE.read_text())
    except Exception:
        pass
    return {}


def save_replied(data: dict):
    REPLIED_FILE.write_text(json.dumps(data))


def load_conversations() -> dict:
    try:
        if CONV_FILE.exists():
            return json.loads(CONV_FILE.read_text())
    except Exception:
        pass
    return {}


def save_conversation(phone: str, role: str, message: str):
    convs = load_conversations()
    if phone not in convs:
        convs[phone] = []
    convs[phone].append({
        "role": role,
        "content": message,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    # Sirf last 20 messages rakho
    convs[phone] = convs[phone][-20:]
    CONV_FILE.write_text(json.dumps(convs, ensure_ascii=False))


# ============================================
# BROWSER SETUP - ALAG SESSION FOLDER
# ============================================

async def start_monitor_browser():
    """
    Monitor ke liye ALAG session folder use karo
    Taaki sender se conflict na ho
    """
    playwright = await async_playwright().start()
    
    # ALAG folder - monitor_session (sender ka whatsapp_session se alag)
    user_data_dir = Path("./monitor_session")
    user_data_dir.mkdir(exist_ok=True)

    browser = await playwright.chromium.launch_persistent_context(
        user_data_dir=str(user_data_dir),
        headless=False,
        args=["--no-sandbox", "--disable-dev-shm-usage"],
        viewport={"width": 1280, "height": 800}
    )

    page = browser.pages[0] if browser.pages else await browser.new_page()
    await page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
    
    print("📱 Monitor browser khul gaya!")
    print("   ➡️  Agar QR dikhe to DOOSRE phone se scan karo")
    print("      Ya same phone se: WhatsApp → Linked Devices → Link Device\n")
    
    # Login wait
    print("⏳ Login ka wait...")
    for i in range(120):
        try:
            el = await page.query_selector("div[aria-label='Chat list']")
            if el:
                print("✅ Monitor bot login ho gaya!\n")
                break
        except Exception:
            pass
        if i % 20 == 0 and i > 0:
            print(f"   {i}s... wait kar raha hoon")
        await asyncio.sleep(1)
    
    return playwright, browser, page


# ============================================
# MESSAGE READING
# ============================================

async def get_last_message_from_chat(page, phone_digits: str):
    """
    Specific number ki chat kholo aur last incoming message lo
    Returns: (message_text, message_time, all_messages_for_context)
    """
    try:
        url = f"https://web.whatsapp.com/send?phone={phone_digits}&app_absent=0"
        await page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(4)

        # Saare incoming messages lo
        all_incoming = await page.query_selector_all("div.message-in")
        
        if not all_incoming:
            return None, None

        last = all_incoming[-1]

        # Text
        text_el = await last.query_selector("span.selectable-text span")
        if not text_el:
            text_el = await last.query_selector("span.selectable-text")
        if not text_el:
            return None, None

        text = (await text_el.inner_text()).strip()
        if not text:
            return None, None

        # Time
        time_el = await last.query_selector("span[data-testid='msg-meta']")
        time_str = (await time_el.inner_text()).strip() if time_el else datetime.now().strftime("%H:%M")

        return text, time_str

    except Exception as e:
        return None, None


async def send_message(page, message: str) -> bool:
    """Current open chat mein message bhejo"""
    try:
        selectors = [
            'div[data-testid="conversation-compose-box-input"]',
            'div[contenteditable="true"][data-tab="10"]',
            'div[contenteditable="true"][data-tab="1"]',
            'div[contenteditable="true"]',
        ]

        input_box = None
        for sel in selectors:
            el = page.locator(sel).first
            if await el.count() > 0:
                input_box = el
                break

        if not input_box:
            return False

        await input_box.click()
        await asyncio.sleep(0.4)

        lines = message.split('\n')
        for i, line in enumerate(lines):
            await input_box.type(line, delay=12)
            if i < len(lines) - 1:
                await page.keyboard.press("Shift+Enter")

        await asyncio.sleep(0.3)
        await page.keyboard.press("Enter")
        await asyncio.sleep(2)
        return True

    except Exception:
        return False


# ============================================
# MAIN MONITOR LOOP
# ============================================

async def monitor_loop(page):
    """
    Sirf sent_numbers mein jo hain unhe check karo
    """
    replied = load_replied()

    print("=" * 58)
    print("  🤖 SDMA Solar Monitor Bot ACTIVE!")
    print(f"  ⏱️  Har {CHECK_INTERVAL} sec mein check hoga")
    print("  🔒  Sirf campaign contacts ko reply karega")
    print("  🛑  Band karne ke liye Ctrl+C dabao")
    print("=" * 58 + "\n")

    iteration = 0

    while True:
        try:
            iteration += 1
            
            # Fresh sent numbers load karo (sender ne naye add kiye honge)
            sent_numbers = load_sent_numbers()
            
            if not sent_numbers:
                now = datetime.now().strftime("%H:%M:%S")
                print(f"[{now}] ⚠️  sent_numbers.json empty hai - pehle sender.py chalao")
                await asyncio.sleep(CHECK_INTERVAL)
                continue

            now = datetime.now().strftime("%H:%M:%S")
            print(f"[{now}] 🔍 Check #{iteration} | {len(sent_numbers)} numbers monitor ho rahe hain")

            for phone_digits in sent_numbers:
                try:
                    msg_text, msg_time = await get_last_message_from_chat(page, phone_digits)

                    if not msg_text:
                        continue

                    # Unique ID
                    msg_id = f"{phone_digits}_{msg_text[:40]}_{msg_time}"

                    if replied.get(phone_digits) == msg_id:
                        continue  # Already replied

                    print(f"\n   📩 +{phone_digits}: {msg_text[:70]}")

                    # Conversation history bhejo AI ko
                    save_conversation(phone_digits, "user", msg_text)
                    
                    ai_reply = handle_incoming_message("+" + phone_digits, msg_text)
                    print(f"   🤖 AI: {ai_reply[:80]}")

                    sent = await send_message(page, ai_reply)
                    if sent:
                        print(f"   ✅ Reply bhej diya!\n")
                        save_conversation(phone_digits, "assistant", ai_reply)
                        replied[phone_digits] = msg_id
                        save_replied(replied)
                    else:
                        print(f"   ❌ Reply nahi gayi\n")

                    await asyncio.sleep(2)

                except Exception as e:
                    print(f"   ⚠️  {phone_digits} error: {str(e)[:60]}")

            # Home pe wapas
            try:
                await page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
                await asyncio.sleep(2)
            except Exception:
                pass

        except KeyboardInterrupt:
            print("\n\n🛑 Monitor bot band ho raha hai...")
            break
        except Exception as e:
            print(f"   ⚠️  Loop error: {str(e)[:80]}")

        await asyncio.sleep(CHECK_INTERVAL)


# ============================================
# MAIN
# ============================================

async def main():
    print("""
╔══════════════════════════════════════════════════════╗
║   🌞 SDMA Solar - MONITOR BOT                       ║
║   Sirf campaign contacts ko AI reply dega           ║
║   Personal contacts SAFE rahenge ✅                 ║
╚══════════════════════════════════════════════════════╝
    """)

    playwright, browser, page = await start_monitor_browser()

    try:
        await monitor_loop(page)
    except KeyboardInterrupt:
        print("\n👋 Monitor bot band kiya.")
    finally:
        try:
            await browser.close()
            await playwright.stop()
        except Exception:
            pass


if __name__ == "__main__":
    asyncio.run(main())