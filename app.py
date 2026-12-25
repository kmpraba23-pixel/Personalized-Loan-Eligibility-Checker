from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from flask import send_file
from io import BytesIO
from datetime import datetime
from xml.sax.saxutils import escape
import os
import config
import joblib
import pandas as pd

from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.colors import blue, green, red, HexColor, black, white
from reportlab.lib.styles import ParagraphStyle

# ==========================================
# Flask Application
# ==========================================

app = Flask(__name__)
app.secret_key = "loan_checker_secret_key"

# ==========================================
# MySQL Configuration
# ==========================================

app.config["MYSQL_HOST"] = config.MYSQL_HOST
app.config["MYSQL_USER"] = config.MYSQL_USER
app.config["MYSQL_PASSWORD"] = config.MYSQL_PASSWORD
app.config["MYSQL_DB"] = config.MYSQL_DB

mysql = MySQL(app)

# =========================================================
# ADMIN LOGIN DETAILS
# =========================================================

ADMIN_EMAIL = "admin@gmail.com"
ADMIN_PASSWORD = "admin345"

# =========================================================
# Create Admin & Activity Tables
# =========================================================

def create_admin_table_and_default_user():

    try:

        cursor = mysql.connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admins
            (
                id INT AUTO_INCREMENT PRIMARY KEY,
                full_name VARCHAR(150) NOT NULL,
                email VARCHAR(150) NOT NULL UNIQUE,
                password VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute(
            "SELECT id FROM admins WHERE email = %s",
            (ADMIN_EMAIL,)
        )

        if cursor.fetchone() is None:
            cursor.execute(
                """
                INSERT INTO admins (full_name, email, password)
                VALUES (%s, %s, %s)
                """,
                (
                    "Admin",
                    ADMIN_EMAIL,
                    generate_password_hash(ADMIN_PASSWORD)
                )
            )

        mysql.connection.commit()
        cursor.close()

    except Exception as e:

        print("Admin table error:", e)


def create_activity_table():

    try:

        cursor = mysql.connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_activity
            (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NULL,
                user_name VARCHAR(150),
                activity VARCHAR(100),
                activity_details VARCHAR(255),
                activity_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        mysql.connection.commit()
        cursor.close()

    except Exception as e:

        print("Activity table error:", e)


# =========================================================
# Record User Activity
# =========================================================

def record_activity(user_id, user_name, activity, details=""):

    try:

        cursor = mysql.connection.cursor()

        cursor.execute("""
            INSERT INTO user_activity
            (
                user_id,
                user_name,
                activity,
                activity_details
            )
            VALUES (%s, %s, %s, %s)
        """,
        (
            user_id,
            user_name,
            activity,
            details
        ))

        mysql.connection.commit()

        cursor.close()

    except Exception as e:

        print("Activity record error:", e)



# ==========================================
# Load Machine Learning Model
# ==========================================

loan_model = joblib.load("models/loan_model.pkl")
label_encoders = joblib.load("models/label_encoders.pkl")
# ==========================================
# Load Bank Dataset
# ==========================================

bank_df = pd.read_csv("dataset/bank_dataset.csv")
# ==========================================
# Bank Recommendation Function
# ==========================================

def get_recommended_banks(loan_type, annual_income, credit_score, requested_amount):
    cursor = mysql.connection.cursor()

    query = """
    SELECT Bank_Name,
           Interest_Rate,
           Maximum_Loan_Amount,
           Bank_Rating,
           Special_Features
    FROM banks
    WHERE Loan_Type=%s
      AND Maximum_Loan_Amount>=%s
    ORDER BY Bank_Rating DESC,
             Interest_Rate ASC
    LIMIT 3
    """

    cursor.execute(
        query,
        (
            loan_type.title(),
            requested_amount
        )
    )

    banks = cursor.fetchall()

    cursor.close()

    return banks
# ==========================================
# Required Documents Function
# ==========================================

def get_required_documents(loan_type):

    cursor = mysql.connection.cursor()

    query = """
    SELECT
        Document_Name,
        Document_Category,
        Mandatory,
        Description,
        Format_Accepted
    FROM required_documents
    WHERE Loan_Type=%s
    ORDER BY Mandatory DESC, Document_Name
    """

    cursor.execute(query, (str(loan_type or "").title(),))

    documents = cursor.fetchall()

    cursor.close()

    return documents

# =========================================================
# LOAN HISTORY
# =========================================================

@app.route("/loan-history")
def loan_history():

    # -----------------------------------------------------
    # Check Login
    # -----------------------------------------------------

    if "user_id" not in session:

        flash(
            "Please login first.",
            "login_error"
        )

        return redirect(
            url_for("login")
        )


    # -----------------------------------------------------
    # Get Filter Values
    # -----------------------------------------------------

    selected_loan_type = request.args.get(
        "loan_type",
        ""
    ).strip()

    selected_status = request.args.get(
        "status",
        ""
    ).strip()

    selected_risk = request.args.get(
        "risk_level",
        ""
    ).strip()


    # -----------------------------------------------------
    # Base Query
    # -----------------------------------------------------

    query = """
        SELECT
            id,
            loan_type,
            applicant_name,
            requested_amount,
            recommended_amount,
            eligibility_score,
            credit_score,
            risk_level,
            interest_rate,
            tenure,
            emi,
            total_interest,
            total_payment,
            status,
            application_date

        FROM loan_applications

        WHERE user_id = %s
    """


    params = [
        session["user_id"]
    ]


    # -----------------------------------------------------
    # Loan Type Filter
    # -----------------------------------------------------

    if selected_loan_type:

        query += """
            AND LOWER(loan_type) = LOWER(%s)
        """

        params.append(
            selected_loan_type
        )


    # -----------------------------------------------------
    # Status Filter
    # -----------------------------------------------------

    if selected_status:

        query += """
            AND LOWER(status) = LOWER(%s)
        """

        params.append(
            selected_status
        )


    # -----------------------------------------------------
    # Risk Level Filter
    # -----------------------------------------------------

    if selected_risk:

        query += """
            AND LOWER(risk_level) = LOWER(%s)
        """

        params.append(
            selected_risk
        )


    # -----------------------------------------------------
    # Sort Latest First
    # -----------------------------------------------------

    query += """
        ORDER BY application_date DESC
    """


    # -----------------------------------------------------
    # Execute Query
    # -----------------------------------------------------

    cursor = mysql.connection.cursor()

    cursor.execute(
        query,
        tuple(params)
    )

    applications = cursor.fetchall()

    cursor.close()


    # -----------------------------------------------------
    # Send Data To Template
    # -----------------------------------------------------

    return render_template(

        "loan_history.html",

        applications=applications,

        selected_loan_type=selected_loan_type,

        selected_status=selected_status,

        selected_risk=selected_risk,

        full_name=session.get(
            "full_name",
            ""
        )

    )
# =========================================================
# PROFILE
# =========================================================
# =========================================================
# PROFILE
# =========================================================

@app.route("/profile")
def profile():

    if "user_id" not in session:

        flash(
            "Please login first.",
            "login_error"
        )

        return redirect(
            url_for("login")
        )

    cursor = mysql.connection.cursor()

    cursor.execute("""
        SELECT
            full_name,
            email,
            mobile,
            username,
            gender,
            address
        FROM users
        WHERE id = %s
    """, (session["user_id"],))

    user = cursor.fetchone()

    cursor.close()

    if not user:
        flash(
            "User profile not found.",
            "login_error"
        )

        return redirect(
            url_for("dashboard")
        )

    return render_template(
        "profile.html",
        user=user
    ) 
# =========================================================
# EMI CALCULATOR
# =========================================================

@app.route("/emi-calculator")
def emi_calculator():

    if "user_id" not in session:
        flash(
            "Please login first.",
            "login_error"
        )

        return redirect(
            url_for("login")
        )

    return render_template(
        "emi_calculator.html"
    )

# ==========================================
# Home Page
# ==========================================

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/contact", methods=["POST"])
def submit_contact():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    message = request.form.get("message", "").strip()

    if not name or not email or not message:
        flash("Please fill in your name, email address, and message.", "danger")
        return redirect(url_for("home", _anchor="contact"))

    cursor = None

    try:
        cursor = mysql.connection.cursor()
        cursor.execute("""
            INSERT INTO messages (name, email, message, status)
            VALUES (%s, %s, %s, %s)
        """, (name, email, message, "Unread"))
        mysql.connection.commit()
        flash(
            "Your message has been sent successfully. We will get back to you soon.",
            "success"
        )
    except Exception:
        mysql.connection.rollback()
        flash("We could not send your message. Please try again.", "danger")
    finally:
        if cursor is not None:
            cursor.close()

    return redirect(url_for("home", _anchor="contact"))

# ==========================================
# Register
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form["full_name"]
        email = request.form["email"]
        mobile = request.form["mobile"]
        username = request.form["username"]
        gender = request.form["gender"]
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]
        address = request.form["address"]

        # Password Validation
        if password != confirm_password:
            flash("Passwords do not match.", "register_error")
            return redirect(url_for("register"))

        cursor = mysql.connection.cursor()

        # Check Username
        cursor.execute(
            "SELECT * FROM users WHERE username=%s",
            (username,)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            cursor.close()
            flash("Username already exists.", "register_error")
            return redirect(url_for("register"))

        # Hash Password
        hashed_password = generate_password_hash(password)

        # Insert User
        cursor.execute("""
            INSERT INTO users
            (full_name, email, mobile, username, gender, password, address)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            full_name,
            email,
            mobile,
            username,
            gender,
            hashed_password,
            address
        ))

        mysql.connection.commit()
        cursor.close()

        flash("Registration Successful! Please Login.", "login_success")

        return redirect(url_for("login"))

    return render_template("register.html")
# =========================================================
# LOGIN - USER + ADMIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        # =================================================
        # ADMIN LOGIN
        # =================================================

        if email == "admin@gmail.com" and password == "admin345":

            session.clear()

            session["user_id"] = 0
            session["email"] = "admin@gmail.com"
            session["full_name"] = "Admin"
            session["role"] = "admin"
            session["logged_in"] = True

            return redirect(url_for("admin_dashboard"))

        # =================================================
        # NORMAL USER LOGIN
        # =================================================

        cursor = mysql.connection.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE email=%s",
            (email,)
        )

        user = cursor.fetchone()

        cursor.close()

        if user:

            # Your users table password is at index 6
            stored_password = user[6]

            if check_password_hash(stored_password, password):

                session.clear()

                session["user_id"] = user[0]
                session["email"] = user[4]
                session["full_name"] = user[1]
                session["role"] = "user"
                session["logged_in"] = True

                return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "login_error")

        return redirect(url_for("login"))

    return render_template("login.html")


# ==========================================
# Dashboard
# ==========================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:

        flash("Please login first.", "login_error")

        return redirect(url_for("login"))

    cursor = mysql.connection.cursor()

    cursor.execute("""
        SELECT
            loan_type,
            status,
            eligibility_score,
            risk_level,
            requested_amount,
            recommended_amount,
            emi,
            application_date
        FROM loan_applications
        WHERE user_id = %s
        ORDER BY application_date DESC, id DESC
        LIMIT 1
    """, (session["user_id"],))

    application = cursor.fetchone()
    cursor.close()

    latest_application = None

    if application:
        latest_application = {
            "loan_type": application[0],
            "status": application[1],
            "eligibility_score": application[2],
            "risk_level": application[3],
            "requested_amount": application[4],
            "recommended_amount": application[5],
            "emi": application[6],
            "application_date": application[7]
        }

    return render_template(
        "dashboard.html",
        full_name=session["full_name"],
        latest_application=latest_application
    )

# ==========================================
# Notifications
# ==========================================

@app.route("/notifications")
def notifications():

    if "user_id" not in session:
        flash("Please login first.", "login_error")
        return redirect(url_for("login"))

    default_notifications = [
        "✅ Welcome to Personalized Loan Eligibility Checker.",
        "📌 Complete your first loan application.",
        "📄 PDF report will be available after eligibility check.",
        "🏦 Bank recommendations will appear after analysis.",
        "💬 Your profile is complete and ready for new loan checks."
    ]

    user_notifications = session.get("user_notifications", default_notifications)

    return render_template(
        "notifications.html",
        full_name=session.get("full_name", "User"),
        notifications=user_notifications
    )

# ==========================================
# Settings
# ==========================================

@app.route("/settings", methods=["GET", "POST"])
def settings():

    if "user_id" not in session:
        flash("Please login first.", "login_error")
        return redirect(url_for("login"))

    preferences = session.get("user_preferences", {
        "email_notifications": True,
        "sms_notifications": False,
        "loan_reminders": True,
        "marketing_updates": False
    })

    if request.method == "POST":
        preferences = {
            "email_notifications": request.form.get("email_notifications") == "on",
            "sms_notifications": request.form.get("sms_notifications") == "on",
            "loan_reminders": request.form.get("loan_reminders") == "on",
            "marketing_updates": request.form.get("marketing_updates") == "on",
        }

        session["user_preferences"] = preferences
        flash("Settings saved successfully.", "login_success")
        return redirect(url_for("settings"))

    return render_template(
        "settings.html",
        full_name=session.get("full_name", "User"),
        preferences=preferences,
        user_email=session.get("email", "")
    )

# ==========================================
# Loan Types
# ==========================================

@app.route("/loan-types")
def loan_types():

    if "user_id" not in session:

        flash("Please login first.", "login_error")

        return redirect(url_for("login"))

    return render_template("loan_types.html")
@app.route("/loan-form/<loan_type>")
def loan_form(loan_type):

    if "user_id" not in session:
        flash("Please login first.", "login_error")
        return redirect(url_for("login"))

    cursor = mysql.connection.cursor()

    cursor.execute("""
        SELECT full_name, email, mobile, address
        FROM users
        WHERE id=%s
    """, (session["user_id"],))

    user = cursor.fetchone()

    cursor.close()

    return render_template(
        "loan_form.html",
        loan_type=loan_type,
        user=user
    )



# ==========================================
# Logout
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    flash("Logged out successfully.", "login_success")

    return redirect(url_for("login"))
#===========================
#Check Loan
#===========================
@app.route("/check-loan", methods=["POST"])
def check_loan():

    if "user_id" not in session:
        flash("Please login first.", "login_error")
        return redirect(url_for("login"))

    # ==========================
    # Get Form Data
    # ==========================

    full_name = request.form["full_name"]
    loan_type = request.form["loan_type"]
    print("Selected Loan Type:", loan_type)
    print("Allowed Loan Types:",
          label_encoders["Loan_Type"].classes_)


    requested_amount = float(request.form["loan_amount"])
    tenure = int(request.form["loan_tenure"])

    # Education Loan applications use the parent or guardian as the financial applicant.
    if loan_type.lower() == "education":
        guardian_monthly_income = float(request.form.get("guardian_monthly_income", 0))
        guardian_annual_income = float(request.form.get("guardian_annual_income", 0))
        monthly_income = guardian_monthly_income
        annual_income = guardian_annual_income or (guardian_monthly_income * 12)
    else:
        annual_income = float(request.form.get("annual_income", 0))
        monthly_income = float(request.form.get("monthly_income", 0))

    # ==========================
    # Prepare Data for ML Model
    # ==========================

    if loan_type.lower() == "education":
        existing_emi = float(request.form.get("guardian_existing_emi", 0))
        monthly_expenses = 0
        savings = float(request.form.get("guardian_savings", 0))
        bank_balance = savings
    else:
        existing_emi = float(request.form.get("existing_emi", 0))
        monthly_expenses = float(request.form.get("monthly_expenses", 0))
        savings = float(request.form.get("savings", 0))
        bank_balance = float(request.form.get("bank_balance", 0))

    # ==========================
    # Additional User Details
    # ==========================

    gender = request.form["gender"]

    status = request.form["marital_status"]

    if status == "Married":
        married = "Yes"
    else:
        married = "No"

    if loan_type.lower() == "education":
        dependents = 0
        education_level = request.form.get("education_level", "")
        education = "Graduate" if education_level in {
            "Undergraduate",
            "Postgraduate",
            "Professional Course"
        } else "Not Graduate"
        guardian_status = request.form.get("guardian_employment_status", "")
        employment_type = guardian_status if guardian_status in {
            "Business",
            "Salaried",
            "Self Employed"
        } else "Salaried"
        experience = 0
        coapplicant_income = 0
        guardian_loans = request.form.get("guardian_existing_loans", "")
        loan_default = "Yes" if guardian_loans not in ["", "No Existing Loan"] else "No"
    else:
        dependents_value = request.form.get("dependents", "").strip()
        dependents_by_value = {"0": 0, "1": 1, "2": 2, "3+": 3}
        if dependents_value not in dependents_by_value:
            flash("Please select a valid number of dependents.", "loan_error")
            return redirect(url_for("loan_form", loan_type=loan_type))
        dependents = dependents_by_value[dependents_value]
        education = request.form["education"]
        employment_type = request.form.get("employment_nature", "Permanent")
        experience = float(request.form.get("work_experience", 0))
        coapplicant_income = float(request.form.get("other_income", 0))
        loan_default = "Yes" if request.form.get("existing_loan") not in ["", "No"] else "No"

    property_area = request.form.get("property_area", "Urban")

    collateral = "Yes" if request.form.get("own_house") == "Yes" else "No"
    requested_percentage = (
        requested_amount / annual_income
        if annual_income > 0 else 1
    )

    debt_ratio = (
        (existing_emi * 12) / annual_income
        if annual_income > 0 else 0
    )

    if loan_default == "Yes":
        credit_history = 0
    else:
        credit_history = 1

    # ==========================
    # Create Input Data
    # ==========================

    input_data = pd.DataFrame([{

        "Loan_Type": loan_type.title(),

        "Gender": gender,
        "Age": int(request.form["age"]),
        "Married": married,
        "Dependents": dependents,
        "Education": education,

        "Employment_Type": employment_type,
        "Years_of_Experience": experience,

        "ApplicantIncome": annual_income,
        "MonthlyIncome": monthly_income,
        "CoapplicantIncome": coapplicant_income,

        "LoanAmount": requested_amount,
        "Loan_Amount_Term": tenure,

        "Existing_EMI": existing_emi,
        "Monthly_Expenses": monthly_expenses,
        "Savings": savings,
        "Bank_Balance": bank_balance,

        "Credit_History": credit_history,
        "Loan_Default": loan_default,

        "Property_Area": property_area,
        "Collateral": collateral,

        "Requested_Loan_Percentage": requested_percentage,
        "Debt_to_Income_Ratio": debt_ratio

        }])
    # ==========================
    # Encode Categorical Columns
    # ==========================

    for column in input_data.columns:

        if column in label_encoders:

            input_data[column] = label_encoders[column].transform(
                input_data[column]
            )

    # ==========================
    # Predict Loan Eligibility
    # ==========================

    prediction = loan_model.predict(input_data)[0]

    prediction = str(
        label_encoders["Loan_Status"].inverse_transform([prediction])[0]
    )

    print("Prediction =", prediction)

    # ==========================
    # Prediction Based Result
    # ==========================

    if prediction.strip().lower() == "eligible":

        # --------------------------
        # Eligibility Score
        # --------------------------
        eligibility_score = 0

        # Income (30 Marks)
        if annual_income >= 1200000:
            eligibility_score += 30
        elif annual_income >= 800000:
            eligibility_score += 25
        elif annual_income >= 500000:
            eligibility_score += 20
        else:
            eligibility_score += 10

        # Savings (20 Marks)
        if savings >= 500000:
            eligibility_score += 20
        elif savings >= 200000:
            eligibility_score += 15
        elif savings >= 100000:
            eligibility_score += 10

        # Work Experience (20 Marks)
        if experience >= 10:
            eligibility_score += 20
        elif experience >= 5:
            eligibility_score += 15
        elif experience >= 2:
            eligibility_score += 10

        # Credit History (10 Marks)
        if credit_history == 1:
            eligibility_score += 10

        # Existing EMI (20 Marks)
        if existing_emi <= 5000:
            eligibility_score += 20
        elif existing_emi <= 10000:
            eligibility_score += 15
        elif existing_emi <= 20000:
            eligibility_score += 10

        eligibility_score = min(eligibility_score, 100)

        # --------------------------
        # Credit Score
        # --------------------------
        credit_score = 300

        # Annual Income
        if annual_income >= 1200000:
            credit_score += 150
        elif annual_income >= 800000:
            credit_score += 120
        elif annual_income >= 500000:
            credit_score += 90
        else:
            credit_score += 50

        # Savings
        if savings >= 500000:
            credit_score += 120
        elif savings >= 200000:
            credit_score += 90
        elif savings >= 100000:
            credit_score += 60

        # Bank Balance
        if bank_balance >= 300000:
            credit_score += 100
        elif bank_balance >= 100000:
            credit_score += 70
        elif bank_balance >= 50000:
            credit_score += 40

        # Existing EMI
        if existing_emi == 0:
            credit_score += 80
        elif existing_emi <= 5000:
            credit_score += 60
        elif existing_emi <= 15000:
            credit_score += 30

        # Loan Default
        if loan_default == "No":
            credit_score += 100

        # Work Experience
        if experience >= 10:
            credit_score += 80
        elif experience >= 5:
            credit_score += 60
        elif experience >= 2:
            credit_score += 40

        credit_score = min(credit_score, 900)

        # --------------------------
        # Risk Level
        # --------------------------
        if credit_score >= 750:
            risk_level = "Low"
        elif credit_score >= 650:
            risk_level = "Medium"
        else:
            risk_level = "High"

        # --------------------------
        # Interest Rate
        # --------------------------
        if risk_level == "Low":
            interest_rate = 8.5
        elif risk_level == "Medium":
            interest_rate = 9.5
        else:
            interest_rate = 11.5

        # --------------------------
        # Recommended Amount
        # --------------------------
        if eligibility_score >= 90:
            recommended_amount = requested_amount
        elif eligibility_score >= 80:
            recommended_amount = requested_amount * 0.90
        elif eligibility_score >= 70:
            recommended_amount = requested_amount * 0.80
        else:
            recommended_amount = requested_amount * 0.60

        recommended_amount = int(recommended_amount)
        # ==========================================
        # Recommend Banks
        # ==========================================

        recommended_banks = bank_df[

            (bank_df["Loan_Type"].str.lower() == loan_type.lower()) &
            (bank_df["Minimum_Income"] <= annual_income) &
            (bank_df["Minimum_Credit_Score"] <= credit_score) &
            (bank_df["Maximum_Loan_Amount"] >= recommended_amount)

        ].sort_values(

            by=["Interest_Rate", "Bank_Rating"],
            ascending=[True, False]

        ).head(3)

        recommended_banks = recommended_banks.to_dict(orient="records")
        

    else:

        eligibility_score = 45
        credit_score = 450
        risk_level = "High"
        interest_rate = 11.5
        recommended_amount = int(requested_amount * 0.60)
        recommended_banks = []
    required_documents = []

    if prediction.strip().lower() == "eligible":

        recommended_banks = get_recommended_banks(
            loan_type,
            annual_income,
            credit_score,
            recommended_amount
        )

        required_documents = get_required_documents(loan_type)
        print("Required Documents:", required_documents)
#===============================
# EMI Calculation
# =========================

    monthly_rate = interest_rate / 12 / 100
    months = tenure * 12

    emi = (
        recommended_amount *
        monthly_rate *
        (1 + monthly_rate) ** months
    ) / (
        (1 + monthly_rate) ** months - 1
    )

    total_payment = emi * months
    total_interest = total_payment - recommended_amount

    # ==========================
    # Save to Database
    # ==========================

    cursor = mysql.connection.cursor()

    cursor.execute("""
    INSERT INTO loan_applications
    (
        user_id,
        loan_type,
        applicant_name,
        requested_amount,
        recommended_amount,
        eligibility_score,
        credit_score,
        risk_level,
        interest_rate,
        tenure,
        emi,
        total_interest,
        total_payment,
        status
    )

    VALUES
    (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)

    """,

    (
        session["user_id"],
        loan_type,
        full_name,
        requested_amount,
        recommended_amount,
        eligibility_score,
        credit_score,
        risk_level,
        interest_rate,
        tenure,
        emi,
        total_interest,
        total_payment,
        prediction
    ))

    mysql.connection.commit()

    cursor.close()
    print("Recommended Banks:", recommended_banks)
    # ==========================
    # Store Report Data
    # ==========================

    session["report_data"] = {

        "full_name": full_name,
        "loan_type": loan_type,
        "prediction": prediction,

        "eligibility_score": eligibility_score,
        "credit_score": credit_score,
        "risk_level": risk_level,

        "requested_amount": int(requested_amount),
        "recommended_amount": int(recommended_amount),

        "interest_rate": interest_rate,
        "tenure": tenure,

        "emi": int(emi),
        "total_interest": int(total_interest),
        "total_payment": int(total_payment),

        "recommended_banks": recommended_banks,
        "required_documents": required_documents
       
    }
    print(session["report_data"]["required_documents"])
    
    # ==========================
    # Show Result
    # ==========================

    return render_template(

        "result.html",

        full_name=full_name,
        loan_type=loan_type,

        prediction=prediction,

        eligibility_score=eligibility_score,
        credit_score=credit_score,

        risk_level=risk_level,

        emi=int(emi),

        requested_amount=int(requested_amount),
        recommended_amount=int(recommended_amount),

        tenure=tenure,
        interest_rate=interest_rate,

        total_interest=int(total_interest),
        total_payment=int(total_payment),

        recommended_banks=recommended_banks,required_documents=required_documents
        

    )
# =========================================================
# REPORTS
# =========================================================

@app.route("/reports")
def reports():

    # Check whether user is logged in
    if "user_id" not in session:

        flash(
            "Please login first.",
            "login_error"
        )

        return redirect(url_for("login"))

    cursor = mysql.connection.cursor()

    cursor.execute("""
        SELECT
            la.id,
            la.loan_type,
            la.applicant_name,
            la.requested_amount,
            la.recommended_amount,
            la.eligibility_score,
            la.credit_score,
            la.risk_level,
            la.interest_rate,
            la.tenure,
            la.emi,
            la.total_interest,
            la.total_payment,
            la.status,
            la.application_date,
            u.full_name,
            u.email,
            u.mobile
        FROM loan_applications la
        LEFT JOIN users u ON la.user_id = u.id
        WHERE la.user_id = %s
        ORDER BY la.application_date DESC, la.id DESC
    """, (session["user_id"],))

    rows = cursor.fetchall()
    cursor.close()

    reports = []
    for row in rows:
        report = {
            "id": row[0],
            "loan_type": row[1],
            "full_name": row[15] or row[2],
            "email": row[16],
            "mobile": row[17],
            "requested_amount": row[3],
            "recommended_amount": row[4],
            "eligibility_score": row[5],
            "credit_score": row[6],
            "risk_level": row[7],
            "interest_rate": row[8],
            "tenure": row[9],
            "emi": row[10],
            "total_interest": row[11],
            "total_payment": row[12],
            "status": row[13],
            "prediction": row[13],
            "application_date": row[14],
            "required_documents": get_required_documents(row[1]),
            "recommended_banks": []
        }

        if str(row[13] or "").lower() == "eligible":
            bank_cursor = mysql.connection.cursor()
            bank_cursor.execute("""
                SELECT Bank_Name, Interest_Rate, Maximum_Loan_Amount,
                       Bank_Rating, Special_Features
                FROM banks
                WHERE Loan_Type = %s
                  AND Maximum_Loan_Amount >= %s
                ORDER BY Bank_Rating DESC, Interest_Rate ASC
                LIMIT 1
            """, (str(row[1] or "").title(), row[4] or 0))
            report["recommended_banks"] = bank_cursor.fetchall()
            bank_cursor.close()

        report["recommendations"] = build_report_recommendations(report)
        reports.append(report)

    return render_template(
        "reports.html",
        reports=reports,
        full_name=session.get("full_name")
    )


def build_report_recommendations(report):
    recommendations = []
    status = str(report.get("status") or "").lower()
    risk = str(report.get("risk_level") or "").lower()

    if status == "eligible":
        recommendations.append("Review the recommended loan amount before accepting an offer.")
    else:
        recommendations.append("Improve your financial profile and review the eligibility requirements before reapplying.")

    if risk == "high":
        recommendations.append("Reducing existing financial obligations may improve your risk profile.")
    elif risk == "low":
        recommendations.append("Continue maintaining a strong repayment and credit history.")

    if report.get("credit_score") is not None:
        recommendations.append("Monitor your credit score and keep all repayments on schedule.")

    return recommendations


def build_loan_report_pdf(report):
    buffer = BytesIO()

    font_name = "Helvetica"
    font_bold = "Helvetica-Bold"
    font_path = r"C:\Windows\Fonts\DejaVuSans.ttf"
    bold_font_path = r"C:\Windows\Fonts\DejaVuSans-Bold.ttf"
    if os.path.exists(font_path):
        if "LoanCheckerDejaVu" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("LoanCheckerDejaVu", font_path))
            pdfmetrics.registerFont(TTFont("LoanCheckerDejaVu-Bold", bold_font_path))
        font_name = "LoanCheckerDejaVu"
        font_bold = "LoanCheckerDejaVu-Bold"

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "LoanReportTitle",
        parent=styles["Title"],
        fontName=font_bold,
        fontSize=17,
        leading=21,
        alignment=TA_CENTER,
        textColor=HexColor("#12355b"),
        spaceAfter=7
    )
    subtitle_style = ParagraphStyle(
        "LoanReportSubtitle",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=11,
        leading=14,
        alignment=TA_CENTER,
        textColor=HexColor("#4b5563"),
        spaceAfter=4
    )
    section_style = ParagraphStyle(
        "LoanReportSection",
        parent=styles["Heading2"],
        fontName=font_bold,
        fontSize=12,
        leading=15,
        textColor=HexColor("#12355b"),
        spaceBefore=12,
        spaceAfter=7
    )
    body_style = ParagraphStyle(
        "LoanReportBody",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=8.8,
        leading=11,
        textColor=HexColor("#1f2937")
    )
    header_style = ParagraphStyle(
        "LoanReportHeader",
        parent=body_style,
        fontName=font_bold,
        textColor=white,
        alignment=TA_CENTER
    )

    def value(item):
        if item is None or item == "":
            return "Not available"
        if hasattr(item, "strftime"):
            return item.strftime("%d %b %Y")
        return str(item)

    def money(item):
        if item is None or item == "":
            return "Not available"
        try:
            return f"₹{float(item):,.2f}"
        except (TypeError, ValueError):
            return value(item)

    def percent(item):
        return f"{value(item)}%" if item is not None and item != "" else "Not available"

    def text(item, style=body_style):
        return Paragraph(escape(value(item)), style)

    def details_table(rows):
        table = Table(
            [[text(label), text(item)] for label, item in rows],
            colWidths=[2.15 * inch, 4.75 * inch]
        )
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), HexColor("#eaf2f8")),
            ("FONTNAME", (0, 0), (0, -1), font_bold),
            ("GRID", (0, 0), (-1, -1), 0.45, HexColor("#b8c7d9")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
        ]))
        return table

    def data_table(rows, widths):
        table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#12355b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), white),
            ("FONTNAME", (0, 0), (-1, 0), font_bold),
            ("GRID", (0, 0), (-1, -1), 0.45, HexColor("#b8c7d9")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, HexColor("#f7fafc")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
        ]))
        return table

    def bank_value(bank, index, key):
        return bank.get(key) if isinstance(bank, dict) else bank[index]

    story = [
        Paragraph("Personalized Loan Eligibility Checker &amp; Bank Recommendation System", title_style),
        Paragraph("Loan Eligibility Analysis Report", subtitle_style),
        Paragraph(
            f"Generated On: {datetime.now().strftime('%d %b %Y, %I:%M %p')}",
            subtitle_style
        ),
        Spacer(1, 8),
        Paragraph("A. Applicant Details", section_style),
        details_table([
            ("Full Name", report.get("full_name")),
            ("Email", report.get("email")),
            ("Mobile Number", report.get("mobile"))
        ]),
        Paragraph("B. Loan Application Details", section_style),
        details_table([
            ("Loan Type", report.get("loan_type")),
            ("Requested Loan Amount", money(report.get("requested_amount"))),
            ("Loan Tenure", f"{value(report.get('tenure'))} Years"),
            ("Application Date", report.get("application_date"))
        ]),
        Paragraph("C. Eligibility Analysis", section_style),
        details_table([
            ("Eligibility Status", report.get("status") or report.get("prediction")),
            ("Eligibility Score", percent(report.get("eligibility_score"))),
            ("Estimated Credit Score", report.get("credit_score")),
            ("Risk Level", report.get("risk_level")),
            ("Recommended Loan Amount", money(report.get("recommended_amount"))),
            ("Monthly EMI", money(report.get("emi")))
        ]),
        Paragraph("D. EMI / Financial Details", section_style)
    ]

    financial_rows = [
        ("Recommended Loan Amount", money(report.get("recommended_amount"))),
        ("Interest Rate", percent(report.get("interest_rate"))),
        (
            "Loan Tenure",
            f"{value(report.get('tenure'))} Years"
            if report.get("tenure") not in (None, "")
            else "Not available"
        ),
        ("Monthly EMI", money(report.get("emi"))),
        ("Total Interest", money(report.get("total_interest"))),
        ("Total Payment", money(report.get("total_payment")))
    ]
    story.append(details_table([
        row for row in financial_rows
        if row[1] != "Not available"
    ] or [("Details", "Not available")]))

    story.append(Paragraph("E. Bank Recommendations", section_style))
    bank_rows = [[
        Paragraph("S.No", header_style),
        Paragraph("Bank Name", header_style),
        Paragraph("Interest Rate", header_style),
        Paragraph("Maximum Loan Amount", header_style),
        Paragraph("Rating", header_style)
    ]]
    for number, bank in enumerate(report.get("recommended_banks") or [], start=1):
        bank_rows.append([
            text(number),
            text(bank_value(bank, 0, "Bank_Name")),
            text(percent(bank_value(bank, 1, "Interest_Rate"))),
            text(money(bank_value(bank, 2, "Maximum_Loan_Amount"))),
            text(bank_value(bank, 3, "Bank_Rating"))
        ])
    if len(bank_rows) == 1:
        bank_rows.append([text("-"), text("No recommended banks available."), text("-"), text("-"), text("-")])
    story.append(data_table(bank_rows, [0.45 * inch, 1.85 * inch, 1.1 * inch, 2.0 * inch, 0.9 * inch]))

    story.append(Paragraph("F. Required Documents", section_style))
    document_rows = [[
        Paragraph("S.No", header_style),
        Paragraph("Document Name", header_style),
        Paragraph("Category", header_style),
        Paragraph("Mandatory / Optional", header_style),
        Paragraph("Format", header_style)
    ]]
    for number, document in enumerate(report.get("required_documents") or [], start=1):
        document_rows.append([
            text(number),
            text(document[0]),
            text(document[1]),
            text("Mandatory" if str(document[2]).lower() == "yes" else "Optional"),
            text(document[4])
        ])
    if len(document_rows) == 1:
        document_rows.append([text("-"), text("No required documents available."), text("-"), text("-"), text("-")])
    story.append(data_table(document_rows, [0.45 * inch, 2.0 * inch, 1.45 * inch, 1.5 * inch, 0.9 * inch]))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(HexColor("#d1d5db"))
        canvas.line(document.leftMargin, 0.48 * inch, A4[0] - document.rightMargin, 0.48 * inch)
        canvas.setFont(font_name, 8)
        canvas.setFillColor(HexColor("#6b7280"))
        canvas.drawString(document.leftMargin, 0.3 * inch, "LoanChecker | Personalized Loan Eligibility Analysis Report")
        canvas.drawRightString(A4[0] - document.rightMargin, 0.3 * inch, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    from reportlab.lib.pagesizes import A4
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.7 * inch,
        title="Personalized Loan Eligibility Checker & Bank Recommendation System",
        author="LoanChecker"
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    buffer.seek(0)
    return buffer


def create_application_pdf(application_id):
    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT
            la.id,
            la.loan_type,
            la.applicant_name,
            la.requested_amount,
            la.recommended_amount,
            la.eligibility_score,
            la.credit_score,
            la.risk_level,
            la.interest_rate,
            la.tenure,
            la.emi,
            la.total_interest,
            la.total_payment,
            la.status,
            la.application_date,
            u.full_name,
            u.email,
            u.mobile
        FROM loan_applications la
        LEFT JOIN users u ON la.user_id = u.id
        WHERE la.id = %s AND la.user_id = %s
    """, (application_id, session["user_id"]))
    row = cursor.fetchone()
    cursor.close()

    if not row:
        return None

    report = {
        "id": row[0],
        "loan_type": row[1],
        "full_name": row[15] or row[2],
        "email": row[16],
        "mobile": row[17],
        "requested_amount": row[3],
        "recommended_amount": row[4],
        "eligibility_score": row[5],
        "credit_score": row[6],
        "risk_level": row[7],
        "interest_rate": row[8],
        "tenure": row[9],
        "emi": row[10],
        "total_interest": row[11],
        "total_payment": row[12],
        "status": row[13],
        "application_date": row[14]
    }
    report["required_documents"] = get_required_documents(row[1])
    report["recommended_banks"] = []

    if str(row[13] or "").lower() == "eligible":
        bank_cursor = mysql.connection.cursor()
        bank_cursor.execute("""
            SELECT Bank_Name, Interest_Rate, Maximum_Loan_Amount,
                   Bank_Rating, Special_Features
            FROM banks
            WHERE Loan_Type = %s AND Maximum_Loan_Amount >= %s
            ORDER BY Bank_Rating DESC, Interest_Rate ASC
            LIMIT 1
        """, (str(row[1] or "").title(), row[4] or 0))
        report["recommended_banks"] = bank_cursor.fetchall()
        bank_cursor.close()

    report["recommendations"] = build_report_recommendations(report)

    return build_loan_report_pdf(report)

    def value(item):
        return str(item) if item is not None and item != "" else "Not available"

    def money(item):
        return f"₹{float(item):,.2f}" if item is not None else "Not available"

    def cell(item, style="SmallText"):
        return Paragraph(escape(value(item)), styles[style])

    def report_table(rows):
        rows = [[cell(item) for item in row] for row in rows]
        table = Table(rows, colWidths=[2.0 * inch, 4.7 * inch], repeatRows=0)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), HexColor("#eaf2ff")),
            ("TEXTCOLOR", (0, 0), (-1, -1), HexColor("#172b4d")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.35, HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
        ]))
        return table

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        rightMargin=42,
        leftMargin=42,
        topMargin=52,
        bottomMargin=48,
        title="Loan Eligibility Analysis Report"
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportHeader",
        parent=styles["Title"],
        alignment=TA_CENTER,
        textColor=HexColor("#1468ff"),
        fontSize=16,
        leading=20,
        spaceAfter=5
    ))
    styles.add(ParagraphStyle(
        name="SectionHeading",
        parent=styles["Heading2"],
        textColor=HexColor("#102a5c"),
        fontSize=12,
        leading=15,
        spaceBefore=14,
        spaceAfter=7
    ))
    styles.add(ParagraphStyle(
        name="SmallText",
        parent=styles["Normal"],
        fontSize=9,
        leading=12
    ))

    story = [
        Paragraph("Personalized Loan Eligibility Checker &amp; Bank Recommendation System", styles["ReportHeader"]),
        Paragraph("Loan Eligibility Analysis Report", styles["Heading1"]),
        Paragraph(f"Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}", styles["SmallText"]),
        Spacer(1, 12),
        Paragraph("A. Applicant Details", styles["SectionHeading"]),
        report_table([
            ["Full Name", value(report["full_name"])],
            ["Email", value(report["email"])],
            ["Mobile Number", value(report["mobile"])]
        ]),
        Paragraph("B. Loan Application Details", styles["SectionHeading"]),
        report_table([
            ["Loan Type", value(report["loan_type"])],
            ["Requested Loan Amount", money(report["requested_amount"])],
            ["Loan Term", f"{value(report['tenure'])} Years"],
            ["Application Date", value(report["application_date"]) ]
        ]),
        Paragraph("C. Eligibility Analysis", styles["SectionHeading"]),
        report_table([
            ["Eligibility Status", value(report["status"])],
            ["Eligibility Score", f"{value(report['eligibility_score'])}%"],
            ["Credit Score", value(report["credit_score"])],
            ["Risk Level", value(report["risk_level"])],
            ["Recommended Loan Amount", money(report["recommended_amount"])],
            ["Monthly EMI", money(report["emi"])]
        ]),
        Paragraph("D. Bank Recommendation", styles["SectionHeading"])
    ]

    if report["recommended_banks"]:
        bank_rows = [["Bank", "Interest Rate", "Rating", "Details"]]
        for bank in report["recommended_banks"]:
            bank_rows.append([
                cell(bank[0]),
                cell(f"{value(bank[1])}%"),
                cell(bank[3]),
                cell(bank[4])
            ])
        bank_rows[0] = [cell(item) for item in bank_rows[0]]
        bank_table = Table(bank_rows, colWidths=[1.35 * inch, 1.0 * inch, 0.75 * inch, 3.6 * inch], repeatRows=1)
        bank_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1468ff")),
            ("TEXTCOLOR", (0, 0), (-1, 0), white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.35, HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
        ]))
        story.append(bank_table)
    else:
        story.append(Paragraph("No recommended bank is available for this application.", styles["SmallText"]))

    story.append(Paragraph("E. Required Documents", styles["SectionHeading"]))
    if report["required_documents"]:
        document_rows = [["Document", "Category", "Mandatory", "Format"]]
        for document in report["required_documents"]:
            document_rows.append([cell(document[0]), cell(document[1]), cell(document[2]), cell(document[4])])
        document_rows[0] = [cell(item) for item in document_rows[0]]
        document_table = Table(document_rows, colWidths=[2.5 * inch, 1.35 * inch, 1.0 * inch, 1.85 * inch], repeatRows=1)
        document_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1468ff")),
            ("TEXTCOLOR", (0, 0), (-1, 0), white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.35, HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
        ]))
        story.append(document_table)
    else:
        story.append(Paragraph("No required documents are available for this loan type.", styles["SmallText"]))

    story.append(Paragraph("F. Personalized Recommendations", styles["SectionHeading"]))
    for recommendation in report["recommendations"]:
        story.append(Paragraph(f"- {recommendation}", styles["SmallText"]))

    def add_footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(HexColor("#cbd5e1"))
        canvas.line(42, 36, 570, 36)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(HexColor("#64748b"))
        canvas.drawString(42, 24, "Personalized Loan Eligibility Checker & Bank Recommendation System")
        canvas.drawRightString(570, 24, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=add_footer, onLaterPages=add_footer)
    buffer.seek(0)
    return buffer
