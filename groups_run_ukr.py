import json

import requests
import selenium
from selenium import webdriver
from selenium.common import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
import yaml
import time
import random
import os
import db_init
import sys
import os
import glob


def base_path():
    if hasattr(sys, '_MEIPASS'):
        # Running inside PyInstaller onefile EXE
        return os.path.dirname(sys.executable)
    else:
        # Running normally from .py
        return os.path.dirname(os.path.abspath(__file__))

APP_DIR = base_path()

# Folder containing the images
IMAGES_FOLDER = os.path.join(APP_DIR, "Image")
TEXT_FILE = os.path.join(APP_DIR, "повідомлення.txt")



# Get all image files (you can adjust extensions as needed)
image_files = glob.glob(os.path.join(IMAGES_FOLDER, "*.*"))  # matches all files
image_files = [f for f in image_files if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp"))]

if not image_files:
    most_recent_image = None
else:
    most_recent_image = max(image_files, key=os.path.getmtime)
    most_recent_image = os.path.abspath(most_recent_image)


# --- Load message from a file ---
def load_message(file_path=TEXT_FILE):
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()

def login(key, auto=None):
    options = Options()

    user_data_dir = os.path.join(os.getcwd(), f"Facebookprofile/{key}")
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options.add_argument("--profile-directory=Default")
    options.add_argument("--start-maximized")
    options.add_argument("--log-level=3")
    options.add_argument("--silent")
    options.add_argument("--disable-logging")

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)

    driver.get("https://facebook.com")
    time.sleep(3)

    auto_log = False
    buttons = driver.find_elements(By.CSS_SELECTOR, "button[name='login']")

    if auto:  # automatic check
        auto_log = False if buttons else True
    else:  # manual login
        while buttons:
            input("Натисніть Enter після входу в систему...")
            time.sleep(3)
            buttons = driver.find_elements(By.CSS_SELECTOR, "button[name='login']")
        auto_log = True

    return auto_log, driver


def base_fb_url(url, up_to):
    """
    Returns the part of the Facebook post URL up to the first '&' (or full URL if no '&').
    """
    up_to = str(up_to)
    if not url:
        return None
    return url.split(up_to)[0].rstrip('/')  # remove trailing slash just in case

def smart_collect_new_posts(driver, account_key, group_id, max_stagnant=4, scroll_pause=(0.4,1.3)):
    """
    Scrolls down and collects NEW post URLs for (account_key, group_id).
    Stops immediately when it encounters the last saved post URL from DB.

    Returns: list of new post URLs (newest-first as seen on page order)
    """
    # 1) Load marker and existing set from DB once
    last_saved = db_init.get_last_post_url(account_key, group_id)  # returns None or a URL
    existing_in_db = set(db_init.get_post_urls(account_key, group_id))  # existing posts already saved
    # We will collect only URLs not in existing_in_db (true new)
    collected_set = set()      # for de-dup
    collected_list = []        # to preserve discovery order

    # optional: go to the group's posted content page (caller can already navigate)
    # driver.get(f"https://www.facebook.com/groups/{group_id}/my_posted_content")
    # time.sleep(3)

    driver.get(f"https://www.facebook.com/groups/{group_id}/my_posted_content")
    time.sleep(3)


    stagnant_count = 0
    last_height = driver.execute_script("return document.body.scrollHeight")

    while True:
        # human-like small scroll
        step = random.randint(200, 600)
        driver.execute_script(f"window.scrollBy(0, {step});")
        time.sleep(random.uniform(scroll_pause[0], scroll_pause[1]))

        # collect visible "View in group" hrefs
        elems = driver.find_elements(By.XPATH, '//a[.//span[contains(text(), "Переглянути в групі")]]')

        for el in elems:
            try:
                href = el.get_attribute("href")
            except selenium.common.exceptions.StaleElementReferenceException:
                continue  # element is stale, skip

            if not href:
                continue

            if  base_fb_url(href, "&") == base_fb_url(last_saved, "&"):

                db_init.add_post_url_under_group_id(account_key, group_id, list(reversed(collected_list)))
                return collected_list

            if href in existing_in_db:
                continue

            if href in collected_set:
                continue

            collected_set.add(href)
            collected_list.append(href)

        # check page height changes (stop condition for end-of-feed)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            stagnant_count += 1
        else:
            stagnant_count = 0

        if stagnant_count >= max_stagnant:
            # reached the bottom or no more content loaded
            db_init.add_post_url_under_group_id(account_key, group_id, list(reversed(collected_list)))
            return collected_list

        last_height = new_height


