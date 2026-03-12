"""
WhatsApp Web Automation
- Apne khud ke number se message bhejo
- Image attach kar sako
- 1 lakh contacts ko bulk message
- AI se auto-reply
- Playwright use karta hai (Chrome browser)
"""

import asyncio
import pandas as pd
import os
import time
import json
import re
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

import config
from lead_manager import (
    Session, Contact, save_message,
    get_conversation_history, save_lead,
    mark_opted_out, Base, engine
)
from ai_responder import generate_ai_reply

Base.metadata.create_all(engine)

# ============================================
# WHATSAPP WEB AUTOMATION CLASS
# ============================================

class WhatsAppWebBot:
    def __init__(self):
        self.browser = None
        self.page = None
        self.playwright = None
        self.is_logged_in = False

    async def start(self):
        """Browser kholo aur WhatsApp Web login karo"""
        print("\n🌐 Browser shuru ho raha hai...")

        self.playwright = await async_playwright().start()

        # User data save karo taaki baar baar QR scan na karna pade
        user_data_dir = Path("./whatsapp_session")
        user_data_dir.mkdir(exist_ok=True)

        self.browser = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=False,          # Browser dikhega taaki QR scan kar sako
            args=["--no-sandbox", "--disable-dev-shm-usage"],
            viewport={"width": 1280, "height": 800}
        )

        self.page = self.browser.pages[0] if self.browser.pages else await self.browser.new_page()
        await self.page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")

        print("\n📱 WhatsApp Web khul gaya!")
        print("   ➡️  Agar QR code dikhe to apne phone se scan karo")
        print("   ➡️  Pehli baar hi scan karna hoga, baad mein auto-login hoga\n")

        # Login hone ka wait karo (max 60 seconds)
        await self._wait_for_login()

    async def _wait_for_login(self):
        """QR scan hone ka wait karo"""
        print("⏳ Login hone ka wait kar raha hoon...")
        print("   (Scan ho gaya hai to 15-20 second mein automatically aage badhega)\n")

        login_selectors = [
            'div[data-testid="chat-list"]',
            'div[data-testid="chatlist-header"]',
            '#side',
            'div[aria-label="Chat list"]',
            'div[aria-label="Chats"]',
            'button[aria-label="New chat"]',
            'div[role="navigation"]',
        ]

        for i in range(120):  # 2 minutes
            try:
                for selector in login_selectors:
                    try:
                        el = await self.page.query_selector(selector)
                        if el:
                            await asyncio.sleep(2)
                            self.is_logged_in = True
                            print("✅ WhatsApp Web mein login ho gaye!\n")
                            return
                    except Exception:
                        continue

                if i % 20 == 0 and i > 0:
                    print(f"   {i} seconds ho gaye... wait kar raha hoon")

            except Exception:
                pass

            await asyncio.sleep(1)

        # Fallback - assume logged in aur try karo
        print("⚠️  Manual check: Logged in maanke chal raha hoon...\n")
        self.is_logged_in = True

    async def send_message_with_image(
        self,
        phone: str,
        message: str,
        image_path: str = None
    ) -> bool:
        """Ek number ko message + optional image bhejo"""
        try:
            # Phone number - sirf digits, 91 prefix
            clean_phone = re.sub(r"\D", "", phone)
            if len(clean_phone) == 10:
                clean_phone = "91" + clean_phone

            chat_url = f"https://web.whatsapp.com/send?phone={clean_phone}&text&app_absent=0"
            print(f"   URL: {chat_url}")
            await self.page.goto(chat_url, wait_until="domcontentloaded")
            await asyncio.sleep(5)

            # Multiple selectors try karo
            input_selectors = [
                'div[data-testid="conversation-compose-box-input"]',
                'div[contenteditable="true"][data-tab="10"]',
                'div[contenteditable="true"][data-tab="1"]',
                'footer div[contenteditable="true"]',
                'div[role="textbox"]',
                'div[contenteditable="true"]',
            ]

            input_box = None
            for selector in input_selectors:
                try:
                    await self.page.wait_for_selector(selector, timeout=6000)
                    loc = self.page.locator(selector).first
                    if await loc.count() > 0:
                        input_box = loc
                        print(f"   ✓ Input box mila")
                        break
                except PlaywrightTimeout:
                    continue

            if not input_box:
                print(f"   ⚠️  {phone} - Input box nahi mila")
                return False

            await asyncio.sleep(1)

            if image_path and os.path.exists(image_path):
                success = await self._send_image_with_caption(image_path, message)
            else:
                success = await self._send_text_message_v2(input_box, message)

            if success:
                await asyncio.sleep(2)
            return success

        except Exception as e:
            print(f"   ❌ Error ({phone}): {str(e)[:100]}")
            return False

    async def _send_text_message(self, message: str) -> bool:
        """Legacy - direct selector se"""
        try:
            input_box = self.page.locator('div[data-testid="conversation-compose-box-input"]').first
            await input_box.click()
            lines = message.split("\n")
            for i, line in enumerate(lines):
                await input_box.type(line, delay=20)
                if i < len(lines) - 1:
                    await self.page.keyboard.press("Shift+Enter")
            await self.page.keyboard.press("Enter")
            return True
        except Exception as e:
            print(f"   Text send error: {e}")
            return False

    async def _send_text_message_v2(self, input_box, message: str) -> bool:
        """Input box locator ke saath message bhejo"""
        try:
            await input_box.click()
            await asyncio.sleep(0.5)
            lines = message.split("\n")
            for i, line in enumerate(lines):
                await input_box.type(line, delay=20)
                if i < len(lines) - 1:
                    await self.page.keyboard.press("Shift+Enter")
            await asyncio.sleep(0.3)
            await self.page.keyboard.press("Enter")
            return True
        except Exception as e:
            print(f"   Text send error: {e}")
            return False

    async def _send_image_with_caption(self, image_path: str, caption: str) -> bool:
        """Image aur caption ke saath bhejo"""
        try:
            # Attachment button dhundo
            attach_btn = self.page.locator('div[data-testid="attach-menu-plus"]')
            await attach_btn.click()
            await asyncio.sleep(0.5)

            # File input dhundo aur image upload karo
            file_input = self.page.locator('input[accept="image/*,video/mp4,video/3gpp,video/quicktime"]')
            if not await file_input.count():
                # Alternative selector try karo
                file_input = self.page.locator('input[type="file"]').first

            await file_input.set_input_files(image_path)
            await asyncio.sleep(2)

            # Caption box mein likho
            caption_box = self.page.locator('div[data-testid="media-caption-input"]')
            if await caption_box.count():
                await caption_box.click()
                await caption_box.type(caption)

            # Send button
            send_btn = self.page.locator('div[data-testid="send-media-button"]')
            await send_btn.click()
            await asyncio.sleep(2)
            return True

        except Exception as e:
            print(f"   Image send error: {e}")
            # Fallback: Sirf text bhejo
            return await self._send_text_message(caption)

    async def get_last_message(self, phone: str) -> str | None:
        """Kisi number ka last received message lo"""
        try:
            clean_phone = phone.replace("+", "").replace(" ", "")
            await self.page.goto(
                f"https://web.whatsapp.com/send?phone={clean_phone}",
                wait_until="domcontentloaded"
            )
            await asyncio.sleep(3)

            # Last incoming message
            messages = await self.page.query_selector_all(
                'div.message-in span.selectable-text'
            )

            if messages:
                last = messages[-1]
                text = await last.inner_text()
                return text.strip()

        except Exception:
            pass
        return None

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()


