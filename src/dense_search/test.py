import os
from dotenv import load_dotenv
from urllib.parse import urlsplit

load_dotenv()
url = os.getenv("DATABASE_URL")
print("Loaded:", url is not None)
if url:
    p = urlsplit(url)
    print("user:", p.username, "| host:", repr(p.hostname), "| port:", p.port, "| db:", p.path)