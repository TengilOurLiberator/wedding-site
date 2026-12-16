# Wedding site

The website for Wendy & William's wedding, 3 July 2027.

- `site/index.html`: the whole site, one page.
- `api/server.py`: the RSVP collector. Looks up invitations, stores replies, and serves a password-protected results page at `/admin`. Python standard library only.
- `Caddyfile`, `docker-compose.yml`: how it runs on the server.

No guest names and no passwords live in this repository. The guest list is pasted in on `/admin` and stored on the server; the results password is the `ADMIN_PASSWORD` environment variable set in the hosting panel.

## Daily RSVP email

On days with new replies, the server emails one summary around `DIGEST_HOUR_UTC` (default 7 = 08:00 in Malmö in winter). It sends through Gmail with an app password. Set these in the hosting panel, never in this repository: `SMTP_USER` (the Gmail address), `SMTP_PASS` (its 16-letter app password), `MAIL_TO` (comma-separated). `/admin` has a button that sends a test summary.

## Replies in Excel

`/admin/export.csv` (same password as `/admin`) has one row per guest: Grouping, Name, Surname, Child, PlusOne, Coming, Eats, CantHave, PlusOneName, Song, HotelTips, RepliedAt, AnsweredBy. In Excel: Data > Get Data > From Web, that address, Basic sign-in. Data > Refresh All updates it.
