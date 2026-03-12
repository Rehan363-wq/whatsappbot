"""
SDMA Solar - SENDER BOT
Sirf messages bhejta hai Excel/list se
"""
import asyncio
import json
from pathlib import Path
from whatsapp_bot import WhatsAppWebBot

# ============================================
# SETTINGS
# ============================================
IMAGE_PATH = None  # r"C:\Users\LENOVO\Desktop\solar.jpg"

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

# Sent numbers track karo
SENT_FILE = Path("sent_numbers.json")

def load_sent():
    try:
        if SENT_FILE.exists():
            return set(json.loads(SENT_FILE.read_text()))
    except Exception:
        pass
    return set()

def save_sent(sent: set):
    SENT_FILE.write_text(json.dumps(list(sent)))


async def main():
    print("""
╔═══════════════════════════════════════════╗
║   🌞 SDMA Solar - SENDER BOT             ║
║   Bulk messages bhejne ke liye           ║
╚═══════════════════════════════════════════╝
    """)

    print("Kya bhejana hai?\n")
    print("  1. Excel file se (bulk)")
    print("  2. Manual numbers dalo")
    choice = input("\nOption (1/2): ").strip()

    phones = []

    if choice == "1":
        import pandas as pd
        excel = input("Excel file path (default: contacts.xlsx): ").strip() or "contacts.xlsx"
        try:
            df = pd.read_excel(excel)
            col = input(f"Phone column name (columns: {list(df.columns)}): ").strip()
            phones = [str(r).strip() for r in df[col].dropna()]
            print(f"✅ {len(phones)} numbers mile!")
        except Exception as e:
            print(f"❌ Excel error: {e}")
            return

    elif choice == "2":
        print("Numbers dalo (ek line mein ek, khali line pe Enter do khatam karne ke liye):")
        while True:
            n = input().strip()
            if not n:
                break
            phones.append(n)

    if not phones:
        print("❌ Koi number nahi mila!")
        return

    delay = float(input(f"\nMessages ke beech delay seconds (default 10): ").strip() or "10")

    already_sent = load_sent()
    pending = [p for p in phones if p not in already_sent]
    print(f"\n📊 Total: {len(phones)} | Already sent: {len(already_sent)} | Pending: {len(pending)}")

    if not pending:
        print("✅ Sab ko message bheja ja chuka hai!")
        return

    confirm = input(f"\n{len(pending)} numbers ko message bhejna hai? (yes/no): ")
    if confirm.lower() != "yes":
        return

    bot = WhatsAppWebBot()
    await bot.start()

    sent_count = 0
    failed_count = 0

    for i, phone in enumerate(pending):
        print(f"[{i+1}/{len(pending)}] 📤 {phone}...", end=" ", flush=True)
        
        success = await bot.send_message_with_image(
            phone=phone,
            message=TEST_MESSAGE,
            image_path=IMAGE_PATH
        )

        if success:
            sent_count += 1
            already_sent.add(phone)
            save_sent(already_sent)
            print("✅")
        else:
            failed_count += 1
            print("❌")

        await asyncio.sleep(delay)

    print(f"\n🎉 Done! Sent: {sent_count} | Failed: {failed_count}")
    input("\nEnter dabao band karne ke liye...")
    await bot.close()


if __name__ == "__main__":
    asyncio.run(main())