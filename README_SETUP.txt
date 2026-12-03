WATER QUALITY MONITORING PROJECT - REPLACEMENT FILES
=====================================================

Included files:
- run.py
- dashboard.html
- login.html
- register.html
- requirements.txt
- .env.example

IMPORTANT - KEEP THESE EXISTING ITEMS:
- Your existing .env file (do not replace it unless you know the MySQL password)
- Your existing model/ folder, especially model/water_quality_model.pkl
- Your existing data/ folder and original CSV files
- Your existing MySQL database water_quality_db
- Your existing venv folder (it can be reused)

Do NOT delete the database or run DROP DATABASE / DROP TABLE commands.

INSTALL / REPAIR:
1. Extract these files into your existing 3-1project folder.
2. Allow Windows to replace only run.py, dashboard.html, login.html and register.html.
3. Open CMD in the 3-1project folder.
4. Run:
   venv\Scripts\activate
   pip install -r requirements.txt
5. Check that .env contains your actual MySQL password:
   DB_HOST=localhost
   DB_USER=root
   DB_PASSWORD=your_actual_password
   DB_NAME=water_quality_db
   DB_PORT=3306
   FLASK_SECRET_KEY=some-long-random-value
   Do not literally use the example password.
6. Start backend in CMD window 1:
   python run.py
7. Start frontend in CMD window 2:
   venv\Scripts\activate
   python -m http.server 5500
8. Open:
   http://127.0.0.1:5500/register.html
   Register if you do not already have a user.
9. Open:
   http://127.0.0.1:5500/login.html
   Login, then the dashboard opens.
10. Dashboard:
    http://127.0.0.1:5500/dashboard.html

CSV UPLOAD:
- Required headers: sensor_code, ph_level, turbidity
- Optional header: timestamp
- New sensor codes in an uploaded CSV are automatically added as active sensors with location "Imported from CSV".
- Existing sensors marked inactive must be activated in Sensor Management before uploading their readings.
- Upload the converted water_quality_sensor_upload.csv only once. Repeated uploads add duplicate readings.

TROUBLESHOOTING:
- Keep both CMD windows open.
- If backend reports model missing, restore your existing model/water_quality_model.pkl file.
- If MySQL connection fails, verify MySQL Workbench connection and the DB_PASSWORD in .env.
- Do not open dashboard.html by double-clicking. Use the 127.0.0.1:5500 URL.