# ============================================
# BULK CAMPAIGN - 1 LAKH CONTACTS
# ============================================

async def run_bulk_campaign(
    excel_file: str = "contacts.xlsx",
    message_text: str = None,
    image_path: str = None,
    delay_between_messages: float = 8.0,  # Seconds (WhatsApp ban se bachne ke liye)
    start_from: int = 0
):
    """
    Excel se saare contacts ko message bhejo
    """
    # Excel padho
    print(f"\n📊 Excel file padh raha hoon: {excel_file}")
    df = pd.read_excel(excel_file)
    total = len(df)
    print(f"   {total:,} contacts mile!\n")

    # Default message
    if not message_text:
        message_text = config.INITIAL_MESSAGE_TEMPLATE

    # Bot shuru karo
    bot = WhatsAppWebBot()
    await bot.start()

    sent = 0
    failed = 0
    skipped = 0

    print(f"🚀 Bulk campaign shuru ho rahi hai!")
    print(f"   Total: {total:,} contacts")
    print(f"   Image: {image_path or 'Koi nahi'}")
    print(f"   Delay: {delay_between_messages}s between messages")
    if start_from > 0:
        print(f"   Starting from row: {start_from}")
    print()

    for idx, row in df.iterrows():
        if idx < start_from:
            continue

        phone = str(row.get(config.PHONE_COLUMN, "")).strip()
        name  = str(row.get(config.NAME_COLUMN, "Friend")).strip()

        if not phone or phone == "nan":
            skipped += 1
            continue

        # Phone format karo
        clean_phone = _format_phone(phone)
        if not clean_phone:
            skipped += 1
            continue

        # Personalized message
        msg = message_text.format(name=name)

        print(f"[{idx+1}/{total}] 📤 Sending to {name} ({clean_phone})...", end=" ")

        success = await bot.send_message_with_image(clean_phone, msg, image_path)

        if success:
            sent += 1
            _save_sent_status(clean_phone, name)
            print(f"✅ Sent!")
        else:
            failed += 1
            print(f"❌ Failed")

        # Progress every 50 messages
        if (idx + 1) % 50 == 0:
            print(f"\n📊 Progress: {sent} sent | {failed} failed | {skipped} skipped\n")
            # Progress file save karo
            _save_progress(idx + 1)

        # Delay (WhatsApp spam detection se bachne ke liye)
        await asyncio.sleep(delay_between_messages)

    print(f"\n🎉 Campaign Complete!")
    print(f"   ✅ Sent:    {sent:,}")
    print(f"   ❌ Failed:  {failed:,}")
    print(f"   ⏭️  Skipped: {skipped:,}")

    await bot.close()


