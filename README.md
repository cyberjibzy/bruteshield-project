# 🛡️ BruteShield — Multi-Tenant Brute Force Attack Detection SaaS

A centralized SaaS platform that ingests login events from **any live website**,
detects brute-force / credential-stuffing attacks in real time, and tells the
calling system whether to `ALLOW` or `BLOCK` the request.

Built with **Python + Flask + SQLite (SQLAlchemy)** on the backend and plain
**HTML / CSS / JavaScript + Chart.js** on the frontend.

---

## ✨ Features

- 🔐 User registration / login / logout (password hashing, session auth)
- 🌐 Multi-tenant: each user manages their own domains, each domain gets a unique API key
- 📡 Public ingestion endpoint: `POST /api/login_attempt`
- 🚨 Detection rule: **5 failed attempts within 60 seconds** → IP is blocked for 10 min
- 📊 Live dashboard with totals, time-series chart and distribution chart (auto-refreshes every 10s)
- 👑 Admin panel (the **first** registered user becomes admin) — view all users, domains and logs
- ⛔ Manual unblock for any blocked IP

---

## 📁 Project structure

```
project/
├── backend/
│   ├── app.py
│   ├── models.py
│   ├── detector.py
│   ├── config.py
│   ├── routes/
│   │   ├── auth.py
│   │   ├── api.py
│   │   └── dashboard.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── style.css
│   └── script.js
└── README.md
```

---

## 🚀 Installation & run

### 1. Clone / open the project in VS Code

### 2. Create a virtual environment and install dependencies

```bash
cd project/backend
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Run the server

```bash
python app.py
```

The server starts on **http://localhost:5000** and serves both the API and the
frontend (no separate frontend server is needed).

### 4. Open the app

Visit **http://localhost:5000** in your browser.

1. Click **Register** — the first account becomes the admin.
2. From the dashboard, **Add a domain** → you get an API key.
3. Plug that API key into your live website's login flow.

---

## 🔌 Integrating a live website

On every login attempt on your real website, send a request to BruteShield
**before** allowing the user in. Use the response to allow or block.

### Example — `curl`

```bash
curl -X POST http://localhost:5000/api/login_attempt \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","status":"failed","ip":"203.0.113.7"}'
```

Response:
```json
{ "action": "ALLOW" }
```
or
```json
{ "action": "BLOCK" }
```

### Example — Python (Flask / Django / FastAPI site)

```python
import requests

def check_login(username, password, request_ip):
    ok = verify_credentials(username, password)  # your existing logic
    status = "success" if ok else "failed"

    r = requests.post(
        "http://localhost:5000/api/login_attempt",
        headers={"X-API-Key": "YOUR_API_KEY"},
        json={"username": username, "status": status, "ip": request_ip},
        timeout=2,
    )
    if r.json().get("action") == "BLOCK":
        return "Too many failed attempts. Try again later."
    return "ok" if ok else "Invalid credentials"
```

### Example — Node.js / Express

```js
const res = await fetch("http://localhost:5000/api/login_attempt", {
  method: "POST",
  headers: { "X-API-Key": "YOUR_API_KEY", "Content-Type": "application/json" },
  body: JSON.stringify({ username, status: ok ? "success" : "failed", ip: req.ip })
});
const { action } = await res.json();
if (action === "BLOCK") return res.status(429).send("Blocked");
```

### Example — PHP

```php
$ch = curl_init("http://localhost:5000/api/login_attempt");
curl_setopt_array($ch, [
  CURLOPT_RETURNTRANSFER => true,
  CURLOPT_POST => true,
  CURLOPT_HTTPHEADER => ["X-API-Key: YOUR_API_KEY", "Content-Type: application/json"],
  CURLOPT_POSTFIELDS => json_encode([
    "username" => $username,
    "status"   => $ok ? "success" : "failed",
    "ip"       => $_SERVER['REMOTE_ADDR'],
  ]),
]);
$data = json_decode(curl_exec($ch), true);
if ($data["action"] === "BLOCK") { http_response_code(429); exit("Blocked"); }
```

---

## 🧪 Quick local test (simulate a brute-force attack)

```bash
for i in {1..6}; do
  curl -s -X POST http://localhost:5000/api/login_attempt \
    -H "X-API-Key: YOUR_API_KEY" \
    -H "Content-Type: application/json" \
    -d '{"username":"victim","status":"failed","ip":"1.2.3.4"}'
  echo
done
```

The first 4 calls return `{"action":"ALLOW"}`, the 5th triggers the rule and
the 6th returns `{"action":"BLOCK"}`. Refresh your dashboard to see the
attack live.

---

## ⚙️ Detection rules (configurable in `backend/config.py`)

| Setting              | Default | Description                              |
|----------------------|---------|------------------------------------------|
| `BF_WINDOW_SECONDS`  | 60      | Sliding window for failure counting      |
| `BF_MAX_FAILS`       | 5       | Failures within window → block           |
| `BF_BLOCK_DURATION`  | 600     | How long an IP stays blocked (seconds)   |

---

## 🧱 Tech stack

- **Backend:** Python, Flask, Flask-Login, Flask-SQLAlchemy, Flask-Cors, SQLite
- **Frontend:** HTML, CSS, JavaScript, Chart.js (CDN)
- **Database:** SQLite file (`backend/bruteforce.db`, auto-created)

---

## 🎓 Notes for a final-year cybersecurity project

- Passwords are hashed with `werkzeug.security` (PBKDF2).
- API keys are 48-char hex tokens generated with `secrets.token_hex`.
- Multi-tenant isolation is enforced on every dashboard query.
- The detection engine is a clean, swappable module (`detector.py`) — easy to
  extend with new rules (geo-IP, user-agent fingerprinting, ML, etc.).