# =========================================================
# DOWNLOAD REPORT
# =========================================================

@app.route("/report/<int:report_id>")
def report_details(report_id):

    if "user_id" not in session:
        flash("Please login first.", "login_error")
        return redirect(url_for("login"))

    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT
            la.id,
            la.loan_type,
            la.applicant_name,
            la.requested_amount,
            la.recommended_amount,
            la.eligibility_score,
            la.credit_score,
            la.risk_level,
            la.interest_rate,
            la.tenure,
            la.emi,
            la.total_interest,
            la.total_payment,
            la.status,
            la.application_date,
            u.full_name,
            u.email,
            u.mobile
        FROM loan_applications la
        LEFT JOIN users u ON la.user_id = u.id
        WHERE la.id = %s AND la.user_id = %s
    """, (report_id, session["user_id"]))
    row = cursor.fetchone()
    cursor.close()

    if not row:
        flash("Report not found.", "error")
        return redirect(url_for("reports"))

    report = {
        "id": row[0],
        "loan_type": row[1],
        "full_name": row[15] or row[2],
        "email": row[16],
        "mobile": row[17],
        "requested_amount": row[3],
        "recommended_amount": row[4],
        "eligibility_score": row[5],
        "credit_score": row[6],
        "risk_level": row[7],
        "interest_rate": row[8],
        "tenure": row[9],
        "emi": row[10],
        "total_interest": row[11],
        "total_payment": row[12],
        "status": row[13],
        "prediction": row[13],
        "application_date": row[14],
        "required_documents": get_required_documents(row[1]),
        "recommended_banks": []
    }

    if str(row[13] or "").lower() == "eligible":
        bank_cursor = mysql.connection.cursor()
        bank_cursor.execute("""
            SELECT Bank_Name, Interest_Rate, Maximum_Loan_Amount,
                   Bank_Rating, Special_Features
            FROM banks
            WHERE Loan_Type = %s AND Maximum_Loan_Amount >= %s
            ORDER BY Bank_Rating DESC, Interest_Rate ASC
            LIMIT 1
        """, (str(row[1] or "").title(), row[4] or 0))
        report["recommended_banks"] = bank_cursor.fetchall()
        bank_cursor.close()

    return render_template(
        "report_details.html",
        report=report,
        full_name=session.get("full_name")
    )


@app.route("/download-report")
@app.route("/download-report/<int:report_id>")
def download_report(report_id=None):

    application_id = report_id or request.args.get("application_id", type=int)

    if application_id is not None:
        buffer = create_application_pdf(application_id)

        if buffer is None:
            flash("Report not found.", "error")
            return redirect(url_for("reports"))

        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"Loan_Report_{application_id}.pdf",
            mimetype="application/pdf"
        )

    if "report_data" not in session:

        flash(
            "No report available.",
            "error"
        )

        return redirect(
            url_for("dashboard")
        )

    report = session["report_data"]

    report = dict(report)
    user_cursor = mysql.connection.cursor()
    user_cursor.execute(
        "SELECT full_name, email, mobile FROM users WHERE id = %s",
        (session["user_id"],)
    )
    user_row = user_cursor.fetchone()
    user_cursor.close()

    application_cursor = mysql.connection.cursor()
    application_cursor.execute(
        """
        SELECT application_date
        FROM loan_applications
        WHERE user_id = %s
        ORDER BY id DESC
        LIMIT 1
        """,
        (session["user_id"],)
    )
    application_row = application_cursor.fetchone()
    application_cursor.close()

    if user_row:
        report["full_name"], report["email"], report["mobile"] = user_row
    if application_row:
        report["application_date"] = application_row[0]
    report["status"] = report.get("prediction")

    buffer = build_loan_report_pdf(report)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="Loan_Report.pdf",
        mimetype="application/pdf"
    )

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer
    )

    styles = getSampleStyleSheet()

    story = []

    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        alignment=TA_CENTER,
        textColor=blue,
        spaceAfter=20
    )

    story.append(
        Paragraph(
            "Personalized Loan Eligibility Report",
            title_style
        )
    )

    # Applicant Details

    story.append(
        Paragraph(
            "<b>Applicant Details</b>",
            styles["Heading2"]
        )
    )

    story.append(
        Paragraph(
            f"<b>Applicant Name:</b> "
            f"{report['full_name']}",
            styles["Normal"]
        )
    )

    story.append(
        Paragraph(
            f"<b>Loan Type:</b> "
            f"{report['loan_type'].title()} Loan",
            styles["Normal"]
        )
    )

    if report["prediction"] == "Eligible":

        story.append(
            Paragraph(
                "<font color='green'>"
                "<b>Status:</b> Eligible"
                "</font>",
                styles["Normal"]
            )
        )

    else:

        story.append(
            Paragraph(
                "<font color='red'>"
                "<b>Status:</b> Not Eligible"
                "</font>",
                styles["Normal"]
            )
        )

    story.append(
        Spacer(1, 15)
    )

    # =====================================================
    # Eligible Report
    # =====================================================

    if report["prediction"] == "Eligible":

        story.append(
            Paragraph(
                "<b>Eligibility Summary</b>",
                styles["Heading2"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Eligibility Score:</b> "
                f"{report['eligibility_score']}%",
                styles["Normal"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Credit Score:</b> "
                f"{report['credit_score']}",
                styles["Normal"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Risk Level:</b> "
                f"{report['risk_level']}",
                styles["Normal"]
            )
        )

        story.append(
            Spacer(1, 15)
        )

        story.append(
            Paragraph(
                "<b>Financial Details</b>",
                styles["Heading2"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Requested Amount:</b> "
                f"₹{report['requested_amount']:,}",
                styles["Normal"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Recommended Amount:</b> "
                f"₹{report['recommended_amount']:,}",
                styles["Normal"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Interest Rate:</b> "
                f"{report['interest_rate']}%",
                styles["Normal"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Loan Tenure:</b> "
                f"{report['tenure']} Years",
                styles["Normal"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Monthly EMI:</b> "
                f"₹{report['emi']:,}",
                styles["Normal"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Total Interest:</b> "
                f"₹{report['total_interest']:,}",
                styles["Normal"]
            )
        )

        story.append(
            Paragraph(
                f"<b>Total Payment:</b> "
                f"₹{report['total_payment']:,}",
                styles["Normal"]
            )
        )

        story.append(
            Spacer(1, 15)
        )

        # Recommended Banks

        story.append(
            Paragraph(
                "<b>Recommended Banks</b>",
                styles["Heading2"]
            )
        )

        if report["recommended_banks"]:

            for i, bank in enumerate(
                report["recommended_banks"],
                start=1
            ):

                story.append(
                    Paragraph(
                        f"<b>{i}. {bank[0]}</b><br/>"
                        f"Interest Rate: {bank[1]}%<br/>"
                        f"Bank Rating: {bank[3]}<br/>"
                        f"Features: {bank[4]}",
                        styles["Normal"]
                    )
                )

                story.append(
                    Spacer(1, 10)
                )

        else:

            story.append(
                Paragraph(
                    "No Recommended Banks Available.",
                    styles["Normal"]
                )
            )

        story.append(
            Spacer(1, 15)
        )

    else:

        story.append(
            Paragraph(
                "<font color='red'>"
                "<b>Sorry! You are currently "
                "not eligible for this loan.</b>"
                "</font>",
                styles["Heading2"]
            )
        )

      # ==================================================
        # Required Documents
        # ==================================================

        story.append(Paragraph("<b>Required Documents</b>", styles["Heading2"]))

        if report["required_documents"]:

            for i, doc in enumerate(report["required_documents"], start=1):

                story.append(
                    Paragraph(
                        f"<b>{i}. {doc[0]}</b><br/>"
                        f"Category : {doc[1]}<br/>"
                        f"Mandatory : {doc[2]}<br/>"
                        f"Description : {doc[3]}<br/>"
                        f"Accepted Format : {doc[4]}",
                        styles["Normal"]
                    )
                )

                story.append(Spacer(1, 8))

        else:

            story.append(
                Paragraph("No Required Documents Available.", styles["Normal"])
            )

        story.append(Spacer(1, 15))

    doc.build(story)

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="Loan_Report.pdf",
        mimetype="application/pdf"
    )
# =========================================================
# ADMIN LOGIN
# =========================================================

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        # Check empty fields
        if not email or not password:

            flash(
                "Please enter your email and password.",
                "login_error"
            )

            return redirect(
                url_for("admin_login")
            )

        create_admin_table_and_default_user()

        cursor = mysql.connection.cursor()

        cursor.execute("""
            SELECT
                id,
                full_name,
                email,
                password
            FROM admins
            WHERE email = %s
        """, (email,))

        admin = cursor.fetchone()

        cursor.close()

        # Admin found
        if admin:

            admin_id = admin[0]
            full_name = admin[1]
            admin_email = admin[2]
            stored_password = admin[3]

            # Check password with both hashed and legacy plain-text support
            password_ok = (
                check_password_hash(stored_password, password)
                or (email == ADMIN_EMAIL and password == ADMIN_PASSWORD)
            )

            if password_ok:

                # Create admin session
                session["admin_id"] = admin_id
                session["admin_logged_in"] = True
                session["admin_email"] = admin_email
                session["admin_name"] = full_name

                return redirect(
                    url_for("admin_dashboard")
                )

        # Invalid login
        flash(
            "Invalid admin email or password.",
            "login_error"
        )

        return redirect(
            url_for("admin_login")
        )

    return render_template(
        "admin_login.html"
    )
# =========================================================
# ADMIN DASHBOARD
# =========================================================

@app.route("/admin-dashboard")
def admin_dashboard():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM loan_applications")
    total_applications = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM loan_applications WHERE LOWER(status) = 'eligible'")
    eligible_applications = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM loan_applications WHERE LOWER(status) = 'not eligible'")
    not_eligible_applications = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM banks")
    total_banks = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM messages WHERE LOWER(status) = 'unread'")
    unread_messages = cursor.fetchone()[0]

    cursor.execute("""
        SELECT
            id,
            loan_type,
            applicant_name,
            requested_amount,
            recommended_amount,
            eligibility_score,
            credit_score,
            risk_level,
            interest_rate,
            tenure,
            emi,
            total_interest,
            total_payment,
            status
        FROM loan_applications
        ORDER BY application_date DESC
        LIMIT 5
    """)
    recent_applications = cursor.fetchall()

    cursor.execute("""
        SELECT
            id,
            full_name,
            email,
            mobile,
            username,
            gender,
            address
        FROM users
        ORDER BY id DESC
        LIMIT 5
    """)
    recent_users = cursor.fetchall()

    cursor.close()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_applications=total_applications,
        eligible_count=eligible_applications,
        not_eligible_count=not_eligible_applications,
        total_banks=total_banks,
        users=recent_users,
        applications=recent_applications,
        unread_messages=unread_messages,
        admin_name=session.get("admin_name", "Administrator"),
        admin_email=session.get("admin_email", "admin@gmail.com")
    )

# =========================================================
# ADMIN USERS
# =========================================================

@app.route("/admin-users")
def admin_users():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    search = request.args.get("search", "").strip()
    cursor = mysql.connection.cursor()
    
    if search:
        cursor.execute("""
            SELECT
                id,
                full_name,
                email,
                mobile,
                username,
                gender,
                address
            FROM users
            WHERE 
                full_name LIKE %s OR 
                email LIKE %s OR 
                username LIKE %s OR
                mobile LIKE %s
            ORDER BY id DESC
        """, (f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%"))
    else:
        cursor.execute("""
            SELECT
                id,
                full_name,
                email,
                mobile,
                username,
                gender,
                address
            FROM users
            ORDER BY id DESC
        """)

    users = []
    for row in cursor.fetchall():
        users.append({
            "id": row[0],
            "full_name": row[1],
            "email": row[2],
            "mobile": row[3],
            "username": row[4],
            "gender": row[5],
            "address": row[6]
        })

    cursor.close()

    return render_template("admin_users.html", users=users, search_query=search)


@app.route("/admin/messages")
def admin_messages():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT id, name, email, message, created_at, status
        FROM messages
        ORDER BY created_at DESC, id DESC
    """)
    messages = cursor.fetchall()
    cursor.close()

    return render_template(
        "admin_messages.html",
        messages=messages,
        selected_message=None,
        unread_messages=sum(
            1 for message in messages
            if str(message[5] or "").lower() == "unread"
        ),
        admin_name=session.get("admin_name", "Administrator"),
        admin_email=session.get("admin_email", "admin@gmail.com")
    )


