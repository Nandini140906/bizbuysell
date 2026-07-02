import asyncio
import random
from datetime import datetime, timezone
from playwright.async_api import async_playwright
from supabase import create_client
from dotenv import load_dotenv

loadenv()
# ── FILL THESE IN ──────────────────────────────────────────────────
SUPABASE_URL ="https://svlbjmrcdeeiwqojphll.supabase.co
SUPABASE_KEY ="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InN2bGJqbXJjZGVlaXdxb2pwaGxsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzgwNzY1ODQsImV4cCI6MjA5MzY1MjU4NH0.bbX4Ga8Z0Sw_lHKccvX7ji5F3DOgFFrHwVeOKDBx7qo"
BBD_WSS = "wss://brd-customer-hl_dd677101-zone-acq_scraping_browser:qy1yx8hv7yqt@brd.superproxy.io:9222"
BUYER_ID = "48ebf1aa-8c1c-45c5-95d0-3e5bcc6f863c"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def fetch_listings():
    res = supabase.table("biz_listings") \
        .select("id, title, url, asking_price, industry") \
        .eq("inquiry_status", "not_sent") \
        .eq("buyer_id", BUYER_ID) \
        .neq("url", "N/A") \
        .limit(3) \
        .execute()
    return res.data


def fetch_buyer():
    res = supabase.table("buyers") \
        .select("buyer_name, new_gmail_email, phone_number, direct_phone, bizbuysell_account, bizbuysell_password") \
        .eq("id", BUYER_ID) \
        .single() \
        .execute()
    return res.data


def update_status(listing_id, status):
    payload = {"inquiry_status": status}
    if status == "sent":
        payload["inquiry_sent_at"] = datetime.now(timezone.utc).isoformat()
    supabase.table("biz_listings").update(payload).eq("id", listing_id).execute()
    print(f"  Status → {status}")


def build_message(listing, buyer):
    openers = [
        "I came across your listing and wanted to reach out directly.",
        "Your listing caught my attention and I would love to learn more.",
        "I have been actively looking for acquisitions in this space.",
    ]
    opener = random.choice(openers)
    price = listing.get("asking_price") or "your price range"
    industry = listing.get("industry") or "this"
    name = buyer.get("buyer_name", "")
    return f"{opener} We are looking at businesses around {price} in the {industry} industry. Would love to connect at your convenience. Best, {name}"


async def delay(min_ms, max_ms):
    ms = random.randint(min_ms, max_ms)
    await asyncio.sleep(ms / 1000)


async def fill_field(page, selectors, value):
    if not value:
        return
    for sel in selectors:
        try:
            el = await page.query_selector(sel)
            if el:
                await el.click()
                await delay(200, 400)
                await el.fill(value)
                await delay(150, 300)
                return
        except Exception:
            continue
    print(f"  Field not found for selectors: {selectors[0]}")


async def human_mouse(page):
    for _ in range(3):
        x = random.randint(200, 800)
        y = random.randint(100, 500)
        await page.mouse.move(x, y, steps=5)
        await delay(80, 150)


async def login(context, email, password):
    print("Logging into BizBuySell...")
    page = await context.new_page()
    try:
        await page.goto("https://www.bizbuysell.com/user/login/",
                        wait_until="domcontentloaded", timeout=60000)
        print("  Login page loaded.")

        await page.fill('input[name="email"]', email)
        await delay(300, 600)
        await page.fill('input[name="password"]', password)
        await delay(300, 600)
        await page.click('button[type="submit"]')
        await page.wait_for_navigation(timeout=30000)
        print(f"  Logged in. URL: {page.url}")
    except Exception as e:
        print(f"  Login error: {str(e)[:200]}")
    finally:
        await page.close()


async def submit_form(context, listing, buyer):
    page = await context.new_page()
    try:
        print(f"  Opening: {listing['url']}")
        await page.goto(listing["url"], wait_until="domcontentloaded", timeout=60000)
        print("  Page loaded.")
        await delay(1500, 2500)

        # Scroll
        await page.evaluate("window.scrollBy({ top: 400, behavior: 'smooth' })")
        await delay(1000, 1500)

        # Click contact button
        contact_btn = await page.query_selector(
            'button:has-text("Contact Seller"), a:has-text("Contact Seller"), '
            'button:has-text("Contact"), a:has-text("Contact")'
        )
        if not contact_btn:
            raise Exception("Contact button not found")
        await contact_btn.click()
        print("  Clicked contact button.")
        await delay(1000, 1800)

        # Fill form
        phone = buyer.get("phone_number") or buyer.get("direct_phone") or ""
        email = buyer.get("new_gmail_email") or buyer.get("bizbuysell_account") or ""
        message = build_message(listing, buyer)

        await fill_field(page,
            ['input[name="name"]', '#contact-name', 'input[placeholder*="name" i]'],
            buyer.get("buyer_name", ""))
        print("  Filled name.")

        await fill_field(page,
            ['input[name="email"]', '#contact-email', 'input[type="email"]'],
            email)
        print("  Filled email.")

        await fill_field(page,
            ['input[name="phone"]', '#contact-phone', 'input[placeholder*="phone" i]'],
            phone)
        print("  Filled phone.")

        await fill_field(page,
            ['textarea[name="message"]', '#contact-message', 'textarea'],
            message)
        print("  Filled message.")

        # Human mouse
        await human_mouse(page)

        # Submit
        submit_btn = await page.query_selector('button[type="submit"]')
        if not submit_btn:
            raise Exception("Submit button not found")
        await submit_btn.click()
        print("  Clicked submit.")
        await delay(2000, 3000)

        update_status(listing["id"], "sent")
        print("  ✓ Submitted successfully.")

    except Exception as e:
        print(f"  ✗ Error: {str(e)[:200]}")
        update_status(listing["id"], "failed")
    finally:
        await page.close()


async def main():
    if "PASTE_" in SUPABASE_URL:
        print("Fill in SUPABASE_URL and SUPABASE_KEY at the top of this file first.")
        return

    print("Fetching listings and buyer...")
    listings = fetch_listings()
    buyer = fetch_buyer()

    if not listings:
        print("No pending listings found.")
        return

    print(f"Found {len(listings)} listings")
    print(f"Buyer: {buyer['buyer_name']} ({buyer['bizbuysell_account']})")

    print("\nConnecting to Bright Data Scraping Browser...")
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(BBD_WSS)
        context = await browser.new_context()
        print("Connected.")

        await login(context, buyer["bizbuysell_account"], buyer["bizbuysell_password"])

        for i, listing in enumerate(listings):
            print(f"\n[{i+1}/{len(listings)}] {listing['title']}")
            await submit_form(context, listing, buyer)

            if i < len(listings) - 1:
                wait_min = 3 + random.random() * 2
                print(f"\n  Waiting {wait_min:.1f} min before next...")
                await asyncio.sleep(wait_min * 60)

        await browser.close()
        print("\nAll done.")


if __name__ == "__main__":
    asyncio.run(main())