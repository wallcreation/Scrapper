import os
import uuid
import requests
from dotenv import load_dotenv
from urllib.parse import urlparse
from supabase import create_async_client
from app.log import log_message

# Load environment variables from the .env file (e.g., SUPABASE_URL, SUPABASE_KEY)
load_dotenv()

async def get_supabase():
    """
    Create and return an asynchronous Supabase client using environment variables.

    Environment variables required:
    - SUPABASE_URL: The Supabase project URL
    - SUPABASE_KEY: The service role or anon key with required permissions

    Returns:
        The initialized asynchronous Supabase client instance.
    """
    supabase = await create_async_client(
        supabase_url=os.getenv("SUPABASE_URL"),
        supabase_key=os.getenv("SUPABASE_KEY")
    )
    return supabase

def get_filename_from_url(url: str, default_ext: str = ".jpg") -> str:
    """
    Derive a filename from a URL. If the URL path does not contain a filename
    or extension, generate a random UUID-based filename with the provided
    default extension.

    Args:
        url (str): The source URL, typically pointing to an image.
        default_ext (str): The extension to use when none is found in the URL.

    Returns:
        str: The extracted or generated filename.
    """
    parsed_url = urlparse(url)
    filename = os.path.basename(parsed_url.path)
    if not filename or "." not in filename:
        return f"{uuid.uuid4()}{default_ext}"
    return filename

async def insert_quote(quote: dict):
    """
    Insert a quote record into the Supabase "Quotes" table.

    If an `image_url` is provided in the quote payload, the image is first
    uploaded to Supabase Storage (bucket "images"), and the quote's `image_url`
    field is replaced with the resulting public URL before the insert.

    Expected quote payload format:
        {
            "content": str,
            "author": str,
            "image_url": str | None
        }

    Args:
        quote (dict): The quote data to insert.

    Side effects:
        - Logs success and error messages via `log_message`.
    """
    supabase = await get_supabase()
    try:
        # If an image URL is present, upload it and replace with public URL
        if quote["image_url"]:
            image_url = await insert_image(quote["image_url"])
            quote.update({"image_url": image_url})
        # Insert the quote into the "Quotes" table
        response = await supabase.table("Quotes").insert(quote).execute()
        log_message("Citation insérée")
    except Exception as e:
        log_message(f"Erreur lors de l'insertion : {str(e)}", "error")

async def insert_image(image_url: str) -> str | None:
    """
    Download an image from a URL and upload it to the Supabase Storage bucket
    named "images". If the image already exists (HTTP 409 conflict), return
    the existing public URL. Returns None if the upload fails.

    Args:
        image_url (str): The source image URL to fetch and upload.

    Returns:
        str | None: The public URL of the uploaded image, or None on failure.
    """
    supabase = await get_supabase()
    try:
        # Download the image bytes from the source URL
        data = requests.get(image_url).content
        # Compute a stable filename from the URL, or generate a UUID filename
        image_name = get_filename_from_url(image_url)

        # Upload the file to the "images" storage bucket
        await supabase.storage.from_("images").upload(image_name, data)

        # Retrieve the public URL for the uploaded file
        public_url = await supabase.storage.from_("images").get_public_url(image_name)

        log_message("Image uploadée")
        return public_url

    except Exception as e:
        # Handle the case where the file already exists in storage (HTTP 409)
        if hasattr(e, 'statusCode') and e['statusCode'] == 409 or "409" in str(e):
            log_message("Image déjà uploadée")
            public_url = await supabase.storage.from_("images").get_public_url(image_name)
            return public_url

        log_message(f"Erreur lors de l'upload de l'image : {str(e)}", "error")
        return None