def extract_comments_with_arrow_scroll(driver, post_url, account_key, pause=0.25, tolerance=50):
    db_last_comment = db_init.get_last_comment(post_url, account_key)
    down_key_times = 0
    collected = []
    comments = []
    seen = set()
    actions = ActionChains(driver)

    # Find all possible height divs
    candidates = driver.find_elements(
        By.XPATH,
        "//div[contains(@style, 'height:') and contains(@class, 'x14nfmen x1s85apg x5yr21d xtijo5x xg01cxk x10l6tqk x13vifvy x1wsgiic x19991ni xwji4o3 x1kky2od x1sd63oq')]"
    )

    def extract_height(elem):
        try:
            style = elem.get_attribute("style")
            return int(style.split("height:")[1].split("px")[0].strip())
        except:
            return 0

    # Record initial heights
    heights = [extract_height(elem) for elem in candidates]

    no_change_cycles = 0
    last_seen = False
    already_save = False
    while no_change_cycles < tolerance and not last_seen:
        actions.send_keys(Keys.ARROW_DOWN).perform()
        down_key_times += 1
        time.sleep(pause)

        changed = False

        # Check each height div
        for i, elem in enumerate(candidates):
            try:
                new_h = extract_height(elem)
            except:
                new_h = heights[i]

            if new_h > heights[i]:
                heights[i] = new_h
                changed = True

        if changed:
            no_change_cycles = 0  # Reset because something grew
        else:
            no_change_cycles += 1

        if down_key_times % 10 == 0:
            # 1️⃣ Locate all comment blocks matching the HTML structure you provided
            comment_blocks = driver.find_elements(
                By.XPATH,
                "//div[@class='xwib8y2 xpdmqnj x1g0dm76 x1y1aw1k']"
            )

            for block in comment_blocks:
                try:
                    # 2️⃣ Extract username + link (first trial)
                    try:
                        user_el = block.find_element(By.XPATH, ".//a[contains(@href,'/user/')]")
                        username = user_el.text.strip()

                        fb_link = user_el.get_attribute("href").strip()
                        # Make sure URL is complete
                        if fb_link.startswith("/"):
                            fb_link = "https://www.facebook.com" + fb_link
                        user_url = base_fb_url(fb_link, "?")

                    # Accept trial / fallback (new FB layout)
                    except:
                        # Sometimes username is just a span
                        user_el = block.find_element(By.XPATH,
                                                     ".//span[contains(@class,'x193iq5w') and contains(@class,'x1lliihq')]"
                                                     )
                        username = user_el.text.strip()

                        # Attempt to extract link from nearby <a> if exists
                        try:
                            a_el = block.find_element(By.XPATH, ".//a[contains(@href,'/user/')]")
                            fb_link = a_el.get_attribute("href").strip()
                            if fb_link.startswith("/"):
                                fb_link = "https://www.facebook.com" + fb_link
                            user_url = base_fb_url(fb_link, "?")
                        except:
                            # If no <a> exists, try to guess link from group + user id in HTML
                            try:
                                fb_link = block.find_element(By.XPATH, ".//a").get_attribute("href").strip()
                                if fb_link.startswith("/"):
                                    fb_link = "https://www.facebook.com" + fb_link
                                user_url = base_fb_url(fb_link, "?")
                            except:
                                pass

                    # 3️⃣ Extract comment text (same fallback routine)
                    comment_text = ""
                    xpaths = [
                        ".//div[@dir='auto' and string-length(text()) > 0]",
                        ".//div[@dir='auto' and @style='text-align: start;']",
                        ".//span[@dir='auto' and string-length(text()) > 0]",
                        ".//span[@dir='auto' and @style='text-align: start;']",
                        ".//div[@role='article' and string-length(text()) > 0]",
                        ".//span[@role='article' and string-length(text()) > 0]",
                    ]
                    for xp in xpaths:
                        try:
                            el = block.find_element(By.XPATH, xp)
                            if el and el.text.strip():
                                comment_text = el.text.strip()
                                break
                        except:
                            pass

                    # Skip empty
                    if not username or not comment_text:
                        continue

                    if db_last_comment:
                        last_username, last_text = json.loads(db_last_comment[0])
                        if last_username == username and last_text == comment_text:
                            last_seen = True
                            db_init.add_last_comment(post_url, account_key, collected[0]["username"],
                                                     collected[0]["comment"])
                            continue

                    key = (username, comment_text, user_url)
                    if key not in seen:
                        collected.append({
                            "username": username,
                            "comment": comment_text,
                            "user_url": user_url
                        })
                        seen.add(key)

                        if not already_save:
                            db_init.add_last_comment(post_url, account_key, collected[0]["username"],
                                                     collected[0]["comment"])
                            already_save = True

                except Exception as e:
                    continue

    return collected


