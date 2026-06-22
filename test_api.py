import requests
import os
from dotenv import load_dotenv

load_dotenv()

key = os.getenv("BALLDONTLIE_API_KEY")

headers = {
    "Authorization": f"Bearer {key}"
}

response = requests.get(
    "https://api.balldontlie.io/v1/players",
    headers=headers
)

print(response.status_code)
print(response.text)