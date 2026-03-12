"""
Image test v3 - page navigate problem fix
"""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

IMAGE_PATH = r"C:\Users\LENOVO\Downloads\WhatsApp Image 2026-02-28 at 7.01.31 AM.jpeg"

async def wait_for_input(page, timeout=20):
    for _ in range(timeout):
        for sel in [
            'div[contenteditable="true"][data-tab="10"]',
            'div[data-testid="conversation-compose-box-input"]',
            'div[contenteditable="true"]',
        ]:
            el = page.locator(sel).first
            if await el.count() > 0 and await el.is_visible():
                return el
        await asyncio.sleep(1)
    return None

async def main():
    pw = await async_playwright().start()
    ctx = await pw.chromium.launch_persistent_context(
        "./whatsapp_session", headless=False,
        viewport={"width":1280,"height":800}
    )
    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    await page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
    for i in range(60):
        if await page.query_selector("div[aria-label='Chat list']"):
            print("✅ Login!"); break
        await asyncio.sleep(1)

    phone = "919166726136"
    await page.goto(f"https://web.whatsapp.com/send?phone={phone}&app_absent=0", wait_until="domcontentloaded")
    box = await wait_for_input(page)
    if not box:
        print("❌ Input box nahi mila"); return
    print("✅ Chat khuli")

    # Attach click - page navigate mat hone do
    print("\n[1] Attach click...")
    
    # Page navigate hone se rokne ke liye event listener
    await page.evaluate("""
        () => {
            window._origFetch = window.fetch;
            window.addEventListener('beforeunload', e => e.preventDefault());
        }
    """)
    
    attach = page.locator("button[aria-label='Attach']").first
    await attach.click()
    await asyncio.sleep(1.5)
    print("✅ Clicked, file inputs dhundo...")

    inputs = await page.query_selector_all('input[type="file"]')
    print(f"   {len(inputs)} inputs mile")
    
    if not inputs:
        print("❌ File input nahi mila"); input("Enter..."); return

    # File set - navigate hone se pehle intercept karo
    print("\n[2] File set kar raha hoon (slowly)...")
    
    # Page navigate hone se rokne ke liye
    async def handle_dialog(dialog):
        await dialog.dismiss()
    page.on("dialog", handle_dialog)
    
    await inputs[0].set_input_files(IMAGE_PATH)
    print("   File set ki, 5 second wait...")
    await asyncio.sleep(5)
    
    # URL check
    print(f"   URL: {page.url[:60]}")
    
    # Caption box dhundo
    for attempt in range(10):
        preview = await page.query_selector('div[data-testid="media-caption-input"]')
        if preview:
            print(f"✅ Caption box mila attempt {attempt+1}!")
            await preview.click()
            await page.keyboard.type("Test SDMA Solar ☀️", delay=10)
            ans = input("Send karein? (y/n): ").strip()
            if ans == 'y':
                await page.keyboard.press("Enter")
                await asyncio.sleep(3)
                print("✅ Sent!")
            break
        
        # Dusre possible selectors
        modal_check = await page.evaluate("""
            () => {
                const all = document.querySelectorAll('[data-testid]');
                const found = [];
                all.forEach(e => {
                    const dt = e.getAttribute('data-testid');
                    if(dt) found.push(dt);
                });
                return [...new Set(found)].filter(d => 
                    d.includes('media') || d.includes('send') || d.includes('caption') || d.includes('upload')
                );
            }
        """)
        if modal_check:
            print(f"   Attempt {attempt+1} - media elements: {modal_check}")
        else:
            print(f"   Attempt {attempt+1} - kuch nahi mila, URL: {page.url[:50]}")
        await asyncio.sleep(1)

    input("\nEnter dabao...")
    await ctx.close(); await pw.stop()

asyncio.run(main())