from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

BASE = Path(__file__).resolve().parent
STYLE_PATH = BASE / "style.css"
PRODUCTS_PATH = BASE / "data" / "products.json"


NUTRI_CHAT_ENDPOINT = os.getenv("NUTRI_CHAT_ENDPOINT", "")
FAQS_PATH = BASE / "data" / "faq_general.json"
PEDIATRICS_PATH = BASE / "data" / "pediatric_drugs.json"
PREMIUMS_PATH = BASE / "data" / "premium_supplements.json"





