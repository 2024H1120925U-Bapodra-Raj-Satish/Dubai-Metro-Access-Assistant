"""Local full-text index of public RTA documents."""
import io
import logging
import os
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.request import urlopen

from bs4 import BeautifulSoup
from pypdf import PdfReader

from .content import SOURCES

DB = Path(os.getenv("METRO_INDEX", "/tmp/metro.sqlite"))
WEEK = 7 * 86400
DOCUMENTS = {
    "luggage": ("RTA Metro facilities and rules", "luggage"),
    "tap": ("RTA nol card guide", "check-in"),
    "fares": ("RTA fare tables", "silver"),
    "access": ("RTA Metro brochure", "metro"),
}


def connect():
    db = sqlite3.connect(DB)
    db.execute("CREATE TABLE IF NOT EXISTS updated (doc TEXT PRIMARY KEY, stamp INTEGER)")
    db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
        doc UNINDEXED, page UNINDEXED, body, tokenize='porter unicode61')""")
    return db


def extract(data, pdf):
    if pdf:
        for number, page in enumerate(PdfReader(io.BytesIO(data)).pages, 1):
            yield number, page.extract_text()
        return
    soup = BeautifulSoup(data, "html.parser")
    for node in soup.select("script,style,nav,footer,header,noscript"):
        node.decompose()
    heading = ""
    section = []
    for tag in soup.find_all(["h1","h2","h3","h4","h5","p","li","tr"]):
        if tag.find_parent(["li","tr"]):
            continue
        line = tag.get_text(" ", strip=True)
        if tag.name.startswith("h"):
            if section:
                yield 0, heading + " | " + " | ".join(section)
            heading, section = line, []
        elif line:
            section.append(line)
    if section:
        yield 0, heading + " | " + " | ".join(section)


def download(doc):
    url = SOURCES[doc]["url"].split("#")[0]
    with urlopen(url, timeout=30) as response:
        data = response.read(16_000_001)
    if len(data) > 16_000_000:
        raise ValueError("Document exceeds size limit")
    rows = []
    for page, body in extract(data, url.endswith(".pdf")):
        body = " ".join(body.split())
        for start in range(0, len(body), 850):
            chunk = body[start:start+1050]
            if len(chunk) >= 35:
                rows.append((doc, page, chunk))
    if len(rows) < 3 or not any(DOCUMENTS[doc][1] in row[2].lower() for row in rows):
        raise ValueError("Missing expected RTA content")
    return rows


def status():
    with closing(connect()) as db:
        return {doc: {"updated_unix": stamp, "passages": count}
                for doc, stamp, count in db.execute(
                    "SELECT doc, stamp, count(*) FROM updated JOIN passages USING(doc) GROUP BY doc")}


def refresh(force=False):
    previous = status()
    for doc in DOCUMENTS:
        if not force and time.time() - previous.get(doc, {}).get("updated_unix", 0) < WEEK:
            continue
        try:
            rows = download(doc)
            with closing(connect()) as db, db:
                db.execute("DELETE FROM passages WHERE doc=?", (doc,))
                db.executemany("INSERT INTO passages VALUES (?,?,?)", rows)
                db.execute("INSERT OR REPLACE INTO updated VALUES (?,?)", (doc, int(time.time())))
        except Exception:
            logging.exception("Could not refresh RTA %s; keeping previous passages", doc)


def retrieve(question):
    evidence = dict(SOURCES)
    stop = set("the and are how can for you what where from with does this have dubai metro".split())
    terms = sorted(set(re.findall(r"[a-z]{3,}", question.lower())) - stop)[:40]
    if not terms:
        return evidence
    query = " OR ".join(f'"{term}"' for term in terms)
    with closing(connect()) as db:
        for pdf in (False, True):
            rows = db.execute("""SELECT rowid,doc,page,body FROM passages
                WHERE passages MATCH ? AND (page > 0) = ? ORDER BY rank LIMIT ?""",
                (query, pdf, 3 if pdf else 6))
            for rid, doc, page, body in rows:
                title = DOCUMENTS[doc][0]
                url = SOURCES[doc]["url"].split("#")[0]
                if page:
                    title += f" (page {page})"
                    url += f"#page={page}"
                evidence[f"r{rid}"] = dict(title=title, url=url, excerpt=body)
    return evidence


if __name__ == "__main__":
    refresh(force=True)
    print(status())