# ============================================
# AI AUTO-REPLY MONITOR
# ============================================

async def start_reply_monitor(check_interval: int = 30):
    """
    Continuously replies check karo aur AI se jawab do.
    Ye ek alag terminal mein chalao.
    """
    from webhook_handler import app
    import threading

    # Flask server background mein chalao
    flask_thread = threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=5000, debug=False),
        daemon=True
    )
    flask_thread.start()
    print("🌐 Webhook server chalu hai: http://localhost:5000")
    print("📱 WhatsApp webhook URL Meta console mein add karo")
    print("   (ya ngrok use karo: ngrok http 5000)\n")

    # Keep running
    while True:
        await asyncio.sleep(check_interval)


# ============================================
# HELPER FUNCTIONS
# ============================================

def _format_phone(phone: str) -> str | None:
    """Phone number +91XXXXXXXXXX format mein"""
    digits = re.sub(r'\D', '', str(phone))
    if len(digits) < 10:
        return None
    if len(digits) == 10:
        digits = "91" + digits
    elif digits.startswith("0"):
        digits = "91" + digits[1:]
    return "+" + digits


def _save_sent_status(phone: str, name: str):
    """Database mein sent mark karo"""
    session = Session()
    try:
        contact = session.query(Contact).filter_by(phone=phone).first()
        if not contact:
            contact = Contact(phone=phone, name=name)
            session.add(contact)
        contact.message_sent = True
        contact.sent_at = datetime.now()
        contact.status = "sent"
        session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()


def _save_progress(last_index: int):
    """Progress save karo taaki resume kar sako"""
    with open("progress.json", "w") as f:
        json.dump({"last_index": last_index, "time": str(datetime.now())}, f)


def _load_progress() -> int:
    """Last progress load karo"""
    try:
        with open("progress.json") as f:
            data = json.load(f)
            return data.get("last_index", 0)
    except Exception:
        return 0


# ============================================
# MAIN CLI
# ============================================

async def main():
    print("""
╔══════════════════════════════════════════════════════════╗
║     WhatsApp Web Automation - Apne Number Se!           ║
║     Bulk Message + Image + AI Auto-Reply                ║
╚══════════════════════════════════════════════════════════╝
    """)

    print("Kya karna hai?\n")
    print("  1. Bulk Campaign shuru karo (Excel → WhatsApp)")
    print("  2. AI Auto-Reply monitor shuru karo")
    print("  3. Test: Ek number ko message bhejo\n")

    choice = input("Option chunein (1/2/3): ").strip()

    if choice == "1":
        excel = input("Excel file path (default: contacts.xlsx): ").strip() or "contacts.xlsx"

        print("\nMessage likhein (Enter twice karo finish karne ke liye):")
        lines = []
        while True:
            line = input()
            if line == "" and lines and lines[-1] == "":
                break
            lines.append(line)
        message = "\n".join(lines[:-1]) if lines else config.INITIAL_MESSAGE_TEMPLATE

        image = input("\nImage path (khali chodo agar nahi chahiye): ").strip() or None
        if image and not os.path.exists(image):
            print(f"⚠️  Image nahi mili: {image}")
            image = None

        delay = float(input("Messages ke beech delay (seconds, default 8): ").strip() or "8")

        # Resume option
        last = _load_progress()
        start_from = 0
        if last > 0:
            resume = input(f"\n⏩ Pichli baar {last} tak gaya tha. Wahan se continue karein? (y/n): ")
            if resume.lower() == 'y':
                start_from = last

        await run_bulk_campaign(excel, message, image, delay, start_from)

    elif choice == "2":
        await start_reply_monitor()

    elif choice == "3":
        phone  = input("Phone number (+91XXXXXXXXXX): ").strip()
        msg    = input("Message: ").strip()
        image  = input("Image path (khali chodo agar nahi): ").strip() or None

        bot = WhatsAppWebBot()
        await bot.start()
        success = await bot.send_message_with_image(phone, msg, image)
        print(f"\n{'✅ Message bhej diya!' if success else '❌ Message nahi gaya!'}")
        input("Enter dabao band karne ke liye...")
        await bot.close()


if __name__ == "__main__":
    asyncio.run(main())