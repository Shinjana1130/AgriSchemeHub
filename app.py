import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Response
import csv
from io import StringIO


app = Flask(__name__)
app.secret_key = "agri_scheme_secret_key"

DB_NAME = "database.db"
UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# ✅ Initialize DB Tables
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    # ✅ Users table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    # ✅ Schemes table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS schemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            state TEXT NOT NULL,
            description TEXT NOT NULL,
            eligibility TEXT NOT NULL,
            benefits TEXT NOT NULL,
            documents TEXT NOT NULL,
            last_date TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ✅ Applications table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            scheme_id INTEGER NOT NULL,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,

            aadhaar_file TEXT,
            land_file TEXT,
            bank_file TEXT,
            photo_file TEXT,

            status TEXT DEFAULT 'Pending',
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (scheme_id) REFERENCES schemes(id)
        )
    """)

    # ✅ Admins table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    # ✅ Notifications table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        message TEXT NOT NULL,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
""")


    conn.commit()
    conn.close()


# ✅ Insert sample schemes (only once)
def insert_sample_schemes():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM schemes")
    count = cur.fetchone()[0]

    if count == 0:
        schemes_data = [
            (
                "PM-KISAN",
                "Income Support",
                "All India",
                "Provides ₹6000 per year to eligible farmer families.",
                "Farmers with valid land records.",
                "₹2000 in 3 installments every year.",
                "Aadhaar, Bank passbook, Land documents",
                "Open"
            ),
            (
                "Pradhan Mantri Fasal Bima Yojana (PMFBY)",
                "Insurance",
                "All India",
                "Crop insurance scheme to support farmers in case of crop loss.",
                "Farmers growing notified crops in notified areas.",
                "Insurance coverage against crop loss due to natural calamities.",
                "Aadhaar, Bank details, Land documents",
                "Season based"
            ),
            (
                "Kisan Credit Card (KCC)",
                "Loan",
                "All India",
                "Provides affordable credit to farmers for cultivation and other needs.",
                "Farmers with agriculture land and income proof.",
                "Low interest loan and flexible repayment.",
                "Aadhaar, PAN, Land proof, Passport photo",
                "Open"
            )
        ]

        cur.executemany("""
            INSERT INTO schemes (title, category, state, description, eligibility, benefits, documents, last_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, schemes_data)

    conn.commit()
    conn.close()


# ✅ Insert default admin (only once)
def insert_default_admin():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM admins")
    count = cur.fetchone()[0]

    if count == 0:
        cur.execute("""
            INSERT INTO admins (email, password)
            VALUES (?, ?)
        """, ("admin@gmail.com", generate_password_hash("admin123")))

    conn.commit()
    conn.close()


# ✅ Run DB setup
init_db()
insert_sample_schemes()
insert_default_admin()


# ✅ Home
@app.route("/")
def index():
    return render_template("index.html")


# ✅ Register
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        try:
            conn = sqlite3.connect(DB_NAME)
            cur = conn.cursor()
            cur.execute("INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                        (name, email, hashed_password))
            conn.commit()
            conn.close()

            flash("✅ Account created successfully! Please login.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("❌ Email already exists! Try a different email.", "danger")

    return render_template("register.html")


# ✅ Login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("SELECT id, name, email, password FROM users WHERE email=?", (email,))
        user = cur.fetchone()
        conn.close()

        if user and check_password_hash(user[3], password):
            session["user_id"] = user[0]
            session["user_name"] = user[1]
            flash("✅ Successfully Logged In!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("❌ Invalid email or password!", "danger")

    return render_template("login.html")


# ✅ Dashboard
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("login"))

    return render_template("dashboard.html", name=session.get("user_name"))


# ✅ Schemes Page
@app.route("/schemes")
def schemes():
    if "user_id" not in session:
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("login"))

    search = request.args.get("search", "")
    category = request.args.get("category", "")
    state = request.args.get("state", "")

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    query = "SELECT id, title, category, state, description, last_date FROM schemes WHERE 1=1"
    params = []

    if search:
        query += " AND title LIKE ?"
        params.append(f"%{search}%")

    if category:
        query += " AND category = ?"
        params.append(category)

    if state:
        query += " AND state = ?"
        params.append(state)

    query += " ORDER BY created_at DESC"

    cur.execute(query, params)
    schemes_list = cur.fetchall()

    cur.execute("SELECT DISTINCT category FROM schemes")
    categories = [row[0] for row in cur.fetchall()]

    cur.execute("SELECT DISTINCT state FROM schemes")
    states = [row[0] for row in cur.fetchall()]

    conn.close()

    return render_template(
        "schemes.html",
        schemes=schemes_list,
        categories=categories,
        states=states,
        search=search,
        category=category,
        state=state
    )


# ✅ Scheme Details
@app.route("/scheme/<int:scheme_id>")
def scheme_details(scheme_id):
    if "user_id" not in session:
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("login"))

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT * FROM schemes WHERE id=?", (scheme_id,))
    scheme = cur.fetchone()
    conn.close()

    if not scheme:
        flash("❌ Scheme not found!", "danger")
        return redirect(url_for("schemes"))

    return render_template("scheme_details.html", scheme=scheme)


# ✅ Apply For Scheme + Upload Docs
@app.route("/apply/<int:scheme_id>", methods=["GET", "POST"])
def apply_scheme(scheme_id):
    if "user_id" not in session:
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("login"))

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT id, title, category, state FROM schemes WHERE id=?", (scheme_id,))
    scheme = cur.fetchone()

    if not scheme:
        conn.close()
        flash("❌ Scheme not found!", "danger")
        return redirect(url_for("schemes"))

    if request.method == "POST":
        full_name = request.form["full_name"]
        phone = request.form["phone"]
        address = request.form["address"]

        aadhaar = request.files.get("aadhaar")
        land = request.files.get("land")
        bank = request.files.get("bank")
        photo = request.files.get("photo")

        def save_file(file_obj):
            if file_obj and file_obj.filename != "":
                filename = f"{session['user_id']}_{scheme_id}_{file_obj.filename}"
                filepath = os.path.join(UPLOAD_FOLDER, filename)
                file_obj.save(filepath)
                return filename
            return None

        aadhaar_name = save_file(aadhaar)
        land_name = save_file(land)
        bank_name = save_file(bank)
        photo_name = save_file(photo)

        cur.execute("""
            INSERT INTO applications
            (user_id, scheme_id, full_name, phone, address, aadhaar_file, land_file, bank_file, photo_file)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session["user_id"], scheme_id, full_name, phone, address,
            aadhaar_name, land_name, bank_name, photo_name
        ))

        conn.commit()
        conn.close()

        flash("✅ Application submitted successfully!", "success")
        return redirect(url_for("my_applications"))

    conn.close()
    return render_template("apply.html", scheme=scheme)

