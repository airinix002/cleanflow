# CleanFlow

CleanFlow is a bilingual cleaning company website with a server-side quote calculator, booking and a staff CRM. It uses FastAPI, SQLite, server-rendered HTML, CSS and vanilla JavaScript. Switch between Ukrainian and English from the site header.

## Portfolio walkthrough

1. Open **Services**, pick **Window cleaning** and follow the link to the calculator.
2. Select **Load CRM example**. The calculator will show three windows and the eco-products option for **₴2,160**. Try changing the quantity, then reload the example.
3. Select **Preview demo order**, then **See order #1 in the demo CRM**. The order row has the same total. Open **Show all orders** to filter by status or name.
4. Open **Overview** and select a column in the monthly chart to see the amount. Use **Clients** to browse the fictional client list.

Українською: «Послуги» → «Миття вікон» → «Завантажити приклад із CRM» → «Переглянути демозаявку» → «Переглянути замовлення №1 у демо CRM». Сума в усіх трьох місцях — **2 160 грн**.

## Run on macOS or Linux

Use Python 3.12. From the project directory, create a virtual environment and install the runtime packages.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Public demo mode

```sh
CLEANFLOW_MODE=demo python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. FastAPI creates `data/cleanflow-demo.sqlite3` with four services, six orders and three fictional clients. The order preview takes only the service, quantity and extras. The server supplies the fictional contact details and the CRM opens without an account. Each request opens SQLite read-only. To reset the examples, stop the service, move the demo database aside, and start the service again. `DEMO_DATABASE_PATH` can point to a different disposable file.

### Full local booking and staff mode

Start with an empty database and create an account at the terminal. The command prompts for a password and stores a salted hash. Use a unique password of at least 12 characters.

```sh
CLEANFLOW_MODE=local python -m app.accounts --role admin --email admin@cleanflow.invalid --name 'Local Admin'
CLEANFLOW_MODE=local python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In `/order`, calculate a quote and book a future time using fictional details. Sign in at `/login` with the account you created. In `/crm/orders`, find the order, compare its price with the calculation and confirmation, change its status, and log out. The same account command supports the `manager` and `client` roles.

| Role | Local access |
| --- | --- |
| Guest | Browse services, calculate a quote, submit an order |
| Client | Guest actions, API sign-in and sign-out, own session identity |
| Admin or manager | CRM orders, customer list, analytics and status updates |

Local mode uses `data/cleanflow-local.sqlite3` unless `DATABASE_PATH` is set. It starts with the catalog and no accounts or orders. Keep this mode on a trusted local network. Browser sessions are scoped to the tab and expire after 12 hours. The server stores token digests and revokes them at sign-out.

## Tests and dependency audit

```sh
python -m pip install -r requirements-test.txt
python -m pip check
python -m pytest -q
pipx run --spec pip-audit==2.10.1 pip-audit -r requirements-test.txt
```

GitHub Actions runs the tests and audit, builds the Docker image, and checks `/api/health`. Tests use separate temporary databases and generated passwords.

## Docker and Render

Use `docker compose up --build` to run the demo behind nginx at `http://127.0.0.1:8081`. The container defaults to demo mode and runs as an unprivileged user. It listens on `PORT` and uses a writable, disposable SQLite path. The build context allows the application source and static assets. Development files, test data, local SQLite files and secrets are excluded.

To deploy via the Render Dashboard, connect the GitHub repository as a **Blueprint** using `render.yaml`. It declares one Docker web service on **Free**, with HTTPS at Render’s edge, `/api/health` for readiness, and no persistent disk. Verify the plan is **Free** before deploying. The endpoint should return `{"status":"ok","app":"CleanFlow","mode":"demo"}`. On the free plan, SQLite may be recreated after restarts, redeploys or inactivity, and the first visit after inactivity may take about a minute. [Render Free instances](https://render.com/docs/free)

Opening `/api/orders` and `/api/analytics` in the demo shows sample data. Real booking and authentication endpoints reject public requests. Request limits apply per network peer and endpoint in the single web worker. Behind a proxy, visitors sharing a peer may also share the quota. Public API documentation is disabled. HTTPS, standard response headers and request validation are configured for the demo.

## Project layout

- `app/main.py` provides the REST API, SQLite setup, pricing and access control.
- `app/security.py` provides rate limits and HTTP headers.
- `app/accounts.py` creates local accounts interactively.
- `app/templates/` and `static/` provide the bilingual website and CRM.
- `tests/` covers pricing, booking, role permissions and public demo isolation.

Reviews and CRM examples are fictional. The cleaning illustrations are generated images. Telegram, email and SMS are currently disconnected. PostgreSQL migration and integration with external notifications are planned for a later stage.
