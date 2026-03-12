"""
SDMA Solar - WhatsApp Bot v3
Actual HTML structure ke basis pe fix kiya
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from whatsapp_bot import WhatsAppWebBot
from ai_responder import handle_incoming_message

# ============================================
# SETTINGS
# ============================================
TEST_PHONE  = "9057291246"
IMAGE_PATH  = None  # r"C:\Users\LENOVO\Desktop\solar.jpg"

TEST_MESSAGE = """Namaste ji! 🙏

Main Sahil hun, *SDMA Solar* ki taraf se aap se baat kar raha hun.

☀️ Hum *8+ saalon* se Sikar mein solar panels install kar rahe hain aur hazaaron ghar roshan kar chuke hain!

*Hamare saath kyun?*
✅ 8+ saal ka bharosa aur tajurba
✅ Top quality solar panels
✅ *5 saal ki FREE service & maintenance*
✅ Bijli bill mein *80% tak ki bachat*
✅ Sikar ka sabse trusted solar brand

Kya aap bhi apna bijli ka bill zero karna chahte hain? 💡

Reply karein aur FREE quote paayein! 🎁
_(STOP likhein agar message nahi chahiye)_"""

# ============================================
# TRACKING
# ============================================
replied_file = Path("replied_messages.json")

def load_replied():
    try:
        if replied_file.exists():
            return json.loads(replied_file.read_text())
    except Exception:
        pass
    return {}

def save_replied(data):
    try:
        replied_file.write_text(json.dumps(data))
    except Exception:
        pass


# ============================================
# CHAT FUNCTIONS - HTML SE MILAE SELECTORS
# ============================================

async def get_all_chat_rows(bot):
    """
    Debug se pata chala:
    - Chat list: div[aria-label='Chat list'][role='grid']
    - Rows: div[role='row'] inside it
    """
    try:
        await bot.page.wait_for_selector(
            "div[aria-label='Chat list']", timeout=5000
        )
        rows = await bot.page.query_selector_all(
            "div[aria-label='Chat list'] div[role='row']"
        )
        return rows
    except Exception:
        return []


async def is_unread_chat(row_el):
    """
    Debug HTML se: unread chats mein ek special indicator hota hai
    HTML mein dekha: '_ak8k' class ke andar unread count/dot hota hai
    """
    try:
        html = await row_el.inner_html()
        
        # Unread indicators jo HTML mein dikh rahe the
        unread_signals = [
            'aria-label="Unread"',
            'data-testid="icon-unread-count"',
            'class="x1rg5ohu"',   # WhatsApp unread bold class
            'icon-unread',
            'unread-count',
        ]
        
        for signal in unread_signals:
            if signal in html:
                return True
        
        # Bold name = unread message indicator
        # Agar span mein x1rg5ohu class hai = bold = unread
        bold_name = await row_el.query_selector(
            'span[class*="x1rg5ohu"]'
        )
        if bold_name:
            name_text = await bold_name.inner_text()
            # System messages filter karo
            if name_text and len(name_text) > 1:
                return True
                
        return False
    except Exception:
        return False


async def get_chat_name(row_el):
    """Chat ka naam lo"""
    try:
        # Debug se: span[dir='auto'][title='name']
        name_el = await row_el.query_selector("span[dir='auto'][title]")
        if name_el:
            return await name_el.get_attribute("title")
        
        name_el = await row_el.query_selector("span[dir='auto']")
        if name_el:
            return await name_el.inner_text()
    except Exception:
        pass
    return "Unknown"


async def click_chat(bot, row_el):
    """Chat pe click karo"""
    try:
        # Gridcell pe click karo
        cell = await row_el.query_selector("div[role='gridcell']")
        if cell:
            await cell.click()
        else:
            await row_el.click()
        await asyncio.sleep(2.5)
        return True
    except Exception:
        return False


async def get_last_incoming_message(bot):
    """
    Current chat ka last incoming message lo
    Debug HTML se: message-in div ke andar selectable-text
    """
    try:
        # Saare incoming messages
        msgs = await bot.page.query_selector_all("div.message-in")
        
        if not msgs:
            # Alternative
            msgs = await bot.page.query_selector_all(
                "div[data-testid='msg-container'][class*='message-in']"
            )
        
        if not msgs:
            return None, None

        last = msgs[-1]
        
        # Text nikalo
        text_el = await last.query_selector("span.selectable-text span")
        if not text_el:
            text_el = await last.query_selector("span.selectable-text")
        if not text_el:
            text_el = await last.query_selector("div[data-testid='msg-text']")
        
        if not text_el:
            return None, None
            
        text = await text_el.inner_text()
        
        # Time nikalo
        time_el = await last.query_selector("span[data-testid='msg-meta']")
        time_str = await time_el.inner_text() if time_el else str(datetime.now().strftime("%H:%M"))
        
        return text.strip(), time_str.strip()
        
    except Exception as e:
        return None, None


async def get_phone_from_url(bot):
    """URL se phone nikalo"""
    try:
        url = bot.page.url
        if "phone=" in url:
            return "+" + url.split("phone=")[1].split("&")[0]
    except Exception:
        pass
    return None


async def send_reply(bot, message: str) -> bool:
    """Reply bhejo"""
    try:
        selectors = [
            'div[data-testid="conversation-compose-box-input"]',
            'div[contenteditable="true"][data-tab="10"]',
            'div[contenteditable="true"][data-tab="1"]',
            'footer div[contenteditable="true"]',
            'div[role="textbox"]',
            'div[contenteditable="true"]',
        ]
        
        input_box = None
        for sel in selectors:
            el = bot.page.locator(sel).first
            if await el.count() > 0:
                input_box = el
                break

        if not input_box:
            return False

        await input_box.click()
        await asyncio.sleep(0.5)

        lines = message.split('\n')
        for i, line in enumerate(lines):
            await input_box.type(line, delay=15)
            if i < len(lines) - 1:
                await bot.page.keyboard.press("Shift+Enter")

        await asyncio.sleep(0.3)
        await bot.page.keyboard.press("Enter")
        await asyncio.sleep(2)
        return True
        
    except Exception as e:
        print(f"   Reply error: {e}")
        return False


async def go_home(bot):
    """WhatsApp home pe wapas jao"""
    try:
        if "send?phone" in bot.page.url or "web.whatsapp.com/#" not in bot.page.url:
            await bot.page.goto(
                "https://web.whatsapp.com",
                wait_until="domcontentloaded"
            )
            await asyncio.sleep(3)
    except Exception:
        pass


# ============================================
# SMARTER APPROACH: Specific chat monitor karo
# ============================================

async def check_specific_chat(bot, phone: str, last_replied: dict) -> bool:
    """
    Ek specific number ki chat kholo aur last message check karo.
    Agar naya message hai to reply karo.
    Returns: True agar reply kiya
    """
    try:
        clean = ''.join(filter(str.isdigit, phone))
        if len(clean) == 10:
            clean = "91" + clean
            
        url = f"https://web.whatsapp.com/send?phone={clean}&app_absent=0"
        await bot.page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(4)

        msg_text, msg_time = await get_last_incoming_message(bot)
        
        if not msg_text:
            return False

        msg_id = f"{phone}_{msg_text[:40]}_{msg_time}"
        
        if last_replied.get(phone) == msg_id:
            return False  # Already replied

        print(f"\n   📩 New message from {phone}: {msg_text[:70]}")
        
        ai_reply = handle_incoming_message("+" + clean, msg_text)
        print(f"   🤖 AI Reply: {ai_reply[:80]}")
        
        sent = await send_reply(bot, ai_reply)
        if sent:
            print(f"   ✅ Reply bhej diya!\n")
            last_replied[phone] = msg_id
            save_replied(last_replied)
            return True
        else:
            print(f"   ❌ Reply nahi gayi\n")
            
    except Exception as e:
        print(f"   ⚠️  Error: {str(e)[:60]}")
    
    return False


# ============================================
# MONITOR LOOP - DUAL APPROACH
# ============================================

async def monitor_replies(bot, phones_to_watch: list, check_interval: int = 15):
    """
    2 tarike se check karta hai:
    1. Chat list mein unread dhundho
    2. Known phones ki chat directly kholo aur check karo
    """
    last_replied = load_replied()
    
    print("\n" + "=" * 55)
    print("  🤖 SDMA Solar Auto-Reply Bot ACTIVE!")
    print(f"  ⏱️  Har {check_interval} sec mein check hoga")
    print(f"  📱  Watch kar raha hai: {len(phones_to_watch)} number(s)")
    print("  🛑  Band karne ke liye Ctrl+C dabao")
    print("=" * 55 + "\n")

    iteration = 0
    
    while True:
        try:
            iteration += 1
            now = datetime.now().strftime("%H:%M:%S")
            print(f"[{now}] 🔍 Check #{iteration}...", end=" ", flush=True)

            replied_any = False

            # METHOD 1: Known phones directly check karo
            for phone in phones_to_watch:
                did_reply = await check_specific_chat(bot, phone, last_replied)
                if did_reply:
                    replied_any = True

            # METHOD 2: Chat list mein unread dhundho
            await go_home(bot)
            rows = await get_all_chat_rows(bot)
            
            if rows:
                for row in rows[:20]:  # Top 20 chats check karo
                    try:
                        unread = await is_unread_chat(row)
                        if not unread:
                            continue
                            
                        name = await get_chat_name(row)
                        
                        # Already watched phones skip karo (already checked above)
                        # Naye unknown numbers handle karo
                        clicked = await click_chat(bot, row)
                        if not clicked:
                            continue
                            
                        phone_from_url = await get_phone_from_url(bot)
                        identifier = phone_from_url or name
                        
                        msg_text, msg_time = await get_last_incoming_message(bot)
                        if not msg_text:
                            await go_home(bot)
                            continue
                            
                        msg_id = f"{identifier}_{msg_text[:40]}_{msg_time}"
                        if last_replied.get(identifier) == msg_id:
                            await go_home(bot)
                            continue
                        
                        print(f"\n   📬 {name} ({identifier}): {msg_text[:60]}")
                        
                        ai_reply = handle_incoming_message(identifier, msg_text)
                        print(f"   🤖 AI: {ai_reply[:80]}")
                        
                        sent = await send_reply(bot, ai_reply)
                        if sent:
                            print(f"   ✅ Reply bheja!\n")
                            last_replied[identifier] = msg_id
                            save_replied(last_replied)
                            replied_any = True
                        
                        await go_home(bot)
                        await asyncio.sleep(1)
                        
                    except Exception as e:
                        print(f"\n   ⚠️  Row error: {str(e)[:50]}")
                        await go_home(bot)

            if not replied_any:
                print("💤 Koi naya reply nahi")

        except KeyboardInterrupt:
            print("\n\n🛑 Bot band ho raha hai...")
            break
        except Exception as e:
            print(f"\n   ⚠️  Loop error: {str(e)[:80]}")
            await go_home(bot)

        await asyncio.sleep(check_interval)


# ============================================
# MAIN
# ============================================

async def main():
    print("""
