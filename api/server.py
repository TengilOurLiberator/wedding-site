"""Wedding RSVP API: guest lookup, replies and a private results page. Standard library only."""
import base64, csv, hmac, io, json, os, sqlite3, time, unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB = os.environ.get("DB_PATH", "/data/rsvp.db")
ADMIN = os.environ.get("ADMIN_PASSWORD", "")
# Made-up people, used only until the real guest list is imported on /admin.
DEMO = [("d1", "Anna", "Lindgren", 0, 0), ("d1", "Erik", "Lindgren", 0, 0), ("d2", "Anna", "Dubois", 0, 0),
        ("d3", "Greta", "", 0, 0), ("d3", "Elsa", "", 1, 0), ("d3", "Nils", "", 1, 0), ("d4", "Oskar", "", 0, 0), ("d4", "Guest", "", 0, 1)]
hits = {}


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init():
    with db() as c:
        c.execute("create table if not exists guests(id integer primary key, grp text, name text, surname text, kid int, plus int)")
        c.execute("create table if not exists rsvp(guest_id integer primary key, coming text, eats text, cant text, plus_name text, by_id int, song text, hotel int, ts text)")
        if not c.execute("select 1 from guests").fetchone():
            c.executemany("insert into guests(grp,name,surname,kid,plus) values(?,?,?,?,?)", DEMO)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return " ".join(s.casefold().split())


def lookup(name, surname):
    q = norm(name)
    with db() as c:
        rows = c.execute("select * from guests").fetchall()
    first = lambda g: [x for x in rows if norm(x["name"]) == norm(g["name"])]
    cand = [g for g in rows if not g["kid"] and q and q in (norm(g["name"]), norm(g["name"] + " " + g["surname"]))]
    if len(cand) > 1 and surname:
        cand = [g for g in cand if norm(g["surname"]) == norm(surname)]
    if len(cand) != 1:
        return {"n": len(cand), "first": cand[0]["name"] if cand else ""}
    hit = cand[0]
    grp = [g for g in rows if g["grp"] == hit["grp"]]
    key = "g%d" % min(g["id"] for g in grp)
    return {"n": 1, "hit": hit["id"], "group": [[key, g["name"], g["kid"], g["plus"], g["surname"], g["id"], int(len(first(g)) > 1)] for g in grp]}


def save(d):
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    t = lambda v, n=200: str(v or "")[:n]
    with db() as c:
        for r in d.get("rows", [])[:60]:
            c.execute("insert or replace into rsvp values(?,?,?,?,?,?,?,?,?)", (int(r["id"]), "yes" if r.get("coming") == "yes" else "no",
                      t(r.get("eats"), 40), t(r.get("cant")), t(r.get("plusName"), 80), int(d.get("by") or 0), t(d.get("song")), int(bool(d.get("hotel"))), now))


def import_guests(text):
    """Paste from Excel: columns Grouping, Name, optional Subcategory (Kid), Type (+1), Surname. Empty grouping = own invitation."""
    rows = list(csv.reader(io.StringIO(text.strip()), delimiter="\t" if "\t" in text else ","))
    head = [h.strip().lower() for h in rows[0]]
    col = lambda r, k: r[head.index(k)].strip() if k in head and head.index(k) < len(r) else ""
    with db() as c:
        old = {(g["grp"], g["name"], g["surname"]): g["id"] for g in c.execute("select * from guests")}
        keep = set()
        for i, r in enumerate(rows[1:]):
            name = col(r, "name")
            if not name:
                continue
            key = (col(r, "grouping") or "solo-%d-%s" % (i, name), name, col(r, "surname"))
            vals = (int(col(r, "subcategory").lower() == "kid"), int(col(r, "type") == "+1"))
            if key in old:
                c.execute("update guests set kid=?, plus=? where id=?", vals + (old[key],))
                keep.add(old[key])
            else:
                keep.add(c.execute("insert into guests(grp,name,surname,kid,plus) values(?,?,?,?,?)", key + vals).lastrowid)
        for gid in set(old.values()) - keep:
            c.execute("delete from guests where id=?", (gid,))
            c.execute("delete from rsvp where guest_id=?", (gid,))
    return len(keep)


def table():
    with db() as c:
        return c.execute("""select g.grp, g.name, g.surname, g.kid, g.plus, r.coming, r.eats, r.cant, r.plus_name, r.song, r.hotel, r.ts,
            (select name from guests where id=r.by_id) answered_by from guests g left join rsvp r on r.guest_id=g.id order by g.grp, g.id""").fetchall()