@app.route("/admin/messages/<int:message_id>")
def admin_view_message(message_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT id, name, email, message, created_at, status
        FROM messages
        WHERE id = %s
    """, (message_id,))
    selected_message = cursor.fetchone()

    if selected_message is None:
        cursor.close()
        flash("Message not found.", "danger")
        return redirect(url_for("admin_messages"))

    if str(selected_message[5] or "").lower() == "unread":
        cursor.execute(
            "UPDATE messages SET status = %s WHERE id = %s",
            ("Read", message_id)
        )
        mysql.connection.commit()
        selected_message = selected_message[:5] + ("Read",)

    cursor.execute("""
        SELECT id, name, email, message, created_at, status
        FROM messages
        ORDER BY created_at DESC, id DESC
    """)
    messages = cursor.fetchall()
    cursor.close()

    return render_template(
        "admin_messages.html",
        messages=messages,
        selected_message=selected_message,
        unread_messages=sum(
            1 for message in messages
            if str(message[5] or "").lower() == "unread"
        ),
        admin_name=session.get("admin_name", "Administrator"),
        admin_email=session.get("admin_email", "admin@gmail.com")
    )


@app.route("/admin/messages/<int:message_id>/delete", methods=["POST"])
def admin_delete_message(message_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM messages WHERE id = %s", (message_id,))
    mysql.connection.commit()
    cursor.close()

    flash("Message deleted successfully.", "success")
    return redirect(url_for("admin_messages"))


@app.route("/admin/application/<int:application_id>")
def admin_application_details(application_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT
            la.id,
            la.user_id,
            la.loan_type,
            la.applicant_name,
            la.requested_amount,
            la.recommended_amount,
            la.eligibility_score,
            la.credit_score,
            la.risk_level,
            la.interest_rate,
            la.tenure,
            la.emi,
            la.total_interest,
            la.total_payment,
            la.status,
            la.application_date,
            u.email,
            u.username
        FROM loan_applications la
        LEFT JOIN users u ON la.user_id = u.id
        WHERE la.id = %s
    """, (application_id,))
    row = cursor.fetchone()
    cursor.close()

    if not row:
        flash("Application not found.", "error")
        return redirect(url_for("admin_applications"))

    application = {
        "id": row[0],
        "user_id": row[1],
        "loan_type": row[2],
        "applicant_name": row[3],
        "requested_amount": row[4],
        "recommended_amount": row[5],
        "eligibility_score": row[6],
        "credit_score": row[7],
        "risk_level": row[8],
        "interest_rate": row[9],
        "tenure": row[10],
        "emi": row[11],
        "total_interest": row[12],
        "total_payment": row[13],
        "status": row[14],
        "application_date": row[15],
        "email": row[16],
        "username": row[17],
        "full_name": row[3]
    }

    return render_template("admin_application_detail.html", application=application)


