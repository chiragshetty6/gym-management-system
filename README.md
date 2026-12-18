# Muscle Creations — Gym Management System

A beginner-friendly, local web application for managing a gym, built with Python, Flask, MySQL, HTML, CSS and Jinja2. It includes a JSON REST API alongside the browser interface.

**No JavaScript, PyTest, unittest, automated testing frameworks, Django, React or ORM.** Postman is not required.

## Features

- Admin login/logout with hashed passwords and session authentication
- Dashboard: total members, active memberships, current-month revenue, today's visits, upcoming expiries
- Members and trainers: create, view, edit, search and delete
- Plans: create, view, edit, search and delete
- Memberships: enroll members, renew, calculate expiry, freeze the original fee, view current status, search and delete unlinked records
- Payments: record cash/UPI/card/bank transfer payments, partial payments and outstanding balance
- Attendance: record one visit per member per day, only during a valid membership
- REST API: list, create, retrieve, update and delete records as appropriate

This is a single-gym, administrator-only educational application. All sample currency is Indian rupees (INR); payment recording is bookkeeping, not online payment processing.

## 1. Install the software

You need:

- Python 3.10 or newer (3.12 recommended)
- MySQL Server 8.0.16 or newer (8.x recommended), running on your computer
- MySQL Workbench or the MySQL command-line client
- A code editor such as VS Code

Python and MySQL have to be installed separately. Python libraries cannot replace the MySQL server.

## 2. Extract and open the project

Extract the ZIP file. Open the **gym_management** folder in VS Code. Open a terminal in that folder, which contains `app.py` and `requirements.txt`.

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

If `python` is not found on Windows, try `py -3` instead for the first command. The virtual environment keeps the project's dependencies separate. These commands directly use its Python, so activation is not necessary.

The two direct dependencies are Flask (web framework) and MySQL Connector/Python (database connection).

## 3. Set up MySQL

Start MySQL Server. Open MySQL Workbench, connect with your existing administrative account, open **schema.sql** and execute the entire script (the lightning bolt button to run all statements). This creates the database and its seven tables. It does not create any sample records or overwrite existing records.

Alternatively, in a command shell that supports input redirection:

```bash
mysql -u root -p < schema.sql
```

If PowerShell does not support this redirection, open the MySQL shell using `mysql -u root -p` and run `SOURCE C:/your/path/gym_management/schema.sql;` or use Workbench.

In Workbench (or the MySQL shell), run this as a MySQL administrator. Replace the example password with a strong password of your own, and remember it.

```sql
CREATE USER 'gym_app'@'localhost' IDENTIFIED BY 'replace_with_your_own_password';
GRANT SELECT, INSERT, UPDATE, DELETE ON gym_management.* TO 'gym_app'@'localhost';
```

If the user already exists, do not recreate it; use the known password or change it explicitly in MySQL. This account can access the gym database but cannot create users or manage other databases.

## 4. Configure the database connection

In the **same terminal** where you will run the app, set the password from Step 3. Do not paste the MySQL root password into the source code.

Windows (PowerShell):

```powershell
$env:DB_HOST = "127.0.0.1"
$env:DB_USER = "gym_app"
$env:DB_PASSWORD = "replace_with_your_own_password"
$env:DB_NAME = "gym_management"
```

macOS / Linux:

```bash
export DB_HOST="127.0.0.1"
export DB_USER="gym_app"
export DB_PASSWORD="replace_with_your_own_password"
export DB_NAME="gym_management"
```

If you used a non-default MySQL port, additionally set DB_PORT. The default is 3306. These environment variables must be set again in a new terminal. Make sure the password matches the MySQL account password. Keep your actual credentials out of published repositories, screenshots and shared ZIP files.

## 5. Create an administrator

This is the login account for the Gym Management System, not the MySQL account.

Windows:

```powershell
.venv\Scripts\python.exe -m flask --app app create-admin
```

macOS / Linux:

```bash
.venv/bin/python -m flask --app app create-admin
```

