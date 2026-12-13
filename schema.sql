CREATE DATABASE IF NOT EXISTS trafficsense CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE trafficsense;
CREATE TABLE IF NOT EXISTS vehicle_registry (
    plate_number VARCHAR(20) PRIMARY KEY,
    owner_name   VARCHAR(100) NOT NULL,
    address      VARCHAR(255),
    vehicle_type VARCHAR(30)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS violations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    track_id INT,
    violation_type ENUM('speeding','wrong_way','no_helmet') NOT NULL,
    speed_kmh DECIMAL(6,2),
    speed_limit DECIMAL(6,2),
    plate_number VARCHAR(20),
    ocr_confidence DECIMAL(4,3),
    frame_path VARCHAR(255),
    plate_crop_path VARCHAR(255),
    detected_at DATETIME NOT NULL,
    location VARCHAR(100)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS fines (
    id INT AUTO_INCREMENT PRIMARY KEY,
    violation_id INT NOT NULL,
    plate_number VARCHAR(20),
    amount DECIMAL(10,2),
    status ENUM('Pending Review','Approved','Rejected','Paid') DEFAULT 'Pending Review',
    issued_at DATETIME,
    due_date DATE,
    FOREIGN KEY (violation_id) REFERENCES violations(id),
    FOREIGN KEY (plate_number) REFERENCES vehicle_registry(plate_number)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin','viewer') DEFAULT 'admin',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS activity_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    action VARCHAR(255),
    logged_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB;