def extract_comments(driver, account_key, group_id):
    list_of_user_url = []
    # Get all post URLs for this account and group
    all_post_urls = list(db_init.get_post_urls(account_key, group_id))  # from DB

    while all_post_urls:
        # Take the next batch of up to 10 URLs
        batch_urls = all_post_urls[:10]
        all_post_urls = all_post_urls[10:]  # remove them from main list

        # Open batch in new tabs
        handles = []
        for url in batch_urls:
            driver.execute_script(f"window.open('{url}', '_blank');")
            handles.append(driver.window_handles[-1])

        # Wait a short time for tabs to load
        time.sleep(1)

        # Process each tab
        for handle, url in zip(handles, batch_urls):
            driver.switch_to.window(handle)

            # Switch comments to "Newest Comments" tab
            try:
                # Wait for the "Most relevant" button inside the popup
                try:
                    most_relevant_btn = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable(
                            (By.XPATH, "//span[text()='Найбільш релевантні']")
                        )
                    )
                    most_relevant_btn.click()
                except:
                    most_relevant_btn = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable((By.XPATH, "//span[text()='Усі коментарі']")))
                    most_relevant_btn.click()


                # Wait for the small popup menu to appear and select "Newest"
                newest_btn = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable(
                        (By.XPATH, "//span[text()='Найновіші']")
                    )
                )
                newest_btn.click()
                time.sleep(1)  # short wait for comments to load

            except Exception as e:
                pass


            # Extract first comment only (fast mode)
            try:
                comments = extract_comments_with_arrow_scroll(driver, url, account_key)
                for item in comments:
                    list_of_user_url.append(item["user_url"])
            except:
                comments = None


        # Close batch tab
        for handle in handles:
            driver.switch_to.window(handle)
            driver.close()

        # Switch back to main/original tab
        driver.switch_to.window(driver.window_handles[0])
    return list_of_user_url


def send_message(driver, account_key, group_id, message, img_path=None):
    url_list = extract_comments(driver, account_key, group_id)
    while url_list:
        batch_url = url_list[:10]
        url_list = url_list[10:]

        handles = []
        for url in batch_url:
            driver.execute_script(f"window.open('{url}', '_blank');")
            handles.append(driver.window_handles[-1])

        time.sleep(1)

        # Process each tab
        for handle, url in zip(handles, batch_url):
            driver.switch_to.window(handle)

            try:
                wait = WebDriverWait(driver, 15)

                # 1️⃣ CLICK THE MESSAGE BUTTON
                message_btn = wait.until(EC.element_to_be_clickable(
                    (By.XPATH, "//div[@role='button' and @aria-label='Повідомлення']")
                ))
                message_btn.click()

                if img_path:
                    file_inputs = driver.find_elements(By.XPATH, "//input[@type='file']")
                    upload_input = file_inputs[-1]
                    upload_input.send_keys(img_path)

                    time.sleep(0.5)  # wait for upload to complete

                # 2️⃣ WAIT FOR POPUP TEXTBOX (CORRECT SELECTOR)
                textbox = wait.until(EC.presence_of_element_located(
                    (By.XPATH, "//div[@role='textbox' and @aria-label='Message']")
                ))

                # 3️⃣ CLICK TEXTBOX TO FOCUS (important)
                textbox.click()
                time.sleep(0.5)

                # 4️⃣ TYPE MESSAGE USING ACTIONCHAINS (best for contenteditable)
                actions = ActionChains(driver)
                actions.move_to_element(textbox).click().perform()

                for line in message.split("\n"):
                    actions.send_keys(line)
                    actions.key_down(Keys.SHIFT).send_keys(Keys.ENTER).key_up(Keys.SHIFT).perform()

                actions.send_keys(Keys.ENTER).perform()
                time.sleep(1)
            except Exception as e:
                pass


        # Close batch tab
        for handle in handles:
            driver.switch_to.window(handle)
            driver.close()

        # Switch back to main/original tab
        driver.switch_to.window(driver.window_handles[0])


def premium(license_key):
    machine_id = "0123456789"
    call_url = "https://json-key-checker.emdi-osuji.workers.dev"
    response = requests.get(f"{call_url}?key={license_key}&machine={machine_id}").json()

    return response.get("valid"), response.get("reason")


def run(key, group_id, auto):
    auto, driver = login(key, auto)
    is_valid, reason = premium("Ukrainian_access")
    if auto:
        if is_valid:
            db_init.create_db()
            db_init.populate_db_from_config()
            smart_collect_new_posts(driver, key, group_id)
            message_to_send = load_message(TEXT_FILE)
            send_message(driver, key, group_id, message_to_send)
            driver.quit()
        else:
            print("Не вдалося перевірити... Зверніться до розробника для отримання підтримки активації.")
    return auto




