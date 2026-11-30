# Ludo


## Run

```bash
cd backend && pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser        # phone number as the username (254712345678)
daphne -p 8000 config.asgi:application  # single process: live rooms are held in memory (and persisted)

cd frontend && npm install && npm run dev   # http://localhost:5173, proxies /api /admin /ws to :8000
```

Tests: `cd backend && python manage.py test` (41 tests: rules, ledger races, security, performance, websocket flows, restart restore).

Optional Redis: `REDIS_URL=redis://localhost:6379/0` switches the channel layer to Redis and mirrors room state there (the database stays the record; the newer copy wins on boot).
Settings worth knowing: `SIGNUP_COINS` (free coins on register), `COIN_PRICE_KES`, `BUY_LIMITS`, and the `LUDO` dict (stakes, quick length, turn timeout, disconnect grace, rake).

## Coins and games

* Everyone gets `SIGNUP_COINS` on register. **Coins are only shown on the Profile page**, never in the game.
* **Stake**: pick Free or 1/2/5/10 coins in the lobby, or create a private room with any stake and share its code or link. A room starts when it is full; no bots unless someone disconnects.
* Stakes move into a per-match escrow account when you join (refunded if you leave before the start or the room is cancelled). The winner takes the whole pot, e.g. 4 players at 1 coin: winner receives 4 (net +3). A quick-match tie splits the pot. `RAKE_PERCENT` (default 0) can pay the house.
* **Free** games touch no coins and add no points.
* **Buy coins**: Profile → Request coins creates a *pending* transaction (legs recorded, balances untouched). An admin opens **Admin → Buy requests**, picks rows and runs *Mark selected pending purchases as complete* (or reject). Only the first decision wins, so double clicks and two admins cannot credit twice.
* Every money movement is a balanced double-entry transaction with an idempotency key. Account balances are cached and updated by single conditional `UPDATE`s, so they cannot overdraw even under concurrent requests (tested with threads).

## Game rules and behaviour

* **Classic**: first to bring all four pieces home wins. **Quick**: 5 minutes of played time (a countdown shows), highest progress % wins.
* Safe cells (stars and start cells), exact roll to finish, 6 to leave the yard, extra roll on 6 / capture / home, three sixes lose the turn.
* **Capture**: the capturing pawn walks normally first, then the captured pawn flies home over ~2.6 s.
* **Dice**: 3D, in the current player's colour. Drag and fling it; it bounces off the table edges, slides clear of the path and stops on the server's number. It stays where it landed until the next player (after a one second pause) shakes it. Bots and remote players throw it too.
* **Only move**: played automatically. **Turn timer** (green ring around the yard, default 15 s): after it the server plays for you.
* **Disconnect**: a red ring fills around your yard for 6 s, then a bot covers the seat (avatar gets an Android icon) until you return. Reloading resumes your seat from the cookie session. If only **one real player** is connected the game **pauses** (no bot-vs-bot); after 120 s the lone player wins by forfeit; nobody for 10 min cancels and refunds.
* **Persistence**: every room is saved to the database (and Redis if configured). After a restart rooms are restored when the first player connects; players get the usual grace period to reconnect.
* Sparkling stars when a pawn reaches a safe cell or home. Sounds (turn, roll, move, cut, star, win) are synthesised, toggle with the speaker button.
* **Chat** (per room): quick phrases, choose Everyone or one player, typing indicator, optional speech bubbles over the player (3 to 6 s). **Reactions**: tap an emoji, choose Everyone or one player; it pops up opposite the target's avatar. Bots never chat.
* **Stats** button: how often each player rolled each number.
* **My bot**: write weighted rules (capture, reach home, leave yard, avoid danger...) or paste them as JSON. It runs in your own browser tab, so keep the game open.

### Reactions (Noto animated emoji)
Download the ones you want from <https://googlefonts.github.io/noto-emoji-animation/> as WebP into `frontend/public/reactions/` and list their codes in `manifest.json`. Missing files fall back to Google's CDN, then to the plain emoji.

## Honest notes

* Websocket frames are binary msgpack, so payloads are not readable in the DevTools network tab. That hides, it does not secure: anyone can decode msgpack. The protection is that the server rolls the dice, validates every move and never sends hidden information.
* Race tests run on SQLite (which serialises writers). The logic relies on atomic conditional updates, which behave the same on PostgreSQL; use PostgreSQL in production and rerun the tests there.
* Live rooms are in one process. To scale to several workers, move `ROOMS`/`WHERE` to Redis; the persistence layer already stores everything needed.
* Set `SECRET_KEY`, `DEBUG=0`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` for production, and serve the built frontend behind the same origin as `/api` and `/ws`.
