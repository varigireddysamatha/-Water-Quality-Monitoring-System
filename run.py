import os
import csv
import io
import mysql.connector
import joblib
import pandas as pd

from flask import Flask, request, jsonify, session
from flask_cors import CORS


# ============================================================
# LOAD VARIABLES FROM .env FILE
# ============================================================

if os.path.exists(".env"):

    with open(".env") as f:

        for line in f:

            line = line.strip()

            if (
                line
                and not line.startswith("#")
                and "=" in line
            ):

                key, val = line.split("=", 1)

                os.environ[key.strip()] = val.strip()


# ============================================================
# CREATE FLASK APPLICATION
# ============================================================

app = Flask(__name__)

# Secret key is required for Flask sessions
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "water-quality-project-secret-key"
)

# Allow frontend on port 5500 to use session cookies
CORS(
    app,
    resources={r"/api/*": {"origins": [
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ]}},
    supports_credentials=True
)

app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False
)


# ============================================================
# LOAD TRAINED WATER POTABILITY MODEL
# ============================================================

MODEL_PATH = os.path.join(
    os.path.dirname(__file__),
    "model",
    "water_quality_model.pkl"
)

try:
    water_quality_model = joblib.load(MODEL_PATH)
    print("Water potability model loaded successfully.")
except Exception as model_error:
    water_quality_model = None
    print(f"WARNING: ML model could not be loaded: {model_error}")
    print("Sensor monitoring and dashboard APIs can still run.")


# ============================================================
# ALERT SERVICE SETTINGS
# ============================================================

# These are project-level monitoring thresholds for the
# pH and turbidity sensors. They can be changed later
# without changing the database structure.
PH_MIN = 6.5
PH_MAX = 8.5
TURBIDITY_MAX = 5.0


# ============================================================
# DATABASE CONNECTION HELPER
# ============================================================

def get_db_connection():

    return mysql.connector.connect(

        host=os.environ.get(
            "DB_HOST",
            "localhost"
        ),

        user=os.environ.get(
            "DB_USER",
            "root"
        ),

        password=os.environ.get(
            "DB_PASSWORD",
            ""
        ),

        database=os.environ.get(
            "DB_NAME",
            "water_quality_db"
        ),

        port=int(
            os.environ.get(
                "DB_PORT",
                3306
            )
        )
    )


# ============================================================
# AUTHENTICATION HELPER
# ============================================================

def login_required():

    if not session.get("logged_in"):

        return jsonify({

            "success": False,

            "message":
            "Login required"

        }), 401

    return None


# ============================================================
# ALERT SERVICE HELPER
# ============================================================

def create_alerts_for_reading(
    cursor,
    sensor_code,
    ph_level,
    turbidity
):
    """
    Check a sensor reading against the project thresholds
    and create alert records for every threshold breach.

    Returns the number of alerts created.
    """

    alerts_created = 0


    # --------------------------------------------------------
    # pH THRESHOLD CHECK
    # --------------------------------------------------------

    if ph_level < PH_MIN or ph_level > PH_MAX:

        cursor.execute(
            """
            INSERT INTO alerts
            (
                sensor_code,
                alert_type,
                severity,
                message,
                ph_level,
                turbidity
            )
            VALUES
            (
                %s,
                %s,
                %s,
                %s,
                %s,
                %s
            )
            """,
            (
                sensor_code,
                "pH Threshold Breach",
                "HIGH",
                (
                    f"pH value {ph_level} is outside "
                    f"the allowed range {PH_MIN} - {PH_MAX}."
                ),
                ph_level,
                turbidity
            )
        )

        alerts_created += 1


    # --------------------------------------------------------
    # TURBIDITY THRESHOLD CHECK
    # --------------------------------------------------------

    if turbidity > TURBIDITY_MAX:

        cursor.execute(
            """
            INSERT INTO alerts
            (
                sensor_code,
                alert_type,
                severity,
                message,
                ph_level,
                turbidity
            )
            VALUES
            (
                %s,
                %s,
                %s,
                %s,
                %s,
                %s
            )
            """,
            (
                sensor_code,
                "Turbidity Threshold Breach",
                "HIGH",
                (
                    f"Turbidity value {turbidity} "
                    f"is above the allowed limit "
                    f"{TURBIDITY_MAX}."
                ),
                ph_level,
                turbidity
            )
        )

        alerts_created += 1


    return alerts_created


# ============================================================
# INITIALIZE DATABASE TABLES
# ============================================================

