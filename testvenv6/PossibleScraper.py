from selenium import webdriver
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import TimeoutException
import pandas as pd
import time
from selenium.webdriver.chrome.options import Options

# Setup Chrome Options
chrome_options = Options()
chrome_options.add_argument('--disable-gpu')
chrome_options.add_argument('--no-sandbox')
chrome_options.add_argument('--disable-dev-shm-usage')
chrome_options.add_argument('--disable-blink-features=AutomationControlled')
chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/94.0.4606.81 Safari/537.36')

# Setup WebDriver with options
driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=chrome_options
)
wait = WebDriverWait(driver, 10)

def scrape_page(url):
    try:
        # Wait for page load
        time.sleep(5)  # Reduced from 10 to 5 seconds
        driver.get(url)
        
        # Wait for document ready state
        wait.until(
            lambda driver: driver.execute_script('return document.readyState') == 'complete'
        )

        data = []
        
        # Find the product container selector
        product_container = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "ul.products.columns-4"))
        )
        print("Main product container found")

        # Fix the individual products selector - remove .item
        products = product_container.find_elements(By.CSS_SELECTOR, "li.product")
        print(f"Found {len(products)} products in container")

        # Debug: Print first product HTML
        if len(products) > 0:
            print("Sample HTML of first product:")
            print(products[0].get_attribute('outerHTML'))
            
            # Add container HTML debug
            print("\nContainer HTML:")
            print(product_container.get_attribute('outerHTML'))
        else:
            print("No products found - container HTML:")
            print(product_container.get_attribute('outerHTML'))

        for product in products:
            try:
                # Get product details directly from container
                title = product.find_element(By.CSS_SELECTOR, ".product-name.product_title").text
                
                # First try to find the visible price
                try:
                    # Scroll product into view
                    driver.execute_script("arguments[0].scrollIntoView(true);", product)
                    time.sleep(1)
                    
                    # Hover over product to reveal price
                    ActionChains(driver).move_to_element(product).perform()
                    
                    # Wait for price to become visible and get it
                    price_element = wait.until(
                        EC.visibility_of_element_located((By.CSS_SELECTOR, ".woocommerce-Price-amount.amount"))
                    )
                    price = price_element.text
                except:
                    # If hover doesn't work, try expanding price container and look for bdi tag
                    try:
                        # Try the standard price container first
                        price_container = product.find_element(By.CSS_SELECTOR, ".price")
                        driver.execute_script("arguments[0].style.display = 'block';", price_container)
                        price = price_container.find_element(By.TAG_NAME, "bdi").text
                    except:
                        # Fallback to group-price if standard price not found
                        try:
                            price_container = product.find_element(By.CSS_SELECTOR, ".group-price")
                            driver.execute_script("arguments[0].style.display = 'block';", price_container)
                            price = price_container.find_element(By.TAG_NAME, "bdi").text
                        except:
                            price = "Price not found"
        
                url = product.find_element(By.CSS_SELECTOR, "a").get_attribute("href")
                data.append({"Title": title, "Price": price, "URL": url})
            except Exception as e:
                print(f"Error processing product: {e}")
                continue
                
        return data
    except TimeoutException:
        print(f"Timeout waiting for products on page")
        return []

# Main scraping loop with pagination
base_url = "https://www.dixons.co.ke/product-category/mobiles"
all_data = []
page = 1
max_pages = 6

# Load initial page
driver.get(base_url)
while page <= max_pages:
    print(f"\nScraping page {page}")
    page_data = scrape_page(driver.current_url)
    
    if not page_data:
        print("No products found. Ending pagination.")
        break
        
    all_data.extend(page_data)
    print(f"Found {len(page_data)} products on page {page}")
    
    # Try to find and click the "Next" button using WooCommerce's pagination class
    try:
        next_button = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "a.next.page-numbers"))
        )
        
        # Scroll the next button into view
        driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
        time.sleep(1)
        
        # Check if button is actually available
        if not next_button.is_displayed() or not next_button.is_enabled():
            print("Reached last page - Next button not available")
            break
            
        next_button.click()
        
        # Wait for new page to load
        wait.until(
            lambda driver: driver.execute_script('return document.readyState') == 'complete'
        )
        page += 1
        
    except Exception as e:
        print(f"Could not find next page button: {e}")
        break

# Convert all collected data to DataFrame
df = pd.DataFrame(all_data)
print("\nTotal products scraped:", len(df))
print("\nSample of scraped data:")
print(df.head())

# Save to CSV
df.to_csv('dixons_products.csv', index=False)
print("\nData saved to dixons_products.csv")

driver.quit()