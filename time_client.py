
import requests

def get_current_time(timezone: str = "America/New_York") -> dict:
    """Fetch current time from WorldTimeAPI for given timezone."""
    url = f"https://worldtimeapi.org/api/timezone/{timezone}"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "PythonTimeClient/1.0"
    }
    response = requests.get(url, headers=headers, timeout=10)
    if response.status_code != 200:
        raise Exception(f"Error fetching time: {response.status_code}, {response.text}")
    return response.json()

if __name__ == "__main__":
    print(get_current_time())