def init_db():

    conn = get_db_connection()

    cursor = conn.cursor()


    # ========================================================
    # 1. USERS TABLE
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (

            id INT AUTO_INCREMENT PRIMARY KEY,

            username VARCHAR(50)
                UNIQUE NOT NULL,

            password VARCHAR(255)
                NOT NULL,

            role VARCHAR(20)
                DEFAULT 'user'
        );
    """)


    # ========================================================
    # ADD ROLE COLUMN IF OLD USERS TABLE ALREADY EXISTS
    # ========================================================

    cursor.execute(
        "SHOW COLUMNS FROM users LIKE 'role'"
    )

    role_column = cursor.fetchone()

    if not role_column:

        cursor.execute("""
            ALTER TABLE users
            ADD COLUMN role VARCHAR(20)
            DEFAULT 'user'
        """)

        print(
            "Role column added to users table."
        )


    # ========================================================
    # 2. SENSORS TABLE
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sensors (

            id INT AUTO_INCREMENT PRIMARY KEY,

            sensor_code VARCHAR(50)
                UNIQUE NOT NULL,

            location VARCHAR(100)
                NOT NULL,

            is_active TINYINT(1)
                DEFAULT 1
        );
    """)


    # ========================================================
    # 3. SENSOR READINGS TABLE
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sensor_readings (

            id INT AUTO_INCREMENT PRIMARY KEY,

            sensor_code VARCHAR(50)
                NOT NULL,

            ph_level FLOAT
                NOT NULL,

            turbidity FLOAT
                NOT NULL,

            timestamp TIMESTAMP
                DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (sensor_code)
                REFERENCES sensors(sensor_code)
        );
    """)


    # ========================================================
    # 4. POTABILITY PREDICTION HISTORY TABLE
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS potability_predictions (

            id INT AUTO_INCREMENT PRIMARY KEY,

            user_id INT,

            username VARCHAR(50),

            ph FLOAT,
            hardness FLOAT,
            solids FLOAT,
            chloramines FLOAT,
            sulfate FLOAT,
            conductivity FLOAT,
            organic_carbon FLOAT,
            trihalomethanes FLOAT,
            turbidity FLOAT,

            prediction INT NOT NULL,

            result VARCHAR(20) NOT NULL,

            potable_probability FLOAT NOT NULL,

            not_potable_probability FLOAT NOT NULL,

            timestamp TIMESTAMP
                DEFAULT CURRENT_TIMESTAMP
        );
    """)


    # ========================================================
    # 5. ALERTS TABLE
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (

            id INT AUTO_INCREMENT PRIMARY KEY,

            sensor_code VARCHAR(50) NOT NULL,

            alert_type VARCHAR(50) NOT NULL,

            severity VARCHAR(20) NOT NULL,

            message VARCHAR(255) NOT NULL,

            ph_level FLOAT,

            turbidity FLOAT,

            is_read TINYINT(1) DEFAULT 0,

            timestamp TIMESTAMP
                DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (sensor_code)
                REFERENCES sensors(sensor_code)
        );
    """)


    conn.commit()

    cursor.close()

    conn.close()

    print(
        "Database tables initialized successfully."
    )


# ============================================================
# API 1 - REGISTER USER
# ============================================================

@app.route(
    "/api/register",
    methods=["POST"]
)
def register():

    data = request.get_json()

    conn = None

    cursor = None

    try:

        username = data["username"].strip()

        password = data["password"]

        if not username or not password:

            return jsonify({

                "success": False,

                "error":
                "Username and password are required"

            }), 400


        conn = get_db_connection()

        cursor = conn.cursor()


        cursor.execute(
            """
            INSERT INTO users
            (
                username,
                password,
                role
            )
            VALUES
            (
                %s,
                %s,
                %s
            )
            """,

            (
                username,
                password,
                "user"
            )
        )


        conn.commit()


        return jsonify({

            "success": True,

            "message":
            "User registered successfully!"

        }), 201


    except mysql.connector.Error as err:

        if conn:

            conn.rollback()


        return jsonify({

            "success": False,

            "error": str(err)

        }), 400


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 2 - LOGIN USER
# ============================================================

@app.route(
    "/api/login",
    methods=["POST"]
)
def login():

    data = request.get_json()

    conn = None

    cursor = None

    try:

        username = data["username"].strip()

        password = data["password"]


        conn = get_db_connection()

        cursor = conn.cursor(
            dictionary=True
        )


        cursor.execute(
            """
            SELECT
                id,
                username,
                password,
                role
            FROM users
            WHERE username = %s
            AND password = %s
            """,

            (
                username,
                password
            )
        )


        user = cursor.fetchone()


        if user:

            # ================================================
            # CREATE LOGIN SESSION
            # ================================================

            session["logged_in"] = True

            session["user_id"] = user["id"]

            session["username"] = user["username"]

            session["role"] = user["role"]


            return jsonify({

                "success": True,

                "message":
                "Login successful!",

                "username":
                user["username"],

                "role":
                user["role"]

            }), 200


        return jsonify({

            "success": False,

            "error":
            "Invalid username or password"

        }), 401


    except mysql.connector.Error as err:

        return jsonify({

            "success": False,

            "error": str(err)

        }), 500


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 3 - CHECK CURRENT LOGIN SESSION
# ============================================================

@app.route(
    "/api/session",
    methods=["GET"]
)
def check_session():

    if session.get("logged_in"):

        return jsonify({

            "logged_in": True,

            "username":
            session.get("username"),

            "role":
            session.get("role")

        }), 200


    return jsonify({

        "logged_in": False

    }), 401


# ============================================================
# API 4 - LOGOUT USER
# ============================================================

@app.route(
    "/api/logout",
    methods=["POST"]
)
def logout():

    session.clear()


    return jsonify({

        "success": True,

        "message":
        "Logged out successfully"

    }), 200


# ============================================================
# API 5 - GET ALL SENSORS
# ============================================================

@app.route(
    "/api/sensors",
    methods=["GET"]
)
def get_sensors():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    conn = None

    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor(
            dictionary=True
        )

        cursor.execute(
            """
            SELECT
                id,
                sensor_code,
                location,
                is_active
            FROM sensors
            ORDER BY id
            """
        )

        sensors = cursor.fetchall()

        return jsonify(
            sensors
        ), 200


    except mysql.connector.Error as err:

        return jsonify({

            "success": False,

            "error": str(err)

        }), 500


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 6 - ADD NEW SENSOR
# ============================================================

@app.route(
    "/api/sensors",
    methods=["POST"]
)
def add_sensor():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    data = request.get_json() or {}

    sensor_code = str(
        data.get("sensor_code", "")
    ).strip()

    location = str(
        data.get("location", "")
    ).strip()


    if not sensor_code or not location:

        return jsonify({

            "success": False,

            "error":
            "Sensor code and location are required"

        }), 400


    conn = None

    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO sensors
            (
                sensor_code,
                location,
                is_active
            )
            VALUES
            (
                %s,
                %s,
                1
            )
            """,

            (
                sensor_code,
                location
            )
        )

        conn.commit()

        return jsonify({

            "success": True,

            "message":
            "Sensor added successfully!",

            "sensor_code":
            sensor_code,

            "location":
            location

        }), 201


    except mysql.connector.IntegrityError:

        if conn:

            conn.rollback()

        return jsonify({

            "success": False,

            "error":
            "Sensor code already exists."

        }), 400


    except mysql.connector.Error as err:

        if conn:

            conn.rollback()

        return jsonify({

            "success": False,

            "error": str(err)

        }), 400


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 7 - UPDATE SENSOR STATUS
# ============================================================

