# Learn the Gym Management System — Interview preparation

## 1. Understand the problem first

A gym needs to know who its members are, what membership they bought, whether their membership is valid today, how much they paid and when they visited. The administrator manages those records from one place instead of multiple paper registers.

This project solves that problem using a browser-based application. It includes an API so another client could access the same data, for example a mobile application in the future.

## 2. Technology roles

| Technology | Its job here |
|---|---|
| Python | Processes data and implements the business rules |
| Flask | Maps URLs and HTTP methods to Python functions |
| MySQL | Permanently stores related structured records |
| MySQL Connector/Python | Allows Python to execute SQL statements |
| HTML | Defines the forms, headings, lists and tables |
| CSS | Styles the web interface |
| Jinja2 | Fills HTML templates with data on the server |
| REST APIs | Exposes data operations as JSON HTTP endpoints |

You do not need JavaScript. When a user submits a form, the browser sends the values to Flask. Flask generates an updated HTML page or redirects to another page. The browser displays it naturally.

## 3. Architecture: three layers

```text
   Browser (HTML forms / HTML pages)       API client (JSON)
                    |                          |
                    +---------- HTTP ----------+
                               |
                            app.py
                   Flask routes and authentication
                               |
                          services.py
                    validation and business rules
                               |
                             db.py
                   MySQL Connector / SQL queries
                               |
                         MySQL database
```

The important idea is that web pages and REST APIs share one business layer. There is no separate implementation of the payment rule for HTML and JSON.

## 4. Database structure and relationships

| Table | Main columns | Purpose |
|---|---|---|
| admins | id, username, password_hash | Login accounts |
| trainers | id, name, phone, specialization | Trainer directory |
| members | id, name, email, phone, join_date, trainer_id | Member profile |
| plans | id, name, duration_days, price | Types of membership available |
| memberships | id, member_id, plan_id, start_date, end_date, fee | Actual purchased membership period |
| payments | id, membership_id, amount, payment_date, method | Payment records |
| attendance | id, member_id, visit_date | Daily visit records |

```text
trainers     1  --------  many members    (trainer is optional for a member)
members      1  --------  many memberships
plans        1  --------  many memberships
memberships  1  --------  many payments
members      1  --------  many attendance entries
admins      independently handles application login
```

Definitions to know:

- A **primary key** uniquely identifies a record. Every table has an auto-incrementing integer id.
- A **foreign key** connects records. memberships.member_id references members.id.
- **UNIQUE** prevents duplicates. Example: a combination of member_id and visit_date in attendance must be unique.
- **NOT NULL** requires a value.
- A **CHECK** constraint restricts allowed values. The plan price must be positive.
- A **JOIN** combines data from related tables. A membership list shows the member and plan names even though memberships stores their IDs.
- **ON DELETE RESTRICT** prevents deleting a parent record when related records still exist.

The plans and memberships tables are separate because a plan describes an offering, while a membership describes a particular purchase. The membership stores the fee and dates at the time of purchase. Editing a plan's price does not change money already owed on an older membership.

## 5. Read the source files in this order

### Step A — schema.sql

Start here. Read the CREATE TABLE statements and identify primary keys and foreign keys. When you run the script, MySQL creates the empty database and tables.

### Step B — db.py

The database connection is created in get_db(). It reads environment variables, connects to MySQL, and keeps the connection in Flask's g object for the duration of a request.

```python
def query(sql, params=(), *, one=False):
    cursor = get_db().cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchone() if one else cursor.fetchall()
    finally:
        cursor.close()
```

- dictionary=True lets us retrieve a row as a dictionary with column names.
- execute sends the SQL command and its separate parameter values to MySQL.
- fetchone returns one record; fetchall returns a list of records.
- finally closes the cursor even when an error occurs.
- close_db releases the connection when Flask finishes the request.

Writing to MySQL also requires commit() to persist the transaction. The application uses rollback() when a handled operation fails.

### Step C — services.py

This file contains a RESOURCES dictionary that describes the six record categories. Each entry declares the fields, table headings, and fixed SELECT query. The dictionary is shared by the page and API routes so we do not need to write six nearly identical HTML forms.

The validate() function checks required fields, dates, numbers, selectable IDs, and lengths on the server. Browser-required fields help users fill forms, but they do not replace backend validation.