def admin_page(msg=""):
    rows, e = table(), lambda s: str(s if s is not None else "").replace("&", "&amp;").replace("<", "&lt;")
    yes, no = [r for r in rows if r["coming"] == "yes"], [r for r in rows if r["coming"] == "no"]
    diets = {}
    for r in yes:
        for d in [r["eats"]] + [x.strip() for x in (r["cant"] or "").split(",")]:
            if d and d != "Everything":
                diets[d] = diets.get(d, 0) + 1
    body = "".join("<tr><td>%s</td><td>%s%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
        e(r["grp"]), e((r["name"] + " " + r["surname"]).strip()), " (child)" if r["kid"] else " (+1: %s)" % e(r["plus_name"] or "?") if r["plus"] else "",
        {"yes": "Yes", "no": "No"}.get(r["coming"], "–"), e(r["eats"]), e(r["cant"]), e(r["song"]), "yes" if r["hotel"] else "", e(r["answered_by"]), e(r["ts"])) for r in rows)
    return """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>RSVP results</title>
<style>body{font:16px system-ui,sans-serif;margin:24px;color:#1a1416}table{border-collapse:collapse;width:100%%}td,th{border-bottom:1px solid #ccc;padding:6px 8px;text-align:left;vertical-align:top}
.k{display:inline-block;margin:0 18px 12px 0}.k b{font-size:28px;display:block}textarea{width:100%%;height:140px}</style>
<h1>RSVP results</h1><p>%s</p>
<div><span class=k><b>%d</b>invited</span><span class=k><b>%d</b>coming</span><span class=k><b>%d</b>not coming</span><span class=k><b>%d</b>no answer yet</span><span class=k><b>%d</b>children coming</span></div>
<p><b>For the kitchen:</b> %s</p><p><a href="/admin/export.csv">Download everything for Excel</a></p>
<div style="overflow:auto"><table><tr><th>Invitation</th><th>Name</th><th>Coming</th><th>Eats</th><th>Can't have</th><th>Song</th><th>Hotel tips</th><th>Answered by</th><th>When</th></tr>%s</table></div>
<h2>Guest list</h2><p>Copy the whole guest tab from Excel, header row included, and paste it here. Needed columns: Grouping, Name. Optional: Subcategory (Kid), Type (+1), Surname.
People already on the list keep their replies; people you removed lose theirs.</p>
<form method=post action="/admin/guests"><textarea name=list></textarea><p><button>Replace guest list</button></p></form>""" % (
        e(msg), len(rows), len(yes), len(no), len(rows) - len(yes) - len(no), len([r for r in yes if r["kid"]]),
        e(", ".join("%s: %d" % kv for kv in sorted(diets.items())) or "nothing special so far"), body)


class H(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json", extra=()):
        body = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        return self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 200_000)).decode("utf-8", "replace")

    def limited(self):  # 40 requests a minute per visitor, to stop name guessing
        ip, now = (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip(), time.time()
        hits[ip] = [t for t in hits.get(ip, []) if now - t < 60] + [now]
        return len(hits[ip]) > 40

    def authed(self):
        if not ADMIN:
            self.send(503, "The results page is switched off until ADMIN_PASSWORD is set.", "text/plain")
            return False
        try:
            pw = base64.b64decode(self.headers.get("Authorization", "").split(" ", 1)[1]).decode().split(":", 1)[1]
        except Exception:
            pw = ""
        if hmac.compare_digest(pw.encode(), ADMIN.encode()):
            return True
        self.send(401, "Password needed.", "text/plain", [("WWW-Authenticate", 'Basic realm="RSVP results"')])
        return False

    def do_GET(self):
        if self.path == "/api/health":
            return self.send(200, {"ok": True})
        if self.path.startswith("/admin") and self.authed():
            if self.path == "/admin/export.csv":
                out = io.StringIO()
                w = csv.writer(out)
                rows = table()
                w.writerow(rows[0].keys() if rows else [])
                w.writerows([tuple(r) for r in rows])
                return self.send(200, "﻿" + out.getvalue(), "text/csv", [("Content-Disposition", "attachment; filename=rsvp.csv")])
            return self.send(200, admin_page(), "text/html")
        if not self.path.startswith("/admin"):
            self.send(404, {"error": "not found"})

    def do_POST(self):
        try:
            if self.path == "/admin/guests":
                if self.authed():
                    from urllib.parse import parse_qs
                    n = import_guests(parse_qs(self.body()).get("list", [""])[0])
                    self.send(200, admin_page("Guest list replaced: %d people." % n), "text/html")
                return
            if self.limited():
                return self.send(429, {"error": "slow down"})
            d = json.loads(self.body() or "{}")
            if self.path == "/api/lookup":
                return self.send(200, lookup(str(d.get("name", "")), str(d.get("surname", ""))))
            if self.path == "/api/rsvp":
                save(d)
                return self.send(200, {"ok": True})
            self.send(404, {"error": "not found"})
        except Exception as ex:
            self.send(400, {"error": type(ex).__name__})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    init()
    ThreadingHTTPServer(("0.0.0.0", 8000), H).serve_forever()
