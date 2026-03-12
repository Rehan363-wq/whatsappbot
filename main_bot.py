"""
SDMA Solar WhatsApp Bot - FAST + BETTER AI
"""
import asyncio, json, re, subprocess
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright
from ai_responder import handle_incoming_message

DELAY_SEND    = 12   # seconds between sends
MONITOR_EVERY = 8    # seconds between monitor checks (was 20)

IMAGE_PATH = r"C:\Users\LENOVO\Downloads\whatbot\solar-banner.jpeg"
# IMAGE_PATH = None

MSG = """Namaste ji! 🙏

Main Sahil hun, *SDMA Solar* ki taraf se aap se baat kar raha hun.

☀️ Hum *8+ saalon* se Sikar mein solar panels install kar rahe hain!

✅ 5 saal FREE service & maintenance
✅ Bijli bill mein *70-80% tak ki bachat*
✅ PM Surya Ghar Yojana subsidy available

Kya aap apna bijli ka bill kam karna chahte hain? 💡
Reply karein — FREE quote milega! 🎁"""

SENT_F    = Path("sent_numbers.json")
REPLIED_F = Path("replied_messages.json")

def norm(p):
    d = ''.join(c for c in str(p) if c.isdigit())
    if len(d)==10: d="91"+d
    return d

def load_sent():
    try: return set(json.loads(SENT_F.read_text())) if SENT_F.exists() else set()
    except: return set()

def save_sent(s): SENT_F.write_text(json.dumps(list(s)))

def load_replied():
    try: return json.loads(REPLIED_F.read_text()) if REPLIED_F.exists() else {}
    except: return {}

def save_replied(d): REPLIED_F.write_text(json.dumps(d))

def copy_image_to_clipboard(image_path: str) -> bool:
    try:
        ps = f"""
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$img = [System.Drawing.Image]::FromFile('{image_path}')
[System.Windows.Forms.Clipboard]::SetImage($img)
$img.Dispose()
Write-Output "OK"
"""
        r = subprocess.run(["powershell", "-Command", ps], capture_output=True, text=True, timeout=10)
        return "OK" in r.stdout
    except: return False

async def make_browser():
    pw = await async_playwright().start()
    ctx = await pw.chromium.launch_persistent_context(
        "./whatsapp_session", headless=False,
        args=["--no-sandbox"], viewport={"width":1280,"height":800}
    )
    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    return pw, ctx, page

async def wait_login(page):
    print("📱 WhatsApp Web khul raha hai...")
    await page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
    for i in range(120):
        if await page.query_selector("div[aria-label='Chat list']"):
            print("✅ Login!\n"); return
        await asyncio.sleep(1)

async def open_chat(page, phone_norm):
    url = f"https://web.whatsapp.com/send?phone={phone_norm}&app_absent=0"
    await page.goto(url, wait_until="domcontentloaded")
    for i in range(12):
        count = await page.evaluate("() => document.querySelectorAll('div[data-id]').length")
        if count > 0: break
        await asyncio.sleep(1)
    await asyncio.sleep(1)  # was 2

async def get_input_box(page):
    for _ in range(12):  # was 15
        for sel in [
            'div[data-testid="conversation-compose-box-input"]',
            'div[contenteditable="true"][data-tab="10"]',
            'div[contenteditable="true"][data-tab="1"]',
            'div[contenteditable="true"]',
        ]:
            el = page.locator(sel).first
            if await el.count() > 0 and await el.is_visible():
                return el
        await asyncio.sleep(1)
    return None

async def type_and_send(page, message):
    box = await get_input_box(page)
    if not box: return False
    await box.click()
    await asyncio.sleep(0.3)
    for i, line in enumerate(message.split('\n')):
        await box.type(line, delay=8)
        if i < len(message.split('\n'))-1:
            await box.press("Shift+Enter")
    await asyncio.sleep(0.2)
    await box.press("Enter")
    await asyncio.sleep(2)  # was 3
    return True

async def send_image_clipboard(page, image_path, caption):
    try:
        if not copy_image_to_clipboard(image_path):
            return False
        box = await get_input_box(page)
        if not box: return False
        await box.click()
        await asyncio.sleep(0.3)
        await page.keyboard.press("Control+v")
        await asyncio.sleep(2)
        preview = await page.query_selector('div[data-testid="media-caption-input"]')
        if preview:
            await preview.click()
            await asyncio.sleep(0.2)
        for i, line in enumerate(caption.split('\n')):
            await page.keyboard.type(line, delay=8)
            if i < len(caption.split('\n'))-1:
                await page.keyboard.press("Shift+Enter")
        await asyncio.sleep(0.2)
        await page.keyboard.press("Enter")
        await asyncio.sleep(3)
        return True
    except:
        try: await page.keyboard.press("Escape")
        except: pass
        return False

async def send_msg(page, phone_norm, message, image_path=None):
    await open_chat(page, phone_norm)
    if image_path and Path(image_path).exists():
        print(f"\n   📎 Image...", end=" ", flush=True)
        if await send_image_clipboard(page, image_path, message):
            print("🖼️ ✅"); return True
        print("⚠️ text only...", end=" ")
    return await type_and_send(page, message)

