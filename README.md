# Muscle Creations – Gym Management System

A web application for managing gym members, trainers, memberships, payments and attendance. It includes an admin dashboard and a REST API.

## Technology Stack

- Python and Flask
- MySQL
- HTML, CSS and Jinja2
- REST API (JSON)

## Features

- Admin login and logout
- Dashboard with membership, revenue and attendance summaries
- Member and trainer management
- Membership plans, renewals and expiry tracking
- Payment records and outstanding balances
- Daily attendance tracking
- REST API for managing records

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/chiragshetty6/gym-management-system.git
cd gym-management-system
```

### 2. Install dependencies

Install Python 3.10+ and MySQL Server 8.0.16+ first.

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Set up MySQL

Open MySQL Workbench and execute the entire `schema.sql` file. Then run the following as a MySQL administrator, replacing the example password with your own:

```sql
CREATE USER 'gym_app'@'localhost' IDENTIFIED BY 'your_password';
GRANT SELECT, INSERT, UPDATE, DELETE ON gym_management.* TO 'gym_app'@'localhost';
```

If the user already exists, use its existing password instead.

### 4. Create an admin account

In PowerShell, set your database password and create the application administrator:

```powershell
$env:DB_PASSWORD = "your_password"
.venv\Scripts\python.exe -m flask --app app create-admin
```

Follow the prompts to create a username and password (at least 8 characters).

## Run the Application

On Windows, double-click `run.bat`. Enter your MySQL password on the first launch.

Open http://127.0.0.1:5000/ and sign in with your admin account.

MySQL Server must be running. The launcher assumes the default local database settings and saves the database password in plaintext in the ignored `instance/database.env` file. Keep the `instance/` folder private. To change saved credentials, delete `instance/database.env` and launch again.

Alternatively, set the database password in PowerShell as above and run:

```powershell
.venv\Scripts\python.exe app.py
```

On macOS/Linux, use `python3 -m venv .venv`, `.venv/bin/python` instead of the Windows Python path, and `export DB_PASSWORD="your_password"` instead of the PowerShell command.

## Project Structure

```text
gym-management-system/
├── app.py
├── db.py
├── services.py
├── schema.sql
├── requirements.txt
├── launch.py
├── run.bat
├── templates/
├── static/
├── API_GUIDE.md
├── LEARNING_GUIDE.md
├── START_HERE.txt
├── .gitignore
└── README.md
```

## Documentation

- [REST API Guide](API_GUIDE.md)
- [Learning Guide](LEARNING_GUIDE.md)

This project is intended for local use and learning. Payments are recorded manually; no online payment gateway is integrated.
