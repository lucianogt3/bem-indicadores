import sqlite3

con = sqlite3.connect("instance/app.db")
cur = con.cursor()

print("entries:", cur.execute("select count(*) from entries").fetchone())

rows = cur.execute("""
select id, date_ref, shift, sector_id, user_id, is_active, created_at
from entries
order by id desc
limit 5
""").fetchall()

print("last5:", rows)

con.close()
