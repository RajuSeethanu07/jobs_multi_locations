import os
import re
import time
import pandas as pd
from urllib.parse import quote

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from webdriver_manager.chrome import ChromeDriverManager

# ===================== CONFIG =====================
LOCATIONS = ["Chennai", "Mumbai", "Bengaluru", "Hyderabad", "Pune", "Kolkata", "Delhi"]

KEYWORDS = (
   '"Business Requirements Gathering" OR '
   '"AI Use-Case Documentation" OR '
   '"Data Requirement Analysis" OR '
   '"Feature Engineering Understanding" OR '
   '"SQL & Data Analysis" OR '
   '"AI Workflow Mapping" OR '
   '"Stakeholder Communication" OR '
   '"Model Output Interpretation" OR '
   '"KPI Definition for AI Systems" OR '
   '"Process Optimization" OR '
   '"Agile User Stories for AI" OR '
   '"Data Quality Assessment"'
)

OUTPUT_FILE = "multi_location_jobs.xlsx"
SCROLL_LIMIT = 5
SCROLL_PAUSE = 2

# ===================== CHROME SETUP =====================
options = Options()
options.add_argument("--start-maximized")
options.add_argument("--disable-blink-features=AutomationControlled")

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=options
)

wait = WebDriverWait(driver, 20)
all_jobs = []

# ===================== LOOP LOCATIONS =====================
for city in LOCATIONS:
    print(f"\n🔍 Scraping jobs for: {city}")

    # Proper URL Encoding
    encoded_keywords = quote(KEYWORDS)
    encoded_city = quote(city)

    search_url = (
        "https://www.linkedin.com/jobs/search?"
        f"keywords={encoded_keywords}"
        f"&location={encoded_city}&distance=25&f_TPR=r604800"
    )

    driver.get(search_url)

    try:
        wait.until(EC.presence_of_all_elements_located(
            (By.CSS_SELECTOR, "div.base-search-card")
        ))
    except:
        print(f"⚠️ No jobs loaded for {city}")
        continue

    # ===================== SCROLL =====================
    for _ in range(SCROLL_LIMIT):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(SCROLL_PAUSE)

    cards = driver.find_elements(By.CSS_SELECTOR, "div.base-search-card")
    print(f"📦 Found {len(cards)} job cards in {city}")

    # ===================== SCRAPE CARDS =====================
    for card in cards:

        # --- Title ---
        try:
            title = card.find_element(By.CSS_SELECTOR, "h3.base-search-card__title").text.strip()
        except:
            title = "Not Disclosed"

        # --- Company ---
        try:
            company = card.find_element(By.CSS_SELECTOR, "h4.base-search-card__subtitle").text.strip()
        except:
            company = "Not Disclosed"

        # --- Location ---
        try:
            location = card.find_element(By.CSS_SELECTOR, "span.job-search-card__location").text.strip() or city
        except:
            location = city

        # --- Job URL ---
        try:
            job_url = card.find_element(By.CSS_SELECTOR, "a.base-card__full-link").get_attribute("href")
        except:
            continue

        salary = "Not Disclosed"
        experience = "Not Disclosed"
        company_profile_url = "Not Disclosed"

        # ===================== OPEN JOB PAGE =====================
        try:
            driver.execute_script("window.open(arguments[0], '_blank');", job_url)
            driver.switch_to.window(driver.window_handles[-1])

            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            time.sleep(2)

            page_text = driver.find_element(By.TAG_NAME, "body").text

            # Salary
            try:
                salary_elem = driver.find_element(
                    By.XPATH,
                    "//span[contains(text(),'₹') or contains(text(),'$')]"
                )
                salary = salary_elem.text.strip()
            except:
                pass

            # Experience
            match = re.search(
                r'(\d+\+?\s*[-–]?\s*\d*\+?\s*years?)',
                page_text,
                re.I
            )
            if match:
                experience = match.group(1)

            # Company profile URL
            try:
                company_profile_url = driver.find_element(
                    By.XPATH,
                    "//a[contains(@href,'/company/')]"
                ).get_attribute("href")
            except:
                pass

        except Exception as e:
            print(f"⚠️ Error opening job page: {e}")

        finally:
            if len(driver.window_handles) > 1:
                driver.close()
                driver.switch_to.window(driver.window_handles[0])

        all_jobs.append({
            "Title": title,
            "Company": company,
            "Company Profile URL": company_profile_url,
            "Location": location,
            "Experience": experience,
            "Salary": salary,
            "Job URL": job_url
        })

# ===================== SAVE TO EXCEL =====================
driver.quit()

new_df = pd.DataFrame(all_jobs)

if os.path.exists(OUTPUT_FILE):
    old_df = pd.read_excel(OUTPUT_FILE)
    final_df = pd.concat([old_df, new_df], ignore_index=True)
else:
    final_df = new_df

final_df.drop_duplicates(subset=["Job URL"], inplace=True)
final_df.to_excel(OUTPUT_FILE, index=False)

print(f"\n✅ DONE! Total jobs saved: {len(final_df)}")
