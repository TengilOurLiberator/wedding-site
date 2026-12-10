# Wedding site

The website for Wendy & William's wedding, 3 July 2027.

- `site/index.html`: the whole site, one page.
- `api/server.py`: the RSVP collector. Looks up invitations, stores replies, and serves a password-protected results page at `/admin`. Python standard library only.
- `Caddyfile`, `docker-compose.yml`: how it runs on the server.

No guest names and no passwords live in this repository. The guest list is pasted in on `/admin` and stored on the server; the results password is the `ADMIN_PASSWORD` environment variable set in the hosting panel.