Enter a username (for example, admin), an original password of at least 8 characters, and repeat the password when prompted. Passwords are not displayed while typing. There is no default admin password.

## 6. Launch the application

Windows:

```powershell
.venv\Scripts\python.exe app.py
```

macOS / Linux:

```bash
.venv/bin/python app.py
```

Open **http://127.0.0.1:5000/** in your browser and sign in with the account from Step 5. Keep the terminal open while using the app. Press Ctrl+C when finished.

Once set up, later launches only require setting the environment variables in Step 4 and running Step 6. You do not need to recreate the database or administrator every time.

## 7. Use the system in this order

1. Trainers → Add trainer. Example: Asha, 9000000001, Strength training.
2. Members → Add member. Example: Ravi, ravi@example.com, 9000000002. Optionally assign Asha.
3. Membership plans → Add plan. Example: Monthly, 30 days, ₹1500.
4. Memberships → New / renew membership. Choose Ravi, Monthly, and today's date. The app derives the fee and inclusive expiry date.
5. Payments → Add payment. Choose Ravi's membership and record an amount such as ₹1000, paid today via UPI. The balance becomes ₹500.
6. Attendance → Add attendance entry. Choose Ravi and today's date.
7. Open Overview. See the updated membership, revenue and attendance figures.

Use fictional data while learning. To renew, add a new membership with a start date after the previous membership's expiry. No duplicate or overlapping period is allowed.

## Troubleshooting

| Problem | What to do |
|---|---|
| Python command not found | Install Python, enable its PATH option, reopen the terminal. |
| No module named flask or mysql | Run the Step 2 installation command; then launch using that same virtual environment's Python. |
| Access denied for MySQL user | Check the password, host and grants from Steps 3–4. |
| Cannot connect to MySQL server | Start MySQL and check host/port. |
| Unknown database or table | Run the complete schema.sql script on the same MySQL server. |
| Port 5000 in use | Run the virtual environment's Python with `-m flask --app app run --port 5001` and visit port 5001. |
| No choices in a form | Add the prerequisite member, plan, trainer or membership first. |
| Invalid CSRF token | Refresh the page or log in again; for API calls follow API_GUIDE.md. |
| Deletion blocked | Related records exist. Preserve history rather than deleting records casually. |
| Invalid membership overlap or overpayment | Adjust the membership start date or payment amount. |

## Project files

```text
gym_management/
├── app.py             Flask routes, login, sessions and REST API
├── db.py              MySQL connection and SQL helpers
├── services.py        Validation, SQL queries and business logic
├── schema.sql         Database and table definitions
├── requirements.txt   Required Python packages
├── templates/         HTML pages with Jinja2 template syntax
├── static/style.css   Entire visual style; no JavaScript
├── README.md          This installation and usage guide
├── API_GUIDE.md       JSON API reference
└── LEARNING_GUIDE.md  Code walkthrough and interview preparation
```

## Scope and limitations

- The application is intended for local learning. It is not configured for public production hosting.
- It records payments; it does not transfer money, handle card details or integrate with a payment gateway.
- Membership terms are immutable; to renew, create a new period. The original duration and fee are reflected in saved expiry and fee even after a plan changes price or duration. Renaming a plan changes its displayed name.
- Members, plans, and trainers cannot be deleted while referenced by related records. Memberships with payments or attendance cannot be deleted. There is no soft deletion or audit trail.
- Search is performed on a small result set in Python; add database-side search and pagination for large deployments.
- Use matching local date settings for the app and MySQL server. No automated notifications are sent.
- API and browser authentication use a signed Flask session cookie, with CSRF protection for writes. Public deployments need HTTPS, rate limiting, a production WSGI server, stronger session/account management, backups and security review.
- No testing frameworks or automated test scripts are included. The Python source was syntax-checked and Flask successfully loaded the routes and Jinja2 templates; end-to-end operation requires a live Flask/MySQL installation and was not verified in the creation environment.
