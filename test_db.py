import mysql.connector
import os


# Load values from .env
if os.path.exists(".env"):
    with open(".env") as f:
        for line in f:
            line = line.strip()

            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ[key.strip()] = value.strip()


try:
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "water_quality_db")
    )

    if connection.is_connected():
        print("================================")
        print("MYSQL CONNECTION SUCCESSFUL!")
        print("================================")
        print("Database: water_quality_db")

    connection.close()

except mysql.connector.Error as error:
    print("================================")
    print("MYSQL CONNECTION FAILED")
    print("================================")
    print("Error:", error)