@app.route(
    "/api/sensors/<sensor_code>",
    methods=["PUT"]
)
def update_sensor(sensor_code):

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    data = request.get_json() or {}

    if "is_active" not in data:

        return jsonify({

            "success": False,

            "error":
            "is_active value is required"

        }), 400


    is_active = data["is_active"]

    if isinstance(is_active, bool):

        is_active = 1 if is_active else 0

    elif str(is_active) in ["0", "1"]:

        is_active = int(is_active)

    else:

        return jsonify({

            "success": False,

            "error":
            "is_active must be true/false or 0/1"

        }), 400


    conn = None

    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE sensors
            SET is_active = %s
            WHERE sensor_code = %s
            """,

            (
                is_active,
                sensor_code
            )
        )

        conn.commit()


        if cursor.rowcount == 0:

            return jsonify({

                "success": False,

                "error":
                "Sensor not found"

            }), 404


        return jsonify({

            "success": True,

            "message":
            "Sensor status updated successfully!",

            "sensor_code":
            sensor_code,

            "is_active":
            is_active

        }), 200


    except mysql.connector.Error as err:

        if conn:

            conn.rollback()

        return jsonify({

            "success": False,

            "error": str(err)

        }), 400


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 8 - SUBMIT SENSOR READING
# ============================================================

@app.route(
    "/api/readings",
    methods=["POST"]
)
def add_reading():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    data = request.get_json() or {}

    sensor_code = str(
        data.get("sensor_code", "")
    ).strip()


    if not sensor_code:

        return jsonify({

            "success": False,

            "error":
            "Sensor code is required"

        }), 400


    try:

        ph_level = float(
            data["ph_level"]
        )

        turbidity = float(
            data["turbidity"]
        )

    except (KeyError, TypeError, ValueError):

        return jsonify({

            "success": False,

            "error":
            "Valid pH and turbidity values are required"

        }), 400


    conn = None

    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor(
            dictionary=True
        )


        # ----------------------------------------------------
        # CHECK SENSOR EXISTS AND IS ACTIVE
        # ----------------------------------------------------

        cursor.execute(
            """
            SELECT
                sensor_code,
                location,
                is_active
            FROM sensors
            WHERE sensor_code = %s
            """,

            (sensor_code,)
        )

        sensor = cursor.fetchone()


        if not sensor:

            return jsonify({

                "success": False,

                "error":
                "Sensor not found. Add the sensor first."

            }), 404


        if not sensor["is_active"]:

            return jsonify({

                "success": False,

                "error":
                "Sensor is inactive. Activate it before submitting readings."

            }), 400


        cursor.execute(
            """
            INSERT INTO sensor_readings
            (
                sensor_code,
                ph_level,
                turbidity
            )
            VALUES
            (
                %s,
                %s,
                %s
            )
            """,

            (
                sensor_code,
                ph_level,
                turbidity
            )
        )


        # ----------------------------------------------------
        # CHECK FOR ALERTS
        # ----------------------------------------------------

        alerts_created = create_alerts_for_reading(
            cursor,
            sensor_code,
            ph_level,
            turbidity
        )


        conn.commit()


        return jsonify({

            "success": True,

            "message":
            "Reading submitted successfully!",

            "alerts_created":
            alerts_created

        }), 201


    except mysql.connector.Error as err:

        if conn:

            conn.rollback()


        return jsonify({

            "success": False,

            "error": str(err)

        }), 400


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 9 - UPLOAD SENSOR CSV DATASET
# ============================================================

@app.route(
    "/api/upload-readings",
    methods=["POST"]
)
def upload_readings():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    if "file" not in request.files:

        return jsonify({

            "success": False,

            "error":
            "No CSV file selected"

        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "success": False,

            "error":
            "No CSV file selected"

        }), 400


    if not file.filename.lower().endswith(".csv"):

        return jsonify({

            "success": False,

            "error":
            "Please upload a CSV file"

        }), 400


    conn = None

    cursor = None

    try:

        # ----------------------------------------------------
        # READ CSV FILE
        # ----------------------------------------------------

        content = file.read().decode(
            "utf-8-sig"
        )

        csv_file = io.StringIO(content)

        reader = csv.DictReader(
            csv_file
        )


        # ----------------------------------------------------
        # REQUIRED COLUMNS
        # ----------------------------------------------------

        required_columns = {

            "sensor_code",

            "ph_level",

            "turbidity"

        }


        if not required_columns.issubset(
            set(reader.fieldnames or [])
        ):

            return jsonify({

                "success": False,

                "error":
                "CSV must contain: "
                "sensor_code, ph_level, turbidity"

            }), 400


        conn = get_db_connection()

        cursor = conn.cursor(
            dictionary=True
        )


        # ----------------------------------------------------
        # GET ACTIVE SENSORS
        # ----------------------------------------------------

        cursor.execute(
            """
            SELECT sensor_code, is_active
            FROM sensors
            """
        )

        sensor_status = {
            row["sensor_code"]: int(row["is_active"])
            for row in cursor.fetchall()
        }

        rows = []

        row_number = 1


        # ----------------------------------------------------
        # READ AND VALIDATE EACH CSV ROW
        # ----------------------------------------------------

        for row in reader:

            row_number += 1


            sensor_code = row[
                "sensor_code"
            ].strip()


            if sensor_code not in sensor_status:
                # Create a sensor record for a new sensor ID in the uploaded CSV.
                cursor.execute(
                    """
                    INSERT INTO sensors (sensor_code, location, is_active)
                    VALUES (%s, %s, 1)
                    """,
                    (sensor_code, "Imported from CSV")
                )
                sensor_status[sensor_code] = 1

            elif sensor_status[sensor_code] != 1:
                conn.rollback()
                return jsonify({
                    "success": False,
                    "error": (
                        f"Sensor {sensor_code} on CSV row {row_number} "
                        "is inactive. Activate it in Sensor Management first."
                    )
                }), 400


            try:

                ph_level = float(
                    row["ph_level"]
                )

                turbidity = float(
                    row["turbidity"]
                )

            except (TypeError, ValueError):

                conn.rollback()

                return jsonify({

                    "success": False,

                    "error":
                    f"Invalid pH or turbidity "
                    f"value on CSV row {row_number}."

                }), 400


            timestamp = row.get(
                "timestamp",
                ""
            ).strip()


            if timestamp:

                rows.append(
                    (
                        sensor_code,
                        ph_level,
                        turbidity,
                        timestamp
                    )
                )

            else:

                rows.append(
                    (
                        sensor_code,
                        ph_level,
                        turbidity,
                        None
                    )
                )


        if not rows:

            return jsonify({

                "success": False,

                "error":
                "CSV file contains no data"

            }), 400


        # ----------------------------------------------------
        # INSERT ALL VALID ROWS
        # ----------------------------------------------------

        cursor = conn.cursor()

        cursor.executemany(
            """
            INSERT INTO sensor_readings
            (
                sensor_code,
                ph_level,
                turbidity,
                timestamp
            )
            VALUES
            (
                %s,
                %s,
                %s,
                %s
            )
            """,

            rows
        )


        # ----------------------------------------------------
        # CHECK EVERY CSV READING FOR ALERTS
        # ----------------------------------------------------

        alerts_created = 0

        for row_data in rows:

            alerts_created += create_alerts_for_reading(
                cursor,
                row_data[0],
                row_data[1],
                row_data[2]
            )


        conn.commit()


        return jsonify({

            "success": True,

            "message":
            "CSV uploaded successfully!",

            "records_inserted":
            len(rows),

            "alerts_created":
            alerts_created

        }), 201


    except UnicodeDecodeError:

        if conn:

            conn.rollback()


        return jsonify({

            "success": False,

            "error":
            "Unable to read the CSV file. "
            "Please save it as UTF-8 CSV."

        }), 400


    except mysql.connector.Error as err:

        if conn:

            conn.rollback()


        return jsonify({

            "success": False,

            "error": str(err)

        }), 400


    except Exception as err:

        if conn:

            conn.rollback()


        return jsonify({

            "success": False,

            "error": str(err)

        }), 400


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 10 - FETCH ALL SENSOR READINGS
# ============================================================

@app.route(
    "/api/readings",
    methods=["GET"]
)
def get_readings():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    conn = None

    cursor = None

    try:

        conn = get_db_connection()


        cursor = conn.cursor(
            dictionary=True
        )


        cursor.execute(
            """
            SELECT *
            FROM sensor_readings
            ORDER BY timestamp DESC
            """
        )


        readings = cursor.fetchall()


        return jsonify(
            readings
        ), 200


    except mysql.connector.Error as err:

        return jsonify({

            "success": False,

            "error": str(err)

        }), 500


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 11 - GET ALERTS
# ============================================================

@app.route(
    "/api/alerts",
    methods=["GET"]
)
def get_alerts():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    conn = None
    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor(
            dictionary=True
        )


        cursor.execute("""
            SELECT
                id,
                sensor_code,
                alert_type,
                severity,
                message,
                ph_level,
                turbidity,
                is_read,
                timestamp
            FROM alerts
            ORDER BY timestamp DESC
            LIMIT 100
        """)


        alerts = cursor.fetchall()


        cursor.execute("""
            SELECT COUNT(*) AS unread_count
            FROM alerts
            WHERE is_read = 0
        """)


        unread_count = cursor.fetchone()["unread_count"]


        return jsonify({

            "success": True,

            "alerts": alerts,

            "unread_count":
            unread_count,

            "thresholds": {

                "ph_min":
                PH_MIN,

                "ph_max":
                PH_MAX,

                "turbidity_max":
                TURBIDITY_MAX
            }

        }), 200


    except mysql.connector.Error as err:

        return jsonify({

            "success": False,

            "error": str(err)

        }), 500


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 12 - MARK ALERT AS READ
# ============================================================

@app.route(
    "/api/alerts/<int:alert_id>/read",
    methods=["PUT"]
)
def mark_alert_read(alert_id):

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    conn = None
    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor()


        cursor.execute(
            """
            UPDATE alerts
            SET is_read = 1
            WHERE id = %s
            """,
            (alert_id,)
        )


        if cursor.rowcount == 0:

            conn.rollback()

            return jsonify({

                "success": False,

                "error":
                "Alert not found"

            }), 404


        conn.commit()


        return jsonify({

            "success": True,

            "message":
            "Alert marked as read."

        }), 200


    except mysql.connector.Error as err:

        if conn:

            conn.rollback()


        return jsonify({

            "success": False,

            "error": str(err)

        }), 500


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 13 - GET ALERT SUMMARY
# ============================================================

@app.route(
    "/api/alerts/summary",
    methods=["GET"]
)
def alert_summary():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    conn = None
    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor(
            dictionary=True
        )


        cursor.execute("""
            SELECT
                COUNT(*) AS total_alerts,
                SUM(
                    CASE
                        WHEN is_read = 0
                        THEN 1
                        ELSE 0
                    END
                ) AS unread_alerts
            FROM alerts
        """)


        summary = cursor.fetchone()


        return jsonify({

            "success": True,

            "total_alerts":
            int(
                summary["total_alerts"] or 0
            ),

            "unread_alerts":
            int(
                summary["unread_alerts"] or 0
            )

        }), 200


    except mysql.connector.Error as err:

        return jsonify({

            "success": False,

            "error": str(err)

        }), 500


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 14 - POTABILITY MODEL INFORMATION
# ============================================================

@app.route(
    "/api/model-info",
    methods=["GET"]
)
def model_info():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    return jsonify({

        "success": True,

        "model":
        "Random Forest Classifier",

        "purpose":
        "Water Potability Classification",

        "features": [
            "ph",
            "Hardness",
            "Solids",
            "Chloramines",
            "Sulfate",
            "Conductivity",
            "Organic_carbon",
            "Trihalomethanes",
            "Turbidity"
        ],

        "classes": {
            "0": "NOT POTABLE",
            "1": "POTABLE"
        },

        "prediction_output": [
            "prediction",
            "result",
            "potable_probability",
            "not_potable_probability"
        ]

    }), 200


# ============================================================
# API 12 - POTABILITY PREDICTION HISTORY
# ============================================================

@app.route(
    "/api/prediction-history",
    methods=["GET"]
)
def prediction_history():

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    conn = None
    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor(
            dictionary=True
        )


        cursor.execute("""
            SELECT
                id,
                username,
                ph,
                hardness,
                solids,
                chloramines,
                sulfate,
                conductivity,
                organic_carbon,
                trihalomethanes,
                turbidity,
                prediction,
                result,
                potable_probability,
                not_potable_probability,
                timestamp
            FROM potability_predictions
            ORDER BY timestamp DESC
            LIMIT 100
        """)


        history = cursor.fetchall()


        return jsonify({

            "success": True,

            "history": history

        }), 200


    except mysql.connector.Error as err:

        return jsonify({

            "success": False,

            "error": str(err)

        }), 500


    finally:

        if cursor:

            cursor.close()

        if conn:

            conn.close()


# ============================================================
# API 13 - WATER POTABILITY PREDICTION
# ============================================================

@app.route(
    "/api/predict",
    methods=["POST"]
)
def predict_potability():

    if water_quality_model is None:
        return jsonify({
            "success": False,
            "message": "ML model file is missing. Keep model/water_quality_model.pkl in the project folder."
        }), 503

    # --------------------------------------------------------
    # CHECK LOGIN
    # --------------------------------------------------------

    auth_error = login_required()

    if auth_error:

        return auth_error


    try:

        data = request.get_json()


        # ----------------------------------------------------
        # REQUIRED ML FEATURES
        # ----------------------------------------------------

        required_features = [

            "ph",

            "Hardness",

            "Solids",

            "Chloramines",

            "Sulfate",

            "Conductivity",

            "Organic_carbon",

            "Trihalomethanes",

            "Turbidity"

        ]


        # ----------------------------------------------------
        # CHECK REQUIRED VALUES
        # ----------------------------------------------------

        for feature in required_features:

            if feature not in data:

                return jsonify({

                    "success": False,

                    "message":
                    f"Missing value: {feature}"

                }), 400


        # ----------------------------------------------------
        # CREATE INPUT DATAFRAME
        # ----------------------------------------------------

        input_data = pd.DataFrame([

            {

                "ph":
                float(data["ph"]),

                "Hardness":
                float(data["Hardness"]),

                "Solids":
                float(data["Solids"]),

                "Chloramines":
                float(data["Chloramines"]),

                "Sulfate":
                float(data["Sulfate"]),

                "Conductivity":
                float(data["Conductivity"]),

                "Organic_carbon":
                float(data["Organic_carbon"]),

                "Trihalomethanes":
                float(data["Trihalomethanes"]),

                "Turbidity":
                float(data["Turbidity"])

            }

        ])


        # ----------------------------------------------------
        # MAKE PREDICTION
        # ----------------------------------------------------

        prediction = int(

            water_quality_model.predict(
                input_data
            )[0]

        )


        # ----------------------------------------------------
        # PREDICTION PROBABILITY
        # ----------------------------------------------------

        probabilities = (

            water_quality_model
            .predict_proba(
                input_data
            )[0]

        )


        not_potable_probability = float(
            probabilities[0]
        )


        potable_probability = float(
            probabilities[1]
        )


        # ----------------------------------------------------
        # RESULT
        # ----------------------------------------------------

        if prediction == 1:

            result = "POTABLE"

        else:

            result = "NOT POTABLE"


        # ----------------------------------------------------
        # SAVE PREDICTION HISTORY
        # ----------------------------------------------------

        history_conn = None
        history_cursor = None

        try:

            history_conn = get_db_connection()

            history_cursor = history_conn.cursor()

            history_cursor.execute(
                """
                INSERT INTO potability_predictions
                (
                    user_id,
                    username,
                    ph,
                    hardness,
                    solids,
                    chloramines,
                    sulfate,
                    conductivity,
                    organic_carbon,
                    trihalomethanes,
                    turbidity,
                    prediction,
                    result,
                    potable_probability,
                    not_potable_probability
                )
                VALUES
                (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
                """,
                (
                    session.get("user_id"),
                    session.get("username"),
                    float(data["ph"]),
                    float(data["Hardness"]),
                    float(data["Solids"]),
                    float(data["Chloramines"]),
                    float(data["Sulfate"]),
                    float(data["Conductivity"]),
                    float(data["Organic_carbon"]),
                    float(data["Trihalomethanes"]),
                    float(data["Turbidity"]),
                    prediction,
                    result,
                    round(
                        potable_probability * 100,
                        2
                    ),
                    round(
                        not_potable_probability * 100,
                        2
                    )
                )
            )

            history_conn.commit()

        except mysql.connector.Error as history_error:

            if history_conn:

                history_conn.rollback()

            print(
                "Prediction history could not be saved:",
                history_error
            )

        finally:

            if history_cursor:

                history_cursor.close()

            if history_conn:

                history_conn.close()


        # ----------------------------------------------------
        # SEND RESULT TO FRONTEND
        # ----------------------------------------------------

        return jsonify({

            "success": True,

            "prediction":
            prediction,

            "result":
            result,

            "potable_probability":
            round(
                potable_probability * 100,
                2
            ),

            "not_potable_probability":
            round(
                not_potable_probability * 100,
                2
            )

        })


    except ValueError:

        return jsonify({

            "success": False,

            "message":
            "Please enter valid numeric values."

        }), 400


    except Exception as e:

        return jsonify({

            "success": False,

            "message":
            str(e)

        }), 500



# ============================================================
# ANALYTICS SERVICE HELPERS
# ============================================================

def get_sensor_dataframe(limit=1000):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT id, sensor_code, ph_level, turbidity, timestamp
            FROM sensor_readings
            ORDER BY timestamp ASC
            LIMIT %s
        """, (limit,))
        rows = cursor.fetchall()
        df = pd.DataFrame(rows)
        if not df.empty:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
            df["ph_level"] = pd.to_numeric(df["ph_level"], errors="coerce")
            df["turbidity"] = pd.to_numeric(df["turbidity"], errors="coerce")
            df = df.dropna(subset=["timestamp", "ph_level", "turbidity"])
        return df
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def calculate_linear_slope(values):
    if len(values) < 2:
        return 0.0
    series = pd.Series(values, dtype=float)
    x = pd.Series(range(len(series)), dtype=float)
    denominator = float(((x - x.mean()) ** 2).sum())
    if denominator == 0:
        return 0.0
    slope = float(((x - x.mean()) * (series - series.mean())).sum() / denominator)
    return 0.0 if pd.isna(slope) else slope