The save_row() function uses validated values to insert or update a record. It also carries out gym-specific business rules:
- No overlapping periods for the same member.
- End date = start date + duration in days − 1.
- Payment amount cannot exceed the remaining membership fee.
- Attendance is limited to valid membership periods and one record per member per day.
- Current membership status is derived from dates: Upcoming, Active or Expired.

For example, the overlap check uses start_date <= new_end_date AND end_date >= new_start_date. A membership valid from January 1 to January 30 overlaps January 30 to February 28, but not January 31 to March 1.

The app stores money as MySQL DECIMAL and uses Python Decimal for calculations instead of binary floating-point numbers.

### Step D — app.py

This is the main Flask application. A Flask route associates a URL and optional HTTP method with a Python function.

```python
@app.get("/")
@login_required
def home():
    stats, expiring = services.dashboard()
    return render_template("dashboard.html", stats=stats, expiring=expiring)
```

Here:
1. @app.get("/") registers the homepage.
2. @login_required ensures that an administrator is signed in.
3. services.dashboard() runs the SQL used to calculate dashboard counters.
4. render_template passes the results into the Jinja2 template.
5. Flask sends the generated HTML to the browser.

Routes like /members and /trainers are handled by the reusable records(resource) function. resource_config() checks the resource name against a fixed dictionary. This is important because users must not be allowed to choose arbitrary SQL table names.

For a form submission, a POST request carries form values; request.form provides those values. The view calls services.save_row(), then uses redirect() to display the record list. This POST/Redirect/GET approach avoids accidentally repeating the submission on a simple browser refresh.

For a JSON API request, request.get_json() reads the JSON object and jsonify() returns a JSON response. We reuse the same save_row() and list_rows() functions.

### Step E — templates/

base.html defines the shared layout, navigation and message area. The other pages extend it. For example:

```html
{% extends 'base.html' %}
{% block content %}
  <h1>Members</h1>
{% endblock %}
```

Jinja2 uses {{ variable }} for output and {% ... %} for instructions such as loops and conditions. Jinja2 runs on the server; it is not JavaScript.

records.html uses a loop to generate rows and columns from the resource configuration. form.html uses that same configuration to create input fields. dashboard.html displays real database results, not hard-coded numbers.

### Step F — static/style.css

CSS defines page layout, colors, spacing, text sizes, buttons and responsive behavior. Media queries make the dashboard and navigation more usable on narrower screens. No JavaScript file is necessary.

## 6. Follow one operation: add a member

1. The user clicks Add member on /members.
2. Browser makes a GET request to /members/new.
3. record_form() returns form.html with the member field definitions.
4. User enters name, email, phone, join date and an optional trainer.
5. Browser POSTs the form back to /members/new.
6. Flask checks authentication and CSRF protection.
7. save_row("members", values) validates the supplied information.
8. MySQL Connector executes an INSERT statement with placeholders for values.
9. MySQL creates a row and generates its ID; commit() persists it.
10. Flask redirects to /members, which executes a SELECT and renders the current list.

Similar operations work for trainers, plans, payments and attendance. The exact same save logic is used when a client sends POST /api/members with JSON.

## 7. CRUD and REST API concepts

CRUD stands for Create, Read, Update and Delete.

| CRUD | SQL | API HTTP method | Example |
|---|---|---|---|
| Create | INSERT | POST | POST /api/members |
| Read | SELECT | GET | GET /api/members/1 |
| Update | UPDATE | PUT | PUT /api/members/1 |
| Delete | DELETE | DELETE | DELETE /api/members/1 |

Do not confuse the API with a database: the API is the interface. The database is the persistent storage. Flask receives requests, applies business rules and communicates with MySQL.

Browser forms use GET to load pages and POST for changes because ordinary HTML forms support GET and POST directly. The separate JSON REST API exposes PUT and DELETE methods. Membership terms are not editable by design; enroll or renew using POST.

## 8. Login and security concepts

- The CLI command create-admin hashes a password using Werkzeug's password hashing functions. The database stores the hash, not the plaintext.
- During login, Flask queries by username and check_password_hash() verifies the password.
- After successful login, Flask stores the admin ID and username in a signed session cookie. Signed cookies prevent undetected modification; they are not encrypted, so no password or confidential data is stored in them.
- The login_required decorator prevents unauthenticated access to application routes.
- CSRF tokens protect write requests, including login and logout. HTML forms carry hidden tokens; APIs send their tokens in a request header.
- SQL placeholders (%s) separate user-provided values from SQL commands. They help prevent SQL injection. SQL table and column names are chosen only from trusted program definitions.
- Jinja2 autoescapes HTML output by default to avoid interpreting user-entered text as markup.
- Database constraints protect relationships even if input validation is bypassed.
- The database app account gets only the privileges necessary for this project.

