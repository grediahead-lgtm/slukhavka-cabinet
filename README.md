# slukhavka-cabinet

A small mobile client cabinet for a phone answering assistant. A business owner opens it on the phone and sees:

- **Calls** — time, number, short summary, a Lead / Spam / Other label, a filter, and buttons to re-label a call.
- **Leads** — calls marked as leads, with a "done" switch.
- **Settings** — assistant on/off, greeting text, working hours and days.
- **Login by a one-time code** (no passwords). The session lasts 30 days.

It installs to the home screen as a PWA (manifest + service worker). The interface is in Ukrainian.

Python 3.9+, standard library only, no dependencies.

## Quick start

```bash
PYTHONPATH=src python3 -m slukhavka_cabinet 8787
```

Open `http://localhost:8787/?code=DEMO-4821`. The demo code works once per server run; restart the server to use it again.

Data comes from `src/slukhavka_cabinet/data/seed.json` (eight made-up calls to a made-up tyre shop, fake phone numbers). Changes are written to `data/db.json`, or to the path in the `SLUKHAVKA_DB` environment variable.

## API

| Method | Path | Body | Answer |
|---|---|---|---|
| POST | `/api/login` | `{"code": "DEMO-4821"}` | `{"token": ...}` or 403 |
| GET | `/api/me` | — | name and settings |
| GET | `/api/calls` | — | all calls |
| GET | `/api/leads` | — | calls with `kind == "lead"` |
| POST | `/api/call` | `{"id", "kind"?, "done"?}` | `{"ok": true}`; 400 on a bad value, 404 on an unknown id |
| POST | `/api/settings` | any of `enabled`, `greeting`, `hours`, `notify` | saved settings; 400 names the bad field |

Every call except login needs `Authorization: Bearer <token>`. Bodies over 16 KB or not a JSON object get 400.

## Tests

```bash
python3 -m unittest discover -s tests
```

The tests start the server on a free local port and check login, one-time codes, session expiry, input validation and saving.

## Limits (read this)

- **Prototype on mock data.** It is not connected to a real telephony provider, n8n or Telegram. The places to connect are `Store.load/save` (calls) and the settings handler (push the greeting to the voice assistant).
- Login codes are a fixed dictionary in code; in production a backend would generate them and send them to the owner.
- Sessions live in memory and are lost on restart. One JSON file is the storage; this is fine for a demo, not for many clients.
- It listens on `127.0.0.1` only and has no HTTPS. Put it behind a proper reverse proxy before any real use.
- Checked by hand in a mobile viewport (375×812); not tested with real customers.

## License

MIT, see [LICENSE](LICENSE).

---

## Українською

Мобільний кабінет клієнта для голосового помічника, що відповідає на дзвінки: список дзвінків з коротким змістом, заявки, позначки «лід / спам», налаштування привітання та графіка. Вхід за одноразовим кодом, встановлюється на екран телефону (PWA). Це прототип на вигаданих даних: реальна телефонія, n8n і Telegram не підключені. Лише стандартна бібліотека Python.