╔═══════════════════════════════════════════════════╗
║      🌞 SDMA Solar - WhatsApp Bot v3             ║
║      Message bhejo + Auto-Reply dono ek saath    ║
╚═══════════════════════════════════════════════════╝
    """)

    # Jin numbers ko message bheja unki list
    phones_to_watch = [TEST_PHONE]

    bot = WhatsAppWebBot()

    try:
        await bot.start()

        # STEP 1: Message bhejo
        print(f"📤 Message bhej raha hoon {TEST_PHONE} ko...")
        success = await bot.send_message_with_image(
            phone=TEST_PHONE,
            message=TEST_MESSAGE,
            image_path=IMAGE_PATH
        )
        if success:
            print(f"✅ Message bhej diya!\n")
        else:
            print(f"⚠️  Message nahi gaya\n")

        # STEP 2: Home pe wapas
        await go_home(bot)
        await asyncio.sleep(2)

        # STEP 3: Monitor loop
        await monitor_replies(bot, phones_to_watch, check_interval=15)

    except KeyboardInterrupt:
        print("\n👋 Bot band kiya.")
    except Exception as e:
        print(f"\n❌ Error: {e}")
    finally:
        try:
            await bot.close()
        except Exception:
            pass


if __name__ == "__main__":
    asyncio.run(main())