@app.route("/admin_export_applications")
def admin_export_applications():
    if "admin_id" not in session:
        flash("⚠️ Admin login required!", "warning")
        return redirect(url_for("admin_login"))

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
        SELECT applications.id, applications.full_name, applications.phone, applications.address,
               schemes.title, applications.status, applications.applied_at
        FROM applications
        JOIN schemes ON applications.scheme_id = schemes.id
        ORDER BY applications.applied_at DESC
    """)
    rows = cur.fetchall()
    conn.close()

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["App ID", "Farmer Name", "Phone", "Address", "Scheme", "Status", "Applied At"])
    writer.writerows(rows)

    csv_data = output.getvalue()
    output.close()

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=applications_export.csv"}
    )



# ✅ My Applications
@app.route("/my_applications")
def my_applications():
    if "user_id" not in session:
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("login"))

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
        SELECT applications.id, schemes.title, schemes.category, schemes.state,
               applications.status, applications.applied_at
        FROM applications
        JOIN schemes ON applications.scheme_id = schemes.id
        WHERE applications.user_id = ?
        ORDER BY applications.applied_at DESC
    """, (session["user_id"],))

    apps = cur.fetchall()
    conn.close()

    return render_template("my_applications.html", apps=apps)


# ✅ User Logout
@app.route("/logout")
def logout():
    session.clear()
    flash("✅ Logged out successfully!", "success")
    return redirect(url_for("login"))


# ======================================================
# ✅ ADMIN SECTION
# ======================================================

# ✅ Admin Login
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("SELECT id, email, password FROM admins WHERE email=?", (email,))
        admin = cur.fetchone()
        conn.close()

        if admin and check_password_hash(admin[2], password):
            session["admin_id"] = admin[0]
            session["admin_email"] = admin[1]
            flash("✅ Admin Logged In Successfully!", "success")
            return redirect(url_for("admin_panel"))
        else:
            flash("❌ Invalid Admin Email or Password!", "danger")

    return render_template("admin_login.html")