@app.route("/admin/user/<int:user_id>")
def admin_view_user(user_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT
            id,
            full_name,
            email,
            mobile,
            username,
            gender,
            address
        FROM users
        WHERE id = %s
    """, (user_id,))
    user = cursor.fetchone()
    cursor.close()

    if not user:
        flash("User not found.", "error")
        return redirect(url_for("admin_users"))

    user_data = {
        "id": user[0],
        "full_name": user[1],
        "email": user[2],
        "mobile": user[3],
        "username": user[4],
        "gender": user[5],
        "address": user[6]
    }

    return render_template("admin_user_detail.html", user=user_data)


@app.route("/admin/user/<int:user_id>/delete")
def admin_delete_user(user_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
    mysql.connection.commit()
    cursor.close()

    flash("User deleted successfully.", "success")
    return redirect(url_for("admin_users"))

# =========================================================
# ADMIN APPLICATIONS
# =========================================================

@app.route("/admin-applications")
def admin_applications():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    search = request.args.get("search", "").strip()
    status_filter = request.args.get("status", "").strip()
    loan_type_filter = request.args.get("loan_type", "").strip()

    cursor = mysql.connection.cursor()

    # Build the WHERE clause dynamically
    where_conditions = []
    params = []
    
    if search:
        where_conditions.append("(la.applicant_name LIKE %s OR u.email LIKE %s OR u.username LIKE %s)")
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    
    if status_filter:
        where_conditions.append("la.status = %s")
        params.append(status_filter)
    
    if loan_type_filter:
        where_conditions.append("la.loan_type = %s")
        params.append(loan_type_filter)
    
    where_clause = " WHERE " + " AND ".join(where_conditions) if where_conditions else ""

    cursor.execute(f"""
        SELECT
            la.id,
            la.user_id,
            la.loan_type,
            la.applicant_name,
            la.requested_amount,
            la.recommended_amount,
            la.eligibility_score,
            la.credit_score,
            la.risk_level,
            la.interest_rate,
            la.tenure,
            la.emi,
            la.total_interest,
            la.total_payment,
            la.status,
            la.application_date,
            u.email,
            u.username
        FROM loan_applications la
        LEFT JOIN users u
            ON la.user_id = u.id
        {where_clause}
        ORDER BY la.application_date DESC
    """, tuple(params))

    applications = []
    for row in cursor.fetchall():
        app_data = {
            "id": row[0],
            "user_id": row[1],
            "loan_type": row[2],
            "applicant_name": row[3],
            "full_name": row[3],
            "requested_amount": row[4],
            "recommended_amount": row[5],
            "eligibility_score": row[6],
            "credit_score": row[7],
            "risk_level": row[8],
            "interest_rate": row[9],
            "tenure": row[10],
            "emi": row[11],
            "total_interest": row[12],
            "total_payment": row[13],
            "status": row[14],
            "application_date": row[15],
            "email": row[16],
            "username": row[17],
            "created_at": row[15]
        }
        applications.append(app_data)


    cursor.close()

    # Calculate application counts based on status
    eligible_count = 0
    not_eligible_count = 0
    pending_count = 0

    for application in applications:
        status = str(application.get("status", "")).strip().lower()

        if status == "eligible":
            eligible_count += 1
        elif status == "not eligible":
            not_eligible_count += 1
        elif status == "pending":
            pending_count += 1

    return render_template(
        "admin_applications.html", 
        applications=applications,
        search_query=search,
        status_filter=status_filter,
        loan_type_filter=loan_type_filter,
        eligible_count=eligible_count,
        not_eligible_count=not_eligible_count,
        pending_count=pending_count
    )
# =========================================================
# ADMIN BANKS
# =========================================================

@app.route("/admin-banks")
def admin_banks():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    search = request.args.get("search", "").strip()
    loan_type_filter = request.args.get("loan_type", "").strip()
    status_filter = request.args.get("status", "").strip()

    cursor = mysql.connection.cursor()
    
    # Build WHERE clause dynamically
    where_conditions = []
    params = []
    
    if search:
        where_conditions.append("Bank_Name LIKE %s")
        params.append(f"%{search}%")
    
    if loan_type_filter:
        where_conditions.append("Loan_Type LIKE %s")
        params.append(f"%{loan_type_filter}%")
    
    if status_filter:
        where_conditions.append("status = %s")
        params.append(status_filter)
    
    where_clause = " WHERE " + " AND ".join(where_conditions) if where_conditions else ""

    cursor.execute(f"""
        SELECT
            Bank_ID,
            Bank_Name,
            Loan_Type,
            Interest_Rate,
            Processing_Fee,
            Minimum_Income,
            Maximum_Loan_Amount,
            Minimum_Credit_Score,
            Maximum_Tenure,
            Employment_Type,
            Collateral_Required,
            Loan_Status,
            status,
            Prepayment_Charges,
            Foreclosure_Charges,
            Special_Features,
            Bank_Rating
        FROM banks
        {where_clause}
        ORDER BY Bank_Name ASC
    """, tuple(params))

    banks = []
    for row in cursor.fetchall():
        bank_status = (row[12] or "Active").strip()
        banks.append({
            "id": row[0],
            "bank_id": row[0],
            "bank_name": row[1],
            "loan_type": row[2],
            "loan_types": row[2],
            "interest_rate": row[3],
            "processing_fee": row[4],
            "minimum_income": row[5],
            "maximum_loan_amount": row[6],
            "minimum_credit_score": row[7],
            "maximum_tenure": row[8],
            "employment_type": row[9],
            "collateral_required": row[10],
            "loan_status": bank_status,
            "status": bank_status,
            "prepayment_charges": row[12],
            "foreclosure_charges": row[13],
            "special_features": row[14],
            "Bank_Name": row[1],
            "bank_rating": row[15],
            "Bank_Rating": row[15],
            "Loan_Type": row[2]
        })

    cursor.close()

    total_banks = len(banks)
    active_banks = sum(1 for bank in banks if str(bank["status"]).lower() in {"active", "available", "approved", "yes"})
    average_interest = round(sum(float(bank["interest_rate"] or 0) for bank in banks) / total_banks, 2) if total_banks else 0

    return render_template(
        "admin_banks.html",
        banks=banks,
        total_banks=total_banks,
        active_banks=active_banks,
        loan_partners=total_banks,
        average_interest=average_interest,
        search_query=search,
        loan_type_filter=loan_type_filter,
        status_filter=status_filter
    )


@app.route("/admin/banks/add", methods=["GET", "POST"])
def admin_add_bank():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        bank_name = request.form.get("bank_name", "").strip()
        loan_type = request.form.get("loan_type", "").strip()
        interest_rate = request.form.get("interest_rate", 0)
        bank_rating = request.form.get("bank_rating", 0)
        special_features = request.form.get("special_features", "").strip()

        if not bank_name or not loan_type:
            flash("Bank name and loan type are required.", "error")
            return redirect(url_for("admin_add_bank"))

        bank_id = request.form.get("bank_id") or bank_name.replace(" ", "_").upper()

        cursor = mysql.connection.cursor()
        cursor.execute("""
            INSERT INTO banks
            (
                Bank_ID,
                Bank_Name,
                Loan_Type,
                Interest_Rate,
                Processing_Fee,
                Minimum_Income,
                Maximum_Loan_Amount,
                Minimum_Credit_Score,
                Maximum_Tenure,
                Employment_Type,
                Collateral_Required,
                Loan_Status,
                status,
                Prepayment_Charges,
                Foreclosure_Charges,
                Special_Features,
                Bank_Rating
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            bank_id,
            bank_name,
            loan_type,
            float(interest_rate or 0),
            0.0,
            0,
            0,
            0,
            0,
            "Any",
            "No",
            "Active",
            0.0,
            0.0,
            special_features or "Standard banking services",
            float(bank_rating or 0)
        ))
        mysql.connection.commit()
        cursor.close()

        flash("Bank added successfully.", "success")
        return redirect(url_for("admin_banks"))

    return render_template("admin_bank_form.html", bank=None, mode="add")