Explain these as the actual safeguards included in the learning project, not a claim that the app is production-secure.

## 9. Prepare a simple interview explanation

**Example 45-second answer (adapt it to your own understanding):**

"I built a Gym Management System using Python, Flask and MySQL, with HTML and CSS for the interface. It helps an administrator manage members, trainers, membership plans, payments and attendance. I used a relational database with primary and foreign keys and implemented CRUD operations through both web pages and JSON REST APIs. The project automatically calculates membership expiry dates, prevents overlapping renewals and overpayments, and shows gym metrics on the dashboard. I separated database access, business logic and Flask routes so they are easier to understand and maintain."

Only say that you personally developed modules after you have worked through and understood them.

## 10. Common fresher interview questions

**Why Flask instead of Django?**  
Flask provides a small web application framework that makes routes, requests and responses easy to understand. I wanted direct SQL and a simple project with few dependencies. Django includes more features and a predefined structure, which can also be useful.

**Why MySQL?**  
The data has clear relationships. MySQL provides foreign keys, transaction support, SQL joins, and constraints for structured records.

**What is a virtual environment?**  
An isolated Python environment containing project dependencies. It helps avoid conflicts with other projects.

**What is a route?**  
A mapping from a URL and HTTP method to a Python function that handles a request.

**GET versus POST?**  
GET retrieves information. POST sends information to create a record or perform an operation. The project uses POST for submitted browser forms.

**What is JSON?**  
A text data format for sending objects and arrays between applications. The API sends JSON instead of HTML.

**What is Jinja2?**  
A server-side template engine that generates HTML dynamically from Python data.

**What is a primary key and foreign key?**  
A primary key uniquely identifies a table row; a foreign key refers to an existing row in another table.

**Why separate plans and memberships?**  
A plan is a reusable offering; each membership is a purchase of one plan by one member for a specific period. Separating them supports renewals and historical fees.

**How do you calculate expiry?**  
The duration and start date determine an inclusive end date: start_date + duration_days - 1. A membership is active if today is between the start and end date, inclusive.

**How do you prevent overpayment?**  
Read the membership's fixed fee, add existing payments (excluding the edited record if applicable), and reject any new total above the fee. Lock the membership row while updating to serialize cooperating payment operations.

**Why use Decimal instead of float for money?**  
Decimal represents base-10 currency amounts accurately. A binary floating-point number can introduce rounding differences.

**What is a transaction?**  
A group of database operations whose changes are persisted with commit or undone with rollback. The app locks relevant rows during membership and payment changes.

**How do you prevent duplicate attendance?**  
The server checks the membership dates and a UNIQUE(member_id, visit_date) constraint prevents two attendance records for the same member and date.

**How do you prevent SQL injection?**  
Use parameterized SQL for all user-provided values and use a predefined mapping for SQL identifiers. Never concatenate raw user values into SQL.

**How does authentication work?**  
The CLI creates an administrator with a hashed password. A successful login sets a signed session cookie. Protected routes use a decorator to check the session.

**What happens if the database is unavailable?**  
Flask returns a friendly error message (JSON on API requests) instead of sending the database exception to users. The error is logged on the server.

**What would you improve?**  
Add pagination and more efficient database-side search, role-based access, audit logs, secure production deployment, and optional membership reminders. These are future improvements, not features claimed to exist today.

## 11. Your study roadmap

- Day 1: Install Python and MySQL; understand tables, SQL and relationships.
- Day 2: Read db.py and app.py; understand basic Flask request and response flow.
- Day 3: Learn the member module, HTML forms and CRUD.
- Day 4: Study memberships, payments and attendance rules.
- Day 5: Learn JSON and the REST API endpoints; use the browser to view GET endpoints when signed in.
- Day 6: Review authentication, the dashboard queries and important constraints.
- Day 7: Explain the project in your own words and demonstrate the flow on your own machine.

There is no need to learn PyTest, automated testing or JavaScript to complete this project.
