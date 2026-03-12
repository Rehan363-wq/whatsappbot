"""
WhatsApp Auto-Reply Bot
- Browser khula rehta hai 24/7
- Har 10 second mein new replies check karta hai
- Groq AI se turant jawab deta hai
- Leads automatically save hoti hain
"""

import asyncio
import re
import json
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

from ai_responder import handle_incoming_message

# Jinko reply de chuke hain track karo (same message dobara reply na ho)
replied_messages = set()

# Jinhe bulk message bheja tha unki list (ya khali rakho sab ke liye kaam kare)
MONITORED_PHONES = set()  # Khali = sabke replies check hoga


class WhatsAppAutoReplyBot:

    def __init__(self):
        self.browser = None
        self.page = None
        self.playwright = None

    async def start(self):
        """Browser kholo - wahi session use karo jo pehle se login hai"""
        print("🌐 Browser khul raha hai (pehle wala session load hoga)...")

        self.playwright = await async_playwright().start()

        # Same session folder - dobara QR scan nahi karna
        user_data_dir = Path("./whatsapp_session")
        user_data_dir.mkdir(exist_ok=True)

        self.browser = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=False,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
            viewport={"width": 1280, "height": 800}
        )

        self.page = self.browser.pages[0] if self.browser.pages else await self.browser.new_page()
        await self.page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")

        print("⏳ WhatsApp Web load ho raha hai...")
        await asyncio.sleep(5)
        print("✅ Bot ready! Replies check karna shuru...\n")

    async def get_unread_chats(self):
        """Sabse pehle unread messages wale chats dhundo"""
        try:
            # Unread badge wale chats
            unread_chats = await self.page.query_selector_all(
                'div[data-testid="cell-frame-container"]'
            )

            chats_with_unread = []
            for chat in unread_chats:
                try:
                    # Unread count badge check karo
                    badge = await chat.query_selector('span[data-testid="icon-unread-count"]')
                    if badge:
                        # Phone ya name nikalo
                        name_el = await chat.query_selector('span[data-testid="cell-frame-title"]')
                        if name_el:
                            name = await name_el.inner_text()
                            chats_with_unread.append((chat, name.strip()))
                except Exception:
                    continue

            return chats_with_unread
        except Exception as e:
            print(f"   Chat list error: {e}")
            return []

    async def read_last_message(self):
        """Currently open chat ka last incoming message lo"""
        try:
            # Saare incoming messages lo
            messages = await self.page.query_selector_all(
                'div.message-in'
            )

            if not messages:
                # Alternative selector
                messages = await self.page.query_selector_all(
                    'div[data-testid="msg-container"]'
                )

            if messages:
                last_msg = messages[-1]

                # Message text nikalo
                text_el = await last_msg.query_selector(
                    'span.selectable-text, div[data-testid="msg-text"]'
                )
                if text_el:
                    text = await text_el.inner_text()

                    # Timestamp nikalo (unique ID ke liye)
                    time_el = await last_msg.query_selector(
                        'span[data-testid="msg-meta"]'
                    )
                    time_str = await time_el.inner_text() if time_el else ""

                    return text.strip(), time_str.strip()

        except Exception as e:
            pass
        return None, None

    async def get_current_phone(self):
        """Current open chat ka phone number nikalo"""
        try:
            url = self.page.url
            # URL se phone nikalo
            if "phone=" in url:
                phone = url.split("phone=")[1].split("&")[0]
                return "+" + phone

            # Header se naam lo
            header = await self.page.query_selector(
                'div[data-testid="conversation-header"] span[dir="auto"]'
            )
            if header:
                return await header.inner_text()

        except Exception:
            pass
        return None

    async def send_reply(self, message: str) -> bool:
        """Current chat mein reply bhejo"""
        try:
            input_selectors = [
                'div[data-testid="conversation-compose-box-input"]',
                'div[contenteditable="true"][data-tab="10"]',
                'div[contenteditable="true"][data-tab="1"]',
                'footer div[contenteditable="true"]',
                'div[role="textbox"]',
            ]

            input_box = None
            for selector in input_selectors:
                try:
                    el = self.page.locator(selector).first
                    if await el.count() > 0:
                        input_box = el
                        break
                except Exception:
                    continue

            if not input_box:
                return False

            await input_box.click()
            await asyncio.sleep(0.3)

            lines = message.split('\n')
            for i, line in enumerate(lines):
                await input_box.type(line, delay=15)
                if i < len(lines) - 1:
                    await self.page.keyboard.press("Shift+Enter")

            await asyncio.sleep(0.3)
            await self.page.keyboard.press("Enter")
            await asyncio.sleep(1)
            return True

        except Exception as e:
            print(f"   Reply send error: {e}")
            return False

    async def open_chat_by_clicking(self, chat_element):
        """Chat element pe click karke kholo"""
        try:
            await chat_element.click()
            await asyncio.sleep(2)
            return True
        except Exception:
            return False

    async def monitor_loop(self, check_interval: int = 10):
        """
        Main loop - continuously replies check karo
        """
        print("=" * 55)
        print("  🤖 SDMA Solar Auto-Reply Bot ACTIVE")
        print(f"  ⏱️  Har {check_interval} second mein replies check hoga")
        print("  🛑  Band karne ke liye Ctrl+C dabao")
        print("=" * 55 + "\n")

        # Replied messages track karne ke liye file
        replied_file = Path("replied_messages.json")
        if replied_file.exists():
            try:
                global replied_messages
                replied_messages = set(json.loads(replied_file.read_text()))
                print(f"📂 {len(replied_messages)} pehle ke replied messages load kiye\n")
            except Exception:
                pass

        iteration = 0
        while True:
            try:
                iteration += 1
                now = datetime.now().strftime("%H:%M:%S")
                print(f"[{now}] 🔍 Check #{iteration} - Unread messages dhund raha hoon...")

                # Unread chats dhundo
                unread = await self.get_unread_chats()

                if unread:
                    print(f"   📬 {len(unread)} unread chat(s) mili!")

                    for chat_el, chat_name in unread:
                        # Chat kholo
                        opened = await self.open_chat_by_clicking(chat_el)
                        if not opened:
                            continue

                        await asyncio.sleep(2)

                        # Phone number nikalo
                        phone = await self.get_current_phone()
                        if not phone:
                            phone = chat_name

                        # Last message lo
                        msg_text, msg_time = await self.read_last_message()
                        if not msg_text:
                            continue

                        # Unique ID - dobara reply na ho
                        msg_id = f"{phone}_{msg_text[:30]}_{msg_time}"
                        if msg_id in replied_messages:
                            print(f"   ⏭️  Already replied: {chat_name}")
                            continue

                        print(f"\n   📩 {chat_name} ({phone}): {msg_text[:60]}")

                        # AI se reply lo
                        print(f"   🤖 AI reply generate kar raha hai...")
                        ai_reply = handle_incoming_message(phone, msg_text)
                        print(f"   💬 AI Reply: {ai_reply[:80]}...")

                        # Reply bhejo
                        sent = await self.send_reply(ai_reply)
                        if sent:
                            print(f"   ✅ Reply bhej diya!\n")
                            replied_messages.add(msg_id)
                            # Save karo
                            replied_file.write_text(
                                json.dumps(list(replied_messages)[-500:])  # Last 500 rakho
                            )
                        else:
                            print(f"   ❌ Reply nahi gayi\n")

                        await asyncio.sleep(2)

                else:
                    print(f"   💤 Koi naya reply nahi")

            except KeyboardInterrupt:
                print("\n\n🛑 Bot band ho raha hai...")
                break
            except Exception as e:
                print(f"   ⚠️  Loop error: {str(e)[:80]}")

            await asyncio.sleep(check_interval)

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()


async def main():
    print("""
╔═══════════════════════════════════════════════╗
║   🌞 SDMA Solar - WhatsApp Auto-Reply Bot    ║  
║   Customers ke replies ka AI se jawab dega   ║
╚═══════════════════════════════════════════════╝
    """)

    bot = WhatsAppAutoReplyBot()
    try:
        await bot.start()
        # Har 10 second mein check karega
        await bot.monitor_loop(check_interval=10)
    except KeyboardInterrupt:
        print("\n👋 Bot band kiya.")
    finally:
        await bot.close()


if __name__ == "__main__":
    asyncio.run(main())