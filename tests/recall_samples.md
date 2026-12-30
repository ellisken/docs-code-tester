# Working samples for the recall test

`recall.py` breaks these samples on purpose and counts how many breaks the checker catches.
Every sample must run without errors, use only the Python standard library, and avoid the network.

```python
import json
from pathlib import Path

config = {"name": "demo", "retries": 3}
path = Path("config.json")
path.write_text(json.dumps(config, indent=2), encoding="utf-8")
loaded = json.loads(path.read_text(encoding="utf-8"))
print(loaded["name"])
```

```python
from datetime import datetime, timedelta, timezone

start = datetime(2026, 1, 1, tzinfo=timezone.utc)
end = start + timedelta(days=7, hours=2)
print(end.isoformat(timespec="minutes"))
print(end.strftime("%Y-%m-%d"))
```

```python
import sqlite3

connection = sqlite3.connect(":memory:", timeout=5)
connection.execute("CREATE TABLE users (id INTEGER, name TEXT)")
connection.executemany("INSERT INTO users VALUES (?, ?)", [(1, "Ada"), (2, "Lin")])
for row in connection.execute("SELECT name FROM users ORDER BY id"):
    print(row[0])
connection.close()
```

```python
import csv
import io

buffer = io.StringIO()
writer = csv.DictWriter(buffer, fieldnames=["city", "temp"])
writer.writeheader()
writer.writerow({"city": "Oslo", "temp": 4})
buffer.seek(0)
rows = list(csv.DictReader(buffer, delimiter=","))
print(rows[0]["city"])
```

```python
import asyncio


async def fetch(name, delay):
    await asyncio.sleep(delay)
    return name.upper()


async def main():
    results = await asyncio.gather(fetch("a", 0), fetch("b", 0), return_exceptions=True)
    print(results)


asyncio.run(main(), debug=False)
```

```python
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Order:
    item: str
    tags: list = field(default_factory=list)


order = Order(item="book", tags=["new"])
print(asdict(order))
```

```python
import argparse

parser = argparse.ArgumentParser(description="Resize images")
parser.add_argument("--width", type=int, default=100)
args = parser.parse_args(["--width", "250"])
print(args.width)
```

```python
import logging
from logging.handlers import RotatingFileHandler

handler = RotatingFileHandler("app.log", maxBytes=1000, backupCount=2)
handler.setFormatter(logging.Formatter(fmt="%(levelname)s %(message)s"))
logger = logging.getLogger("app")
logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.info("started")
handler.close()
```

```python
from collections import Counter, defaultdict

words = "the cat and the hat".split()
counts = Counter(words)
print(counts.most_common(1))

groups = defaultdict(list)
for word in words:
    groups[len(word)].append(word)
print(sorted(groups.items()))
```

```python
import re
import textwrap

text = "Order 66 shipped, order 67 pending"
numbers = re.findall(r"\d+", text)
match = re.search(r"order (\d+)", text, flags=re.IGNORECASE)
print(numbers, match.group(1))
print(textwrap.shorten(text, width=20, placeholder="..."))
```

```python
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor(max_workers=2) as pool:
    future = pool.submit(pow, 2, 10)
    print(future.result(timeout=5))
    print(list(pool.map(len, ["a", "bb"])))
```

```python
import hashlib
import hmac
from urllib.parse import urlencode, urlparse

query = urlencode({"q": "docs", "page": 2}, doseq=True)
url = urlparse("https://example.com/search?" + query, scheme="https")
print(url.geturl())

signature = hmac.new(b"secret", query.encode(), hashlib.sha256)
print(signature.hexdigest())
```
