from playwright.async_api import async_playwright
import asyncio
import uuid


def url_builder(quote_type: str) -> str:
    """
    Build the BrainyQuote URL for a given topic.

    Args:
        quote_type (str): The topic slug used by BrainyQuote (e.g., "motivational").

    Returns:
        str: The topic page URL on BrainyQuote.
    """
    return f"https://www.brainyquote.com/topics/{quote_type}-quotes"

async def scrapper(quote_type: str, queue: asyncio.Queue, event: asyncio.Event):
    """
    Scrape quotes from BrainyQuote for a given topic and stream progress
    in real time via an asynchronous message queue.

    Message protocol sent to `queue` (JSON objects):
      - {"type": "info", "message": str}
      - {"type": "error", "message": str}
      - {"type": "quote", "data": {"quote": str, "author": str, "image_url": str, "quote_url": str | None}}
      - {"type": "end", "message": str}
      - {"type": "result", "data": list[dict]}

    Args:
        quote_type (str): The BrainyQuote topic slug to scrape (e.g., "motivational").
        queue (asyncio.Queue): Queue used to publish status updates and results.
        event (asyncio.Event): Async event used to gracefully cancel scraping.

    Returns:
        list[dict] | None: The list of extracted quotes, or None if cancelled early.
    """
    quotes_data = []
    
    async with async_playwright() as p:
        # Launch the browser in headless mode (set to False to see the browser for debugging)
        browser = await p.chromium.launch(headless=False)
        await queue.put({"type":"info", "message": "Navigateur virtuel lancé"})

        page = await browser.new_page()
        # Early exit if the cancellation event is set
        if event.is_set():
            await queue.put({"type":"end", "message": "Arrêt de la tâche"})
            await browser.close()
            return None
            
        # Navigate to the quotes topic page
        await page.goto(url_builder(quote_type))
        await queue.put({"type":"info", "message": "Page chargée"})
        
        # Check if the topic page does not exist
        not_found_h1 = page.locator("h1:has-text('Page Not Found')")
        if await not_found_h1.count() > 0:
            await queue.put({"type":"error", "message": "Type de citation non trouvé"})
            await browser.close()
            return None

        # Fetch all quote card elements on the page
        quote_elements = await page.query_selector_all('.grid-item.qb.clearfix.bqQt')
        quotes_count = len(quote_elements)
        # Early exit if cancellation requested
        if event.is_set():
            await queue.put({"type":"end", "message": "Scrapping arrêté"})
            await browser.close()
            return None

        await queue.put({"type":"info", "message": "Citations chargées"})
        await queue.put({"type":"info", "message": f"Nombre de citations: {quotes_count}"})
        
        # Fetch quote image elements (may be separate from the main list)
        quote_images = await page.query_selector_all('.bqphtgrid')
        quote_images_count = len(quote_images)
        # Early exit if cancellation requested
        if event.is_set():
            await queue.put({"type":"end", "message": "Scrapping arrêté"})
            await browser.close()
            return None
        
        await queue.put({"type":"info", "message": f"Nombre d'images de citations: {quote_images_count}"})
        
        index = 0
        for quote_element in quote_elements:
            # Main extraction loop for each quote card
            if event.is_set():
                await queue.put({"type":"end", "message": "Stopping scrapper"})
                break
    
            await queue.put({"type":"info", "message": f"Traitement de la citation {index}/{quotes_count}"})
            index += 1
            try:
                # Extract the quote text
                quote_text_element = await quote_element.query_selector('.b-qt')
                quote_text = (await quote_text_element.inner_text()).strip() if quote_text_element else ""
                
                # Extract the author's name
                author_element = await quote_element.query_selector('.bq-aut')
                author = (await author_element.inner_text()).strip() if author_element else ""
                
                # Extract the image URL if available
                image_element = await quote_element.query_selector('.bqphtgrid')
                image_url = await image_element.get_attribute('src') if image_element else ""
                
                # Extract the quote link
                quote_link_element = await quote_element.query_selector('.oncl_q')
                quote_url = await quote_link_element.get_attribute('href') if quote_link_element else None
                if quote_url and not quote_url.startswith('http'):
                    quote_url = f"https://www.brainyquote.com{quote_url}"
                
                # Send the extracted quote to the client via the WebSocket (queue)
                await queue.put({
                    "type": "quote",
                    "data": {
                        "quote": quote_text,
                        "author": author,
                        "image_url": f"https://www.brainyquote.com{image_url}" if image_url else "",
                        "quote_url": quote_url
                    }
                })

                # Keep the quote locally for the final summary
                quotes_data.append({
                    'quote': quote_text,
                    'author': author,
                    'image_url': f"https://www.brainyquote.com{image_url}" if image_url else "",
                    'quote_url': quote_url
                })
                
            except Exception as e:
                # Continue even if an individual quote fails
                await queue.put({"type":"error", "message": f"Erreur lors de l'extraction d'une citation: {str(e)}"})
        # Clean up the browser
        await queue.put({"type":"info", "message": "Fermeture du navigateur"})
        await browser.close()
    
    # Signal completion and send the aggregated result
    await queue.put({"type":"end", "message": "Scrapper arrêté"})
    await queue.put({"type":"result", "data": quotes_data})
    print("Scrapper arrêté")
    return quotes_data