# ✅ Admin Panel
@app.route("/admin_panel")
def admin_panel():
    if "admin_id" not in session:
        flash("⚠️ Admin login required!", "warning")
        return redirect(url_for("admin_login"))

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("SELECT * FROM schemes ORDER BY created_at DESC")
    schemes_data = cur.fetchall()

    cur.execute("""
    SELECT applications.id, applications.full_name, applications.phone,
           schemes.title, applications.status, applications.applied_at,
           applications.aadhaar_file, applications.land_file,
           applications.bank_file, applications.photo_file
    FROM applications
    JOIN schemes ON applications.scheme_id = schemes.id
    ORDER BY applications.applied_at DESC
""")
    applications_data = cur.fetchall()


    

    return render_template("admin_panel.html",
                           schemes=schemes_data,
                           applications=applications_data)


# ✅ Admin Add Scheme
@app.route("/admin_add_scheme", methods=["POST"])
def admin_add_scheme():
    if "admin_id" not in session:
        flash("⚠️ Admin login required!", "warning")
        return redirect(url_for("admin_login"))

    title = request.form["title"]
    category = request.form["category"]
    state = request.form["state"]
    description = request.form["description"]
    eligibility = request.form["eligibility"]
    benefits = request.form["benefits"]
    documents = request.form["documents"]
    last_date = request.form["last_date"]

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO schemes (title, category, state, description, eligibility, benefits, documents, last_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (title, category, state, description, eligibility, benefits, documents, last_date))

    conn.commit()
    conn.close()

    flash("✅ Scheme Added Successfully!", "success")
    return redirect(url_for("admin_panel"))


# ✅ Admin Delete Scheme
@app.route("/admin_delete_scheme/<int:scheme_id>")
def admin_delete_scheme(scheme_id):
    if "admin_id" not in session:
        flash("⚠️ Admin login required!", "warning")
        return redirect(url_for("admin_login"))

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("DELETE FROM schemes WHERE id=?", (scheme_id,))
    conn.commit()
    conn.close()

    flash("✅ Scheme deleted successfully!", "success")
    return redirect(url_for("admin_panel"))


# ✅ Admin Update Application Status
@app.route("/admin_update_status/<int:app_id>", methods=["POST"])
def admin_update_status(app_id):
    if "admin_id" not in session:
        flash("⚠️ Admin login required!", "warning")
        return redirect(url_for("admin_login"))

    new_status = request.form["status"]

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    # ✅ Get user_id & scheme title for notification
    cur.execute("""
        SELECT applications.user_id, schemes.title
        FROM applications
        JOIN schemes ON applications.scheme_id = schemes.id
        WHERE applications.id = ?
    """, (app_id,))
    row = cur.fetchone()

    if row:
        user_id, scheme_title = row

        # ✅ Update status
        cur.execute("UPDATE applications SET status=? WHERE id=?", (new_status, app_id))

        # ✅ Add notification
        msg = f"Your application for '{scheme_title}' has been {new_status}."
        cur.execute("INSERT INTO notifications (user_id, message) VALUES (?, ?)", (user_id, msg))

    conn.commit()
    conn.close()

    flash("✅ Application status updated + notification sent!", "success")
    return redirect(url_for("admin_panel"))



# ✅ Admin Logout
@app.route("/admin_logout")
def admin_logout():
    session.pop("admin_id", None)
    session.pop("admin_email", None)
    flash("✅ Admin logged out!", "success")
    return redirect(url_for("admin_login"))

@app.route("/notifications")
def notifications():
    if "user_id" not in session:
        flash("⚠️ Please login first!", "warning")
        return redirect(url_for("login"))

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
        SELECT id, message, is_read, created_at
        FROM notifications
        WHERE user_id = ?
        ORDER BY created_at DESC
    """, (session["user_id"],))
    notes = cur.fetchall()

    # ✅ Mark all as read
    cur.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (session["user_id"],))

    conn.commit()
    conn.close()

    return render_template("notifications.html", notes=notes)



# ✅ Run App
if __name__ == "__main__":
    app.run(debug=True)