def calculate_drift(df, column):
    values = df[column].dropna()
    if len(values) < 4:
        return {"status": "INSUFFICIENT DATA", "first_period_average": None,
                "second_period_average": None, "change_percent": None, "slope": 0.0}
    midpoint = len(values) // 2
    first = values.iloc[:midpoint]
    second = values.iloc[midpoint:]
    first_avg = float(first.mean())
    second_avg = float(second.mean())
    change = ((second_avg - first_avg) / abs(first_avg) * 100) if first_avg != 0 else 0.0
    return {
        "status": "DRIFT DETECTED" if abs(change) >= 10 else "STABLE",
        "first_period_average": round(first_avg, 3),
        "second_period_average": round(second_avg, 3),
        "change_percent": round(change, 2),
        "slope": round(calculate_linear_slope(values.tolist()), 6)
    }


def build_analytics(df):
    if df.empty:
        return {
            "summary": {"total_readings": 0, "average_ph": None, "minimum_ph": None,
                        "maximum_ph": None, "average_turbidity": None,
                        "minimum_turbidity": None, "maximum_turbidity": None},
            "trend": [],
            "drift": {"ph": {"status": "INSUFFICIENT DATA"},
                      "turbidity": {"status": "INSUFFICIENT DATA"}},
            "seasonality": [],
            "threshold_breaches": {"ph_breaches": 0, "turbidity_breaches": 0, "total_breaches": 0}
        }

    summary = {
        "total_readings": int(len(df)),
        "average_ph": round(float(df["ph_level"].mean()), 2),
        "minimum_ph": round(float(df["ph_level"].min()), 2),
        "maximum_ph": round(float(df["ph_level"].max()), 2),
        "average_turbidity": round(float(df["turbidity"].mean()), 2),
        "minimum_turbidity": round(float(df["turbidity"].min()), 2),
        "maximum_turbidity": round(float(df["turbidity"].max()), 2)
    }

    trend = []
    for _, row in df.tail(100).iterrows():
        trend.append({
            "timestamp": row["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
            "sensor_code": row["sensor_code"],
            "ph": round(float(row["ph_level"]), 2),
            "turbidity": round(float(row["turbidity"]), 2)
        })

    drift = {"ph": calculate_drift(df, "ph_level"),
             "turbidity": calculate_drift(df, "turbidity")}

    season_df = df.copy()
    season_df["hour"] = season_df["timestamp"].dt.hour
    grouped = season_df.groupby("hour").agg(
        average_ph=("ph_level", "mean"),
        average_turbidity=("turbidity", "mean"),
        readings=("id", "count")
    ).reset_index()
    seasonality = [{
        "hour": int(row["hour"]),
        "average_ph": round(float(row["average_ph"]), 2),
        "average_turbidity": round(float(row["average_turbidity"]), 2),
        "readings": int(row["readings"])
    } for _, row in grouped.iterrows()]

    ph_breaches = int(((df["ph_level"] < PH_MIN) | (df["ph_level"] > PH_MAX)).sum())
    turbidity_breaches = int((df["turbidity"] > TURBIDITY_MAX).sum())

    return {
        "summary": summary,
        "trend": trend,
        "drift": drift,
        "seasonality": seasonality,
        "threshold_breaches": {
            "ph_breaches": ph_breaches,
            "turbidity_breaches": turbidity_breaches,
            "total_breaches": ph_breaches + turbidity_breaches
        }
    }


# ============================================================
# API 15 - ANALYTICS DASHBOARD DATA
# ============================================================

@app.route("/api/analytics", methods=["GET"])
def analytics_dashboard():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        data = build_analytics(get_sensor_dataframe(1000))
        data["success"] = True
        data["thresholds"] = {"ph_min": PH_MIN, "ph_max": PH_MAX, "turbidity_max": TURBIDITY_MAX}
        return jsonify(data), 200
    except Exception as err:
        return jsonify({"success": False, "error": str(err)}), 500


# ============================================================
# API 16 - ANALYTICS SUMMARY
# ============================================================

@app.route("/api/analytics/summary", methods=["GET"])
def analytics_summary():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        data = build_analytics(get_sensor_dataframe(1000))
        return jsonify({"success": True, "summary": data["summary"]}), 200
    except Exception as err:
        return jsonify({"success": False, "error": str(err)}), 500


# ============================================================
# API 17 - DRIFT ANALYSIS
# ============================================================

@app.route("/api/analytics/drift", methods=["GET"])
def analytics_drift():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        data = build_analytics(get_sensor_dataframe(1000))
        return jsonify({"success": True, "drift": data["drift"]}), 200
    except Exception as err:
        return jsonify({"success": False, "error": str(err)}), 500


# ============================================================
# API 18 - SEASONALITY ANALYSIS
# ============================================================

@app.route("/api/analytics/seasonality", methods=["GET"])
def analytics_seasonality():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        data = build_analytics(get_sensor_dataframe(1000))
        return jsonify({"success": True, "seasonality": data["seasonality"]}), 200
    except Exception as err:
        return jsonify({"success": False, "error": str(err)}), 500


# ============================================================
# API 19 - THRESHOLD BREACH ANALYSIS
# ============================================================

@app.route("/api/analytics/thresholds", methods=["GET"])
def analytics_thresholds():
    auth_error = login_required()
    if auth_error:
        return auth_error
    try:
        data = build_analytics(get_sensor_dataframe(1000))
        return jsonify({
            "success": True,
            "thresholds": {"ph_min": PH_MIN, "ph_max": PH_MAX, "turbidity_max": TURBIDITY_MAX},
            "breaches": {
                "ph": data["threshold_breaches"]["ph_breaches"],
                "turbidity": data["threshold_breaches"]["turbidity_breaches"],
                "total": data["threshold_breaches"]["total_breaches"]
            }
        }), 200
    except Exception as err:
        return jsonify({"success": False, "error": str(err)}), 500

# ============================================================
# START FLASK APPLICATION
# ============================================================

if __name__ == "__main__":

    init_db()

    app.run(

        port=5000,

        debug=True

    )