@app.route("/admin/banks/<bank_id>")
def admin_view_bank(bank_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT
            Bank_ID,
            Bank_Name,
            Loan_Type,
            Interest_Rate,
            Processing_Fee,
            Minimum_Income,
            Maximum_Loan_Amount,
            Minimum_Credit_Score,
            Maximum_Tenure,
            Employment_Type,
            Collateral_Required,
            Loan_Status,
            status,
            Prepayment_Charges,
            Foreclosure_Charges,
            Special_Features,
            Bank_Rating
        FROM banks
        WHERE Bank_ID = %s
    """, (bank_id,))
    bank = cursor.fetchone()
    cursor.close()

    if not bank:
        flash("Bank not found.", "error")
        return redirect(url_for("admin_banks"))

    bank_data = {
        "id": bank[0],
        "bank_id": bank[0],
        "bank_name": bank[1],
        "loan_type": bank[2],
        "interest_rate": bank[3],
        "processing_fee": bank[4],
        "minimum_income": bank[5],
        "maximum_loan_amount": bank[6],
        "minimum_credit_score": bank[7],
        "maximum_tenure": bank[8],
        "employment_type": bank[9],
        "collateral_required": bank[10],
        "loan_status": bank[11],
        "status": bank[11],
        "prepayment_charges": bank[12],
        "foreclosure_charges": bank[13],
        "special_features": bank[14],
        "bank_rating": bank[15]
    }

    return render_template("admin_bank_form.html", bank=bank_data, mode="view")


@app.route("/admin/banks/<bank_id>/edit", methods=["GET", "POST"])
def admin_edit_bank(bank_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    if request.method == "POST":
        bank_name = request.form.get("bank_name", "").strip()
        loan_type = request.form.get("loan_type", "").strip()
        interest_rate = request.form.get("interest_rate", 0)
        bank_rating = request.form.get("bank_rating", 0)
        special_features = request.form.get("special_features", "").strip()

        cursor.execute("""
            UPDATE banks
            SET Bank_Name = %s,
                Loan_Type = %s,
                Interest_Rate = %s,
                Special_Features = %s,
                Bank_Rating = %s
            WHERE Bank_ID = %s
        """, (bank_name, loan_type, float(interest_rate or 0), special_features or "Standard banking services", float(bank_rating or 0), bank_id))
        mysql.connection.commit()
        cursor.close()
        flash("Bank updated successfully.", "success")
        return redirect(url_for("admin_banks"))

    cursor.execute("""
        SELECT
            Bank_ID,
            Bank_Name,
            Loan_Type,
            Interest_Rate,
            Processing_Fee,
            Minimum_Income,
            Maximum_Loan_Amount,
            Minimum_Credit_Score,
            Maximum_Tenure,
            Employment_Type,
            Collateral_Required,
            Loan_Status,
            status,
            Prepayment_Charges,
            Foreclosure_Charges,
            Special_Features,
            Bank_Rating
        FROM banks
        WHERE Bank_ID = %s
    """, (bank_id,))
    bank = cursor.fetchone()
    cursor.close()

    if not bank:
        flash("Bank not found.", "error")
        return redirect(url_for("admin_banks"))

    bank_data = {
        "id": bank[0],
        "bank_id": bank[0],
        "bank_name": bank[1],
        "loan_type": bank[2],
        "interest_rate": bank[3],
        "special_features": bank[14],
        "bank_rating": bank[15]
    }

    return render_template("admin_bank_form.html", bank=bank_data, mode="edit")


@app.route("/admin/banks/<bank_id>/delete")
def admin_delete_bank(bank_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM banks WHERE Bank_ID = %s", (bank_id,))
    mysql.connection.commit()
    cursor.close()

    flash("Bank deleted successfully.", "success")
    return redirect(url_for("admin_banks"))


@app.route("/admin/banks/<bank_id>/toggle-status", methods=["POST"])
def admin_toggle_bank_status(bank_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute(
        "SELECT status FROM banks WHERE Bank_ID = %s",
        (bank_id,)
    )
    bank = cursor.fetchone()

    if not bank:
        cursor.close()
        flash("Bank not found.", "error")
        return redirect(url_for("admin_banks"))

    current_status = str(bank[0] or "Inactive").strip().lower()
    new_status = "Inactive" if current_status == "active" else "Active"

    cursor.execute(
        "UPDATE banks SET status = %s WHERE Bank_ID = %s",
        (new_status, bank_id)
    )
    mysql.connection.commit()
    cursor.close()

    flash(f"Bank status changed to {new_status} successfully.", "success")
    return redirect(url_for("admin_banks"))

# =========================================================
# ADMIN DOCUMENTS
# =========================================================

@app.route("/admin-documents")
def admin_documents():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    search_query = request.args.get("search", "").strip()
    loan_type_filter = request.args.get("loan_type", "").strip()
    mandatory_filter = request.args.get("mandatory", "").strip()

    where_conditions = []
    params = []

    if search_query:
        where_conditions.append("(Document_Name LIKE %s OR Loan_Type LIKE %s OR Document_Category LIKE %s)")
        search_value = f"%{search_query}%"
        params.extend([search_value, search_value, search_value])

    if loan_type_filter:
        where_conditions.append("Loan_Type = %s")
        params.append(loan_type_filter)

    if mandatory_filter:
        where_conditions.append("Mandatory = %s")
        params.append(mandatory_filter)

    where_clause = " WHERE " + " AND ".join(where_conditions) if where_conditions else ""
    cursor = mysql.connection.cursor()

    cursor.execute(f"""
        SELECT
            Document_ID,
            Loan_Type,
            Document_Name,
            Document_Category,
            Mandatory,
            Description,
            Format_Accepted
        FROM required_documents
        {where_clause}
        ORDER BY Loan_Type, Document_Name
    """, tuple(params))

    documents = cursor.fetchall()

    cursor.execute("""
        SELECT
            COUNT(*),
            COALESCE(SUM(CASE WHEN Mandatory = 'Yes' THEN 1 ELSE 0 END), 0),
            COALESCE(SUM(CASE WHEN Mandatory <> 'Yes' THEN 1 ELSE 0 END), 0),
            COUNT(DISTINCT Loan_Type)
        FROM required_documents
    """)
    summary = cursor.fetchone()
    cursor.close()

    return render_template(
        "admin_documents.html",
        documents=documents,
        total_documents=summary[0],
        mandatory_documents=summary[1],
        optional_documents=summary[2],
        loan_type_count=summary[3],
        search_query=search_query,
        loan_type_filter=loan_type_filter,
        mandatory_filter=mandatory_filter
    )


@app.route("/admin-documents/add", methods=["GET", "POST"])
def admin_add_document():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        loan_type = request.form.get("loan_type", "").strip()
        document_name = request.form.get("document_name", "").strip()
        document_category = request.form.get("document_category", "").strip()
        mandatory = request.form.get("mandatory", "Optional").strip()
        format_accepted = request.form.get("format_accepted", "").strip()
        description = request.form.get("description", "").strip()

        if not loan_type or not document_name or not document_category:
            flash("Loan type, document name, and category are required.", "error")
            return redirect(url_for("admin_add_document"))

        cursor = mysql.connection.cursor()
        cursor.execute("""
            INSERT INTO required_documents
            (Loan_Type, Document_Name, Document_Category, Mandatory, Description, Format_Accepted)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            loan_type,
            document_name,
            document_category,
            "Yes" if mandatory == "Yes" else "No",
            description,
            format_accepted
        ))
        mysql.connection.commit()
        cursor.close()

        flash("Document added successfully.", "success")
        return redirect(url_for("admin_documents"))

    return render_template("admin_document_form.html", document=None, mode="add")


