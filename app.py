import sqlite3
import os
from datetime import date
from dotenv import load_dotenv


load_dotenv()

from flask import (
	Flask,
	render_template,
	request,
	redirect,
	session,
	flash
)

from werkzeug.security import (
	generate_password_hash,
	check_password_hash
)

# =====================================
# FLASK CONFIGURATION
# =====================================
import os

app = Flask(__name__)

app.secret_key = os.environ.get("FLASK_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is missing from .env")
app.config["PERMANENT_SESSION_LIFETIME"] = 1800
app.config["SESSION_REFRESH_EACH_REQUEST"] = True
# =====================================
# ADMIN LOGIN DETAILS
# =====================================

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

if not ADMIN_USERNAME or not ADMIN_PASSWORD:
    raise RuntimeError("Admin credentials missing from .env")

ADMIN_PASSWORD_HASH = generate_password_hash(ADMIN_PASSWORD)


# =====================================
# DATABASE CONNECTION
# =====================================

def get_db_connection():

	connection = sqlite3.connect("bookings.db")

	connection.row_factory = sqlite3.Row

	return connection

# =====================================
# DATABASE INITIALIZATION
# =====================================

def init_db():

	connection = get_db_connection()

	connection.execute("""
		CREATE TABLE IF NOT EXISTS bookings (

			id INTEGER PRIMARY KEY AUTOINCREMENT,

			name TEXT NOT NULL,

			phone TEXT NOT NULL,

			date TEXT NOT NULL,

			time TEXT NOT NULL,

			guests TEXT NOT NULL,

			status TEXT DEFAULT 'Pending'

		)
	""")

	# Check existing database columns

	columns = connection.execute(
		"PRAGMA table_info(bookings)"
	).fetchall()

	column_names = [
		column["name"] for column in columns
	]

	# Add status column if it doesn't exist

	if "status" not in column_names:

		connection.execute("""
			ALTER TABLE bookings
			ADD COLUMN status TEXT DEFAULT 'Pending'
		""")

	connection.commit()

	connection.close()

	print("Royal Bites database initialized successfully!")

init_db()

# =====================================
# CHECK ADMIN LOGIN
# =====================================

def admin_required():

	return session.get("admin_logged_in") is True

# =====================================
# HOME PAGE
# =====================================

@app.route("/")
def home():

	return render_template("index.html")

# =====================================
# CUSTOMER BOOKING
# =====================================

@app.route("/book", methods=["POST"])
def book():

    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    booking_date = request.form.get("date", "").strip()
    booking_time = request.form.get("time", "").strip()
    guests = request.form.get("guests", "").strip()

    # Validate customer name
    if not name or len(name) > 100:
        flash("Please enter a valid name.", "error")
        return redirect("/")

    # Validate phone number
    if not phone.isdigit() or len(phone) != 10:
        flash("Please enter a valid 10-digit phone number.", "error")
        return redirect("/")

    # Validate date
    try:
        selected_date = date.fromisoformat(booking_date)

        if selected_date < date.today():
            flash("Please select today or a future date.", "error")
            return redirect("/")

    except ValueError:
        flash("Please select a valid booking date.", "error")
        return redirect("/")

    # Validate time
    try:
        from datetime import time as datetime_time
        datetime_time.fromisoformat(booking_time)
    except ValueError:
        flash("Please select a valid booking time.", "error")
        return redirect("/")

    # Validate guests
    allowed_guests = ["1", "2", "3", "4", "5+"]

    if guests not in allowed_guests:
        flash("Please select the number of guests.", "error")
        return redirect("/")

    connection = get_db_connection()

    try:
        connection.execute("""
            INSERT INTO bookings
            (name, phone, date, time, guests)
            VALUES (?, ?, ?, ?, ?)
        """, (
            name,
            phone,
            booking_date,
            booking_time,
            guests
        ))

        connection.commit()

    finally:
        connection.close()

    flash(
        "Your table booking request has been received! Our team will contact you shortly.",
        "success"
    )

    return redirect("/")

# =====================================
# ADMIN LOGIN
# =====================================

@app.route("/login", methods=["GET", "POST"])
def login():

	if admin_required():

		return redirect("/admin")

	if request.method == "POST":

		username = request.form.get("username")

		password = request.form.get("password")

		if (
			username == ADMIN_USERNAME
			and check_password_hash(
				ADMIN_PASSWORD_HASH,
				password
			)
		):

			session.clear()

			session["admin_logged_in"] = True
			session.permanent = True

			return redirect("/admin")

		flash("Invalid username or password!")

	return render_template("login.html")

# =====================================
# ADMIN DASHBOARD
# =====================================

@app.route("/admin")
def admin():

	if not admin_required():

		return redirect("/login")

	connection = get_db_connection()

	# Get all bookings

	bookings = connection.execute("""
		SELECT * FROM bookings
		ORDER BY id DESC
	""").fetchall()

	# Total bookings

	total_bookings = connection.execute("""
		SELECT COUNT(*) FROM bookings
	""").fetchone()[0]

	# Today's bookings

	today = date.today().isoformat()

	today_bookings = connection.execute("""
		SELECT COUNT(*)
		FROM bookings
		WHERE date = ?
	""", (today,)).fetchone()[0]

	connection.close()

	return render_template(
		"admin.html",
		bookings=bookings,
		total_bookings=total_bookings,
		today_bookings=today_bookings
	)

# =====================================
# UPDATE BOOKING STATUS
# =====================================

@app.route("/update_status", methods=["POST"])
def update_status():

	if not admin_required():

		return redirect("/login")

	booking_id = request.form.get("booking_id")

	status = request.form.get("status")

	allowed_statuses = [
		"Pending",
		"Confirmed",
		"Cancelled"
	]

	if (
		not booking_id
		or not booking_id.isdigit()
		or status not in allowed_statuses
	):

		return "Invalid booking details", 400

	connection = get_db_connection()

	connection.execute("""
		UPDATE bookings

		SET status = ?

		WHERE id = ?

	""", (status, booking_id))

	connection.commit()

	connection.close()

	return redirect("/admin")

# =====================================
# DELETE BOOKING
# =====================================

@app.route("/delete_booking", methods=["POST"])
def delete_booking():

	if not admin_required():

		return redirect("/login")

	booking_id = request.form.get("booking_id")

	if not booking_id or not booking_id.isdigit():

		return "Invalid booking ID", 400

	connection = get_db_connection()

	connection.execute("""
		DELETE FROM bookings

		WHERE id = ?

	""", (booking_id,))

	connection.commit()

	connection.close()

	return redirect("/admin")

# =====================================
# ADMIN LOGOUT
# =====================================

@app.route("/logout")
def logout():

	session.clear()

	return redirect("/login")

# =====================================
# RUN APPLICATION
# =====================================

if __name__ == "__main__":

	app.run(debug=False)