async def get_last_incoming(page, phone_norm):
    await open_chat(page, phone_norm)
    return await page.evaluate("""
        () => {
            const msgs = document.querySelectorAll('div[data-id]');
            let last = null;
            msgs.forEach(el => {
                const id = el.getAttribute('data-id') || '';
                if (id.startsWith('false')) {
                    const spans = el.querySelectorAll('span.selectable-text');
                    let text = '';
                    spans.forEach(s => { const t = s.innerText.trim(); if (t) text = t; });
                    if (!text) {
                        const lines = el.innerText.trim().split('\\n').filter(l => l.trim().length > 1);
                        text = lines.filter(l => !l.match(/^\\d{1,2}:\\d{2}/)).join(' ');
                    }
                    if (text) last = { text: text.substring(0, 300), id: id };
                }
            });
            return last;
        }
    """)

async def home(page):
    try:
        await page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
        await asyncio.sleep(1)  # was 2
    except: pass

async def main():
    print("""
╔══════════════════════════════════════════════════════╗
║      🌞 SDMA Solar WhatsApp Bot                     ║
╚══════════════════════════════════════════════════════╝""")

    if IMAGE_PATH and Path(IMAGE_PATH).exists():
        print(f"  📷 Image: {Path(IMAGE_PATH).name} ✅")
    elif IMAGE_PATH:
        print(f"  ⚠️  Image nahi mili: {IMAGE_PATH}")
    else:
        print(f"  📝 Text only mode")

    print("\nNumbers:\n  1. Excel\n  2. Manual (comma se)")
    ch = input("Option: ").strip()
    phones = []

    if ch == "1":
        import pandas as pd
        xl = input("Excel path (default: contacts.xlsx): ").strip() or "contacts.xlsx"
        try:
            df = pd.read_excel(xl)
            print("Columns:", list(df.columns))
            col = input("Phone column: ").strip()
            phones = [str(r).strip() for r in df[col].dropna()]
            print(f"✅ {len(phones)} numbers!")
        except Exception as e:
            print(f"❌ {e}"); return
    else:
        raw = input("Numbers (comma se): ").strip()
        phones = [p.strip() for p in raw.split(",") if p.strip()]

    if not phones: print("❌ Koi number nahi!"); return

    sent = load_sent()
    pending = [p for p in phones if norm(p) not in sent]
    print(f"\n📊 Total:{len(phones)} | Sent:{len(sent)} | Pending:{len(pending)}")

    if not pending:
        ans = input("Sab bheja ja chuka. Dobara bhejein? (y/n): ").strip()
        if ans == 'y':
            sent = set(); pending = phones; save_sent(sent)

    if input("Shuru karein? (yes/no): ").strip().lower() != "yes": return

    pw, ctx, page = await make_browser()
    await wait_login(page)
    replied = load_replied()

    if pending:
        print(f"\n{'━'*50}\n  📤 SENDING: {len(pending)} numbers\n{'━'*50}")
        ok = fail = 0
        for i, ph in enumerate(pending):
            n = norm(ph)
            print(f"  [{i+1}/{len(pending)}] {ph}...", end=" ", flush=True)
            if await send_msg(page, n, MSG, IMAGE_PATH):
                print("✅"); sent.add(n); save_sent(sent); ok+=1
            else:
                print("❌"); fail+=1
            await home(page)
            if i < len(pending)-1:
                print(f"    ⏳ {DELAY_SEND}s..."); await asyncio.sleep(DELAY_SEND)
        print(f"\n  🎉 ✅{ok} | ❌{fail}\n")

    print(f"{'━'*50}\n  👁️  MONITOR ACTIVE - har {MONITOR_EVERY}s check | Ctrl+C band karo\n{'━'*50}\n")

    itr = 0
    while True:
        try:
            itr += 1
            all_sent = load_sent()
            if not all_sent:
                await asyncio.sleep(5); continue

            print(f"[{datetime.now().strftime('%H:%M:%S')}] #{itr} | {len(all_sent)} contacts...", end=" ", flush=True)

            replied_count = 0
            for n in list(all_sent):
                try:
                    result = await get_last_incoming(page, n)
                    if not result:
                        await home(page); continue

                    txt = result['text'].strip()
                    uid = result['id']

                    if replied.get(n) == uid:
                        await home(page); continue

                    # NAYA REPLY!
                    replied_count += 1
                    print(f"\n\n  📩 +{n}: \"{txt[:80]}\"")
                    ai = handle_incoming_message("+"+n, txt)
                    print(f"  🤖 \"{ai[:120]}\"")

                    if await send_msg(page, n, ai, image_path=None):
                        print(f"  ✅ Sent!\n")
                        replied[n] = uid; save_replied(replied)
                    else:
                        print(f"  ❌ Fail\n")

                    await home(page); await asyncio.sleep(1)

                except (KeyboardInterrupt, asyncio.CancelledError): raise
                except Exception as e:
                    print(f"\n   ⚠️ {n[-4:]}: {str(e)[:50]}"); await home(page)

            if replied_count == 0:
                print("💤")

        except (KeyboardInterrupt, asyncio.CancelledError):
            print("\n🛑 Band ho raha hai..."); break
        except Exception as e:
            print(f"\n  ⚠️ {e}"); await asyncio.sleep(3)

        try:
            await asyncio.sleep(MONITOR_EVERY)
        except (asyncio.CancelledError, KeyboardInterrupt):
            break

    try: await ctx.close(); await pw.stop()
    except: pass
    print("👋 Done!")

if __name__ == "__main__":
    asyncio.run(main())