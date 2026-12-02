import requests
from datetime import date # >claude
from pathlib import Path # >claude


def get_rates(url):
	response = requests.get(url)
	data = response.json()
	return data

API = "https://api.nbp.pl/api/exchangerates/tables"


def fetch_table(table: str, start: date, end: date, out_dir: Path = Path("data/bronze")) -> Path:
    resp = requests.get(f"{API}/{table}/{start}/{end}/", params={"format": "json"}, timeout=30)
    resp.raise_for_status()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"nbp_a_{start}_{end}.json"
    path.write_text(resp.text, encoding="utf-8")  # bez parsowania i zmian
    return path

def fetch_curency(table: str, code: str, start: date, end: date, out_dir: Path = Path("data/bronze")) -> Path:
    resp = requests.get(f"{API}/{table}/{code}/{start}/{end}/", params={"format": "json"}, timeout=30)
    resp.raise_for_status()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"nbp_a_{code}_{start}_{end}.json"
    path.write_text(resp.text, encoding="utf-8")  # bez parsowania i zmian
    return path


if __name__ == "__main__":
	# url = 'https://api.nbp.pl/api/exchangerates/rates/a/chf/'
	# url = 'https://api.nbp.pl/api/exchangerates/rates/c/usd/today/'
	# url = 'https://api.nbp.pl/api/exchangerates/rates/c/usd/2016-04-04/?format=json'
	# url = 'https://api.nbp.pl/api/exchangerates/tables/{table}/'
	# response = get_rates(url)
	# print(response)

	start = '2026-12-01'
	end = date.today()
	results = fetch_table('A', start, end)

	API = 'https://api.nbp.pl/api/exchangerates/rates/'
	result = fetch_curency('A', "USD", start, end)

