# Ludo


## Run

```bash
cd backend && pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser        # phone number as the username (254712345678)
daphne -p 8000 config.asgi:application  # single process: live rooms are held in memory (and persisted)

cd frontend && npm install && npm run dev   # http://localhost:5173, proxies /api /admin /ws to :8000
```

Tests: `cd backend && python manage.py test` (112 tests: rules, ledger races, security, performance, websocket flows, restart restore, M-Pesa SMS parsing, deposits by code, withdrawals).

Optional Redis: `REDIS_URL=redis://localhost:6379/0` switches the channel layer to Redis and mirrors room state there (the database stays the record; the newer copy wins on boot).
Settings worth knowing: `SIGNUP_COINS` (free coins on register), `COIN_PRICE_KES`, `BUY_LIMITS`, `WITHDRAW` (limits and fee, see below), and the `LUDO` dict (stakes, quick length, turn timeout, disconnect grace, rake).

## Coins and games

* Everyone gets `SIGNUP_COINS` on register. **Coins are only shown on the Profile page**, never in the game.
* **Stake**: pick Free or 1/2/5/10 coins in the lobby, or create a private room with any stake and share its code or link. A room starts when it is full; no bots unless someone disconnects.
* Stakes move into a per-match escrow account when you join (refunded if you leave before the start or the room is cancelled). The winner takes the whole pot, e.g. 4 players at 1 coin: winner receives 4 (net +3). A quick-match tie splits the pot. `RAKE_PERCENT` (default 0) can pay the house.
* **Free** games touch no coins and add no points.
* **Buy coins**: Profile → Deposit creates a *pending* request priced at `COIN_PRICE_KES` per coin (legs recorded, balances untouched). The player sends that amount by M-Pesa and submits the transaction code. The phone forwards the M-Pesa SMS to `phone_inbox`, which stores a `MpesaSendMoneyCallback`; the coins are credited when the code and the SMS meet, in either order:
  * the sender in the SMS (`0742***882`) is compared with a mask of the submitting player's own number, so nobody can use somebody else's code; the amount must equal the request's price; a code works once (the SMS is linked one-to-one to the request).
  * Anything the checks refuse stays pending, and **Admin → Buy requests → Mark selected pending purchases as complete** still works as a manual fallback. Only the first decision wins, so double clicks, two admins or an SMS racing an admin cannot credit twice.
* **Withdraw**: Profile → Withdraw. The requested coins move from the player's `user:<id>` account into their `withdraw:<id>` account (*awaiting payment*): they cannot be staked or withdrawn again. The fee is only taken when we pay.
  * **Paid**: when we send the money, M-Pesa texts the phone "Ksh470.00 sent to NAME 0742123882 …". `ledger.services.complete_withdrawal(callback)` checks the number is a registered player's, that the player has a withdrawal awaiting payment for exactly that amount, and that the SMS is not older than the request; it links the SMS to the request and pays out (coins leave the platform, the fee goes to `house`). Masked numbers never complete a withdrawal.
  * **Returned**: **Admin → Withdraw requests → Return the coins…** gives every coin back, fee included. *Mark as paid* is there for money you sent by other means. Same first-decision-wins rule.
  * **Settings** (`WITHDRAW`): `MIN`, `MAX` (per request), `DAILY_MAX` (rolling 24 h, paid and awaiting requests count, returned ones do not), `MAX_PENDING`, `FEE_PERCENT` (rounded up to a whole coin) and `FEE_MIN`. `GET /api/terms` serves them (public), and the **Terms & conditions** page (`/terms`, linked from the Withdraw tab) and the withdraw form read everything from there.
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
