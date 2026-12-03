-- 1. Select Database
USE water_quality_db;

-- 2. Check Available Tables
SHOW TABLES;

-- 3. Check Sensor Details
SELECT * FROM sensors;

-- 4. Count Total Sensors
SELECT COUNT(*) AS total_sensors
FROM sensors;

-- 5. Check Total Readings
SELECT COUNT(*) AS total_readings
FROM sensor_readings;

-- 6. Display Latest 10 Readings
SELECT *
FROM sensor_readings
ORDER BY timestamp DESC
LIMIT 10;

-- 7. Average pH Value
SELECT AVG(ph_level) AS average_ph
FROM sensor_readings;

-- 8. Average Turbidity
SELECT AVG(turbidity) AS average_turbidity
FROM sensor_readings;

-- 9. Minimum and Maximum pH
SELECT
MIN(ph_level) AS minimum_ph,
MAX(ph_level) AS maximum_ph
FROM sensor_readings;

-- 10. Minimum and Maximum Turbidity
SELECT
MIN(turbidity) AS minimum_turbidity,
MAX(turbidity) AS maximum_turbidity
FROM sensor_readings;

-- 11. Sensor-wise Reading Count
SELECT
sensor_code,
COUNT(*) AS reading_count
FROM sensor_readings
GROUP BY sensor_code;

-- 12. pH Threshold Analysis
SELECT COUNT(*) AS abnormal_ph_readings
FROM sensor_readings
WHERE ph_level < 6.5 OR ph_level > 8.5;

-- 13. Turbidity Threshold Analysis
SELECT COUNT(*) AS abnormal_turbidity_readings
FROM sensor_readings
WHERE turbidity > 5;

-- 14. Readings Date-wise
SELECT DATE(timestamp) AS reading_date,
COUNT(*) AS total_readings
FROM sensor_readings
GROUP BY DATE(timestamp)
ORDER BY reading_date;

-- 15. Check Recent Sensor Readings
SELECT *
FROM sensor_readings
ORDER BY timestamp DESC
LIMIT 20;