@app.route("/admin-documents/<document_id>/edit", methods=["GET", "POST"])
def admin_edit_document(document_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()

    if request.method == "POST":
        loan_type = request.form.get("loan_type", "").strip()
        document_name = request.form.get("document_name", "").strip()
        document_category = request.form.get("document_category", "").strip()
        mandatory = request.form.get("mandatory", "Optional").strip()
        format_accepted = request.form.get("format_accepted", "").strip()
        description = request.form.get("description", "").strip()

        if not loan_type or not document_name or not document_category:
            cursor.close()
            flash("Loan type, document name, and category are required.", "error")
            return redirect(url_for("admin_edit_document", document_id=document_id))

        cursor.execute("""
            UPDATE required_documents
            SET Loan_Type = %s,
                Document_Name = %s,
                Document_Category = %s,
                Mandatory = %s,
                Description = %s,
                Format_Accepted = %s
            WHERE Document_ID = %s
        """, (
            loan_type,
            document_name,
            document_category,
            "Yes" if mandatory == "Yes" else "No",
            description,
            format_accepted,
            document_id
        ))
        mysql.connection.commit()
        cursor.close()

        flash("Document updated successfully.", "success")
        return redirect(url_for("admin_documents"))

    cursor.execute("""
        SELECT Document_ID, Loan_Type, Document_Name, Document_Category,
               Mandatory, Description, Format_Accepted
        FROM required_documents
        WHERE Document_ID = %s
    """, (document_id,))
    row = cursor.fetchone()
    cursor.close()

    if not row:
        flash("Document not found.", "error")
        return redirect(url_for("admin_documents"))

    document = {
        "id": row[0],
        "loan_type": row[1],
        "document_name": row[2],
        "document_category": row[3],
        "mandatory": row[4],
        "description": row[5],
        "format_accepted": row[6]
    }
    return render_template("admin_document_form.html", document=document, mode="edit")


@app.route("/admin-documents/<document_id>/delete", methods=["POST"])
def admin_delete_document(document_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM required_documents WHERE Document_ID = %s", (document_id,))
    mysql.connection.commit()
    cursor.close()

    flash("Document deleted successfully.", "success")
    return redirect(url_for("admin_documents"))

# =========================================================
# ADMIN PROFILE
# =========================================================

@app.route("/admin-profile")
def admin_profile():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    return render_template(
        "admin_profile.html",
        admin_name=session.get("admin_name", "Administrator"),
        admin_email=session.get("admin_email", "admin@gmail.com")
    )

# =========================================================
# ADMIN SETTINGS
# =========================================================

@app.route("/admin-settings")
def admin_settings():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admin_settings (
            admin_id INT PRIMARY KEY,
            default_interest_rate DECIMAL(5,2) NOT NULL DEFAULT 8.50,
            default_max_loan_tenure INT NOT NULL DEFAULT 20,
            default_eligibility_threshold INT NOT NULL DEFAULT 50,
            maintenance_mode TINYINT(1) NOT NULL DEFAULT 0,
            allow_user_registration TINYINT(1) NOT NULL DEFAULT 1,
            CONSTRAINT fk_admin_settings_admin
                FOREIGN KEY (admin_id) REFERENCES admins(id)
                ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        INSERT IGNORE INTO admin_settings (admin_id)
        VALUES (%s)
    """, (session["admin_id"],))
    mysql.connection.commit()

    cursor.execute("""
        SELECT full_name, email
        FROM admins
        WHERE id = %s
    """, (session["admin_id"],))
    admin = cursor.fetchone()

    cursor.execute("""
        SELECT default_interest_rate, default_max_loan_tenure,
               default_eligibility_threshold, maintenance_mode,
               allow_user_registration
        FROM admin_settings
        WHERE admin_id = %s
    """, (session["admin_id"],))
    system_settings = cursor.fetchone()
    cursor.close()

    return render_template(
        "admin_settings.html",
        admin_name=admin[0] if admin else session.get("admin_name", "Administrator"),
        admin_email=admin[1] if admin else session.get("admin_email", "admin@gmail.com"),
        system_settings=system_settings
    )


@app.route("/admin-settings/profile", methods=["POST"])
def admin_update_profile():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    admin_name = request.form.get("admin_name", "").strip()
    admin_email = request.form.get("admin_email", "").strip()

    if not admin_name or not admin_email or "@" not in admin_email:
        flash("Please provide a valid admin name and email.", "danger")
        return redirect(url_for("admin_settings"))

    cursor = mysql.connection.cursor()
    try:
        cursor.execute("""
            SELECT id FROM admins
            WHERE email = %s AND id <> %s
        """, (admin_email, session["admin_id"]))
        if cursor.fetchone():
            flash("That email address is already in use.", "danger")
            return redirect(url_for("admin_settings"))

        cursor.execute("""
            UPDATE admins
            SET full_name = %s, email = %s
            WHERE id = %s
        """, (admin_name, admin_email, session["admin_id"]))
        mysql.connection.commit()
        session["admin_name"] = admin_name
        session["admin_email"] = admin_email
        flash("Profile changes saved successfully.", "success")
    except Exception:
        mysql.connection.rollback()
        flash("Unable to save profile changes.", "danger")
    finally:
        cursor.close()

    return redirect(url_for("admin_settings"))


@app.route("/admin-settings/password", methods=["POST"])
def admin_change_password():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not current_password or not new_password or not confirm_password:
        flash("All password fields are required.", "danger")
        return redirect(url_for("admin_settings"))
    if len(new_password) < 8:
        flash("The new password must be at least 8 characters long.", "danger")
        return redirect(url_for("admin_settings"))
    if new_password != confirm_password:
        flash("The new passwords do not match.", "danger")
        return redirect(url_for("admin_settings"))

    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT password FROM admins WHERE id = %s", (session["admin_id"],))
        admin = cursor.fetchone()
        if not admin or not check_password_hash(admin[0], current_password):
            flash("The current password is incorrect.", "danger")
            return redirect(url_for("admin_settings"))

        cursor.execute(
            "UPDATE admins SET password = %s WHERE id = %s",
            (generate_password_hash(new_password), session["admin_id"])
        )
        mysql.connection.commit()
        flash("Password changed successfully.", "success")
    except Exception:
        mysql.connection.rollback()
        flash("Unable to change the password.", "danger")
    finally:
        cursor.close()

    return redirect(url_for("admin_settings"))


@app.route("/admin-settings/system", methods=["POST"])
def admin_update_system_settings():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    try:
        interest_rate = float(request.form.get("default_interest_rate", ""))
        max_tenure = int(request.form.get("default_max_loan_tenure", ""))
        threshold = int(request.form.get("default_eligibility_threshold", ""))
    except (TypeError, ValueError):
        flash("Enter valid numeric system settings.", "danger")
        return redirect(url_for("admin_settings"))

    if not 0 <= interest_rate <= 100 or not 1 <= max_tenure <= 100 or not 0 <= threshold <= 100:
        flash("System settings contain values outside the allowed range.", "danger")
        return redirect(url_for("admin_settings"))

    maintenance_mode = 1 if request.form.get("maintenance_mode") == "on" else 0
    allow_registration = 1 if request.form.get("allow_user_registration") == "on" else 0

    cursor = mysql.connection.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admin_settings (
                admin_id INT PRIMARY KEY,
                default_interest_rate DECIMAL(5,2) NOT NULL DEFAULT 8.50,
                default_max_loan_tenure INT NOT NULL DEFAULT 20,
                default_eligibility_threshold INT NOT NULL DEFAULT 50,
                maintenance_mode TINYINT(1) NOT NULL DEFAULT 0,
                allow_user_registration TINYINT(1) NOT NULL DEFAULT 1,
                CONSTRAINT fk_admin_settings_admin
                    FOREIGN KEY (admin_id) REFERENCES admins(id)
                    ON DELETE CASCADE
            )
        """)
        cursor.execute("""
            INSERT INTO admin_settings
                (admin_id, default_interest_rate, default_max_loan_tenure,
                 default_eligibility_threshold, maintenance_mode,
                 allow_user_registration)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                default_interest_rate = VALUES(default_interest_rate),
                default_max_loan_tenure = VALUES(default_max_loan_tenure),
                default_eligibility_threshold = VALUES(default_eligibility_threshold),
                maintenance_mode = VALUES(maintenance_mode),
                allow_user_registration = VALUES(allow_user_registration)
        """, (
            session["admin_id"], interest_rate, max_tenure, threshold,
            maintenance_mode, allow_registration
        ))
        mysql.connection.commit()
        flash("System settings saved successfully.", "success")
    except Exception:
        mysql.connection.rollback()
        flash("Unable to save system settings.", "danger")
    finally:
        cursor.close()

    return redirect(url_for("admin_settings"))


@app.route("/admin-settings/statistics")
def admin_settings_statistics():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM loan_applications")
    total_applications = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM banks")
    total_banks = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM required_documents")
    total_documents = cursor.fetchone()[0]
    cursor.close()

    flash(
        f"Database statistics: {total_users} users, {total_applications} applications, "
        f"{total_banks} banks, and {total_documents} required documents.",
        "info"
    )
    return redirect(url_for("admin_settings"))


@app.route("/admin-settings/clear-session", methods=["POST"])
def admin_clear_settings_session():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    for key in ("user_preferences", "user_notifications", "report_data"):
        session.pop(key, None)
    flash("Temporary session data cleared successfully.", "success")
    return redirect(url_for("admin_settings"))

# =========================================================
# ADMIN REPORTS
# =========================================================

@app.route("/admin-reports")
def admin_reports():

    if "admin_id" not in session:
        flash("Please login as admin first.", "login_error")
        return redirect(url_for("admin_login"))

    return redirect(url_for("admin_analytics"))

# =========================================================
# ADMIN ANALYTICS
# =========================================================

@app.route("/admin/analytics")
def admin_analytics():

    # Check admin login
    if "admin_id" not in session:
        flash("Please login as admin first.", "login_error")
        return redirect(url_for("admin_login"))

    cursor = mysql.connection.cursor()

    # =====================================================
    # TOTAL USERS
    # =====================================================

    cursor.execute("""
        SELECT COUNT(*)
        FROM users
    """)

    total_users = cursor.fetchone()[0]


    # =====================================================
    # TOTAL APPLICATIONS
    # =====================================================

    cursor.execute("""
        SELECT COUNT(*)
        FROM loan_applications
    """)

    total_applications = cursor.fetchone()[0]


    # =====================================================
    # ELIGIBLE APPLICATIONS
    # =====================================================

    cursor.execute("""
        SELECT COUNT(*)
        FROM loan_applications
        WHERE LOWER(TRIM(status)) = 'eligible'
    """)

    eligible_applications = cursor.fetchone()[0]


    # =====================================================
    # NOT ELIGIBLE APPLICATIONS
    # =====================================================

    cursor.execute("""
        SELECT COUNT(*)
        FROM loan_applications
        WHERE LOWER(TRIM(status)) = 'not eligible'
    """)

    not_eligible_applications = cursor.fetchone()[0]


    # =====================================================
    # ELIGIBILITY RATE
    # =====================================================

    if total_applications > 0:

        eligible_rate = round(
            (eligible_applications / total_applications) * 100,
            1
        )

        not_eligible_rate = round(
            (not_eligible_applications / total_applications) * 100,
            1
        )

    else:

        eligible_rate = 0
        not_eligible_rate = 0


    # =====================================================
    # LOAN TYPE DISTRIBUTION
    # =====================================================

    cursor.execute("""
        SELECT
            loan_type,
            COUNT(*) AS total
        FROM loan_applications
        GROUP BY loan_type
        ORDER BY total DESC
    """)

    loan_type_data = cursor.fetchall()

    loan_type_labels = []
    loan_type_values = []

    for row in loan_type_data:

        loan_type_labels.append(
            row[0] if row[0] else "Unknown"
        )

        loan_type_values.append(
            int(row[1])
        )

    # =====================================================
    # APPLICATION TREND BY MONTH
    # =====================================================

    cursor.execute("""
        SELECT
            DATE_FORMAT(
                application_date,
                '%b %Y'
            ) AS month_name,

            COUNT(*) AS total

        FROM loan_applications

        GROUP BY
            YEAR(application_date),
            MONTH(application_date),
            DATE_FORMAT(
                application_date,
                '%b %Y'
            )

        ORDER BY
            YEAR(application_date),
            MONTH(application_date)
    """)

    trend_data = cursor.fetchall()

    trend_labels = []
    trend_values = []

    for row in trend_data:
        trend_labels.append(row[0])
        trend_values.append(int(row[1]))
    # =====================================================
    # LOAN SUMMARY BY LOAN TYPE
    # =====================================================

    cursor.execute("""
        SELECT

            loan_type,

            COUNT(*) AS total,

            SUM(
                CASE
                    WHEN LOWER(TRIM(status)) = 'eligible'
                    THEN 1
                    ELSE 0
                END
            ) AS eligible,

            SUM(
                CASE
                    WHEN LOWER(TRIM(status)) = 'not eligible'
                    THEN 1
                    ELSE 0
                END
            ) AS not_eligible

        FROM loan_applications

        GROUP BY loan_type

        ORDER BY total DESC
    """)

    loan_summary_data = cursor.fetchall()

    loan_summary = []

    for row in loan_summary_data:

        loan_summary.append({

            "loan_type":
                row[0] if row[0] else "Unknown",

            "total":
                int(row[1] or 0),

            "eligible":
                int(row[2] or 0),

            "not_eligible":
                int(row[3] or 0)

        })


    # =====================================================
    # RISK LEVEL SUMMARY
    # =====================================================

    cursor.execute("""
        SELECT

            risk_level,

            COUNT(*) AS total

        FROM loan_applications

        WHERE
            risk_level IS NOT NULL
            AND TRIM(risk_level) != ''

        GROUP BY risk_level

        ORDER BY total DESC
    """)

    risk_data = cursor.fetchall()

    risk_labels = []
    risk_values = []

    for row in risk_data:

        risk_labels.append(row[0])

        risk_values.append(
            int(row[1])
        )


    # =====================================================
    # CLOSE DATABASE CONNECTION
    # =====================================================

    cursor.close()


    # =====================================================
    # RENDER ANALYTICS PAGE
    # =====================================================

    return render_template(

        "admin_analytics.html",

        # Statistics
        total_users=int(total_users),

        total_applications=int(total_applications),

        eligible_applications=int(
            eligible_applications
        ),

        not_eligible_applications=int(
            not_eligible_applications
        ),

        eligible_rate=eligible_rate,

        not_eligible_rate=not_eligible_rate,


        # Loan Type Chart
        loan_type_labels=loan_type_labels,

        loan_type_values=loan_type_values,


        # Application Trend Chart
        trend_labels=trend_labels,

        trend_values=trend_values,


        # Loan Summary Table
        loan_summary=loan_summary,


        # Risk Level Chart / Summary
        risk_labels=risk_labels,

        risk_values=risk_values

    )

# =========================================================
# ADMIN LOGOUT
# =========================================================

@app.route("/admin-logout")
def admin_logout():

    session.pop("admin_id", None)
    session.pop("admin_name", None)
    session.pop("admin_email", None)
    session.pop("admin_logged_in", None)

    flash("Admin logged out successfully.", "success")
    return redirect(url_for("admin_login"))
#==================================================
#Run Flask Application
#==================================================
if __name__ == "__main__":
    app.run(debug=True)
