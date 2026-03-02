import json
import time
import random
from playwright.sync_api import sync_playwright

# ================= Config =================
# Browser config file
USER_DATA_DIR = r"C:\Users\***\AppData\Local\Microsoft\Edge\User Data"
OUTPUT_FILE = "bilibili_full_feed_GroupC.jsonl"
TARGET_PROFILE = "Profile 1"
# refresh recommendation button on first page
SWAP_BUTTON_SELECTOR = ".feed-roll-btn button.roll-btn"
# the api returning rcmd video list
TARGET_API_URL = "web-interface/wbi/index/top/feed/rcmd"


# ===========================================

def normalize_data(raw_item, source_type):

    clean_item = {
        "id": raw_item.get("id"),
        "bvid": raw_item.get("bvid"),
        "title": raw_item.get("title"),
        "pic": raw_item.get("pic"),
        "capture_type": source_type,
        "capture_time": time.time()
    }

    if "owner" in raw_item and isinstance(raw_item["owner"], dict):
        clean_item["owner_name"] = raw_item["owner"].get("name")
        clean_item["view_count"] = raw_item.get("stat", {}).get("view")
        clean_item["duration"] = raw_item.get("duration")
        clean_item["pubdate"] = raw_item.get("pubdate")

    else:
        clean_item["owner_name"] = raw_item.get("ownerName") or raw_item.get("author")
        clean_item["view_count"] = raw_item.get("stat", {}).get("view") or raw_item.get("play")
        clean_item["duration"] = raw_item.get("duration")
        clean_item["pubdate"] = raw_item.get("pubdate") or raw_item.get("ctime")

    return clean_item


def save_data(items, source_type="api_refresh"):
    if not items: return

    count = 0
    with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
        for raw_video in items:
            # no video id if is ad.
            if not raw_video.get("bvid"):
                continue

            clean_item = normalize_data(raw_video, source_type)
            f.write(json.dumps(clean_item, ensure_ascii=False) + "\n")
            count += 1
    print(f"Save {count} video information")
    return count


def run():
    with (sync_playwright() as p):
        print("Launching Browser...")
        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False,
            #channel="chrome",
            channel="msedge",
            args=[
                "--disable-blink-features=AutomationControlled",  # for chrome browser, use this to remove automation features
                f"--profile-directory={TARGET_PROFILE}"  # profile(config)
            ]
        )

        print("Launching Browser Succeed")
        page = context.pages[0]
        #if context.pages else context.new_page()
        #page = context.new_page()
        print("New Page")

        # api monitoring
        def handle_api_response(response):
            if TARGET_API_URL in response.url and response.status == 200:
                try:
                    data = response.json()
                    if "data" in data and "item" in data["data"]:
                        pass
                except:
                    pass

        page.on("response", handle_api_response)

        print("Opening Bilibili...")
        page.goto("https://www.bilibili.com/")
        page.wait_for_timeout(5000)  # wait for page rendered

        # Fetch new data
        total_vdo_num = 0
        refresh_time = 0

        # get rcmd until save 500 videos
        while(total_vdo_num <= 500):
            refresh_time += 1
            print(f"\n🔄 Fetching... (for {refresh_time}st/nd/rd/th time)")
            try:
                with page.expect_response(lambda r: TARGET_API_URL in r.url and r.status == 200,
                                          timeout=10000) as response_info:
                    page.click(SWAP_BUTTON_SELECTOR, force=True)

                # process data
                response = response_info.value
                data = response.json()
                if "data" in data and "item" in data["data"]:
                    items = data["data"]["item"]
                    print(f"Fetched  {len(items)} videos")
                    count = save_data(items, source_type="api_refresh")
                    total_vdo_num += count
                    print(f"Got {total_vdo_num}/500 videos.")
            except Exception as e:
                print(f"Error when fetching: {e}")

            page.wait_for_timeout(random.uniform(3, 6) * 1000)

        context.close()


if __name__ == "__main__":
    run()