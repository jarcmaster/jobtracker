-- Angelica Job Application Tracker — schema for direct MySQL use.
-- Import with: mysql -u root -p < init_db.sql
-- Or run statements from MySQL Workbench / CLI after connecting.

CREATE DATABASE IF NOT EXISTS angelica;
USE angelica;

-- ---------------------------------------------------------------------------
-- users: one row per person who can log in. Passwords are NOT stored plain;
-- the Flask app stores werkzeug hashes in password_hash.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------------------------------------------------------------------
-- applications: job applications owned by a user (user_id -> users.id).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS applications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    job_title VARCHAR(255) NOT NULL,
    location VARCHAR(255) DEFAULT '',
    work_mode ENUM('Remote', 'Hybrid', 'Onsite') NOT NULL DEFAULT 'Remote',
    salary_range VARCHAR(120) DEFAULT '',
    source ENUM('LinkedIn', 'Indeed', 'Referral', 'Company Website', 'Other') NOT NULL DEFAULT 'Other',
    status ENUM('Saved', 'Applied', 'Interviewing', 'Offer', 'Rejected', 'Withdrawn') NOT NULL DEFAULT 'Saved',
    date_applied DATE NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_applications_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------------------------------------------------------------------
-- follow_ups: reminders/actions tied to one application.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS follow_ups (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    follow_up_date DATE NOT NULL,
    follow_up_type VARCHAR(120) NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_follow_ups_application FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------------------------------------------------------------------
-- resume_versions: which resume you used or plan to use per application.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS resume_versions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    resume_name VARCHAR(255) NOT NULL,
    resume_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_resume_versions_application FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------------------------------------------------------------------
-- interviews: scheduled or completed interviews for an application.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS interviews (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    interview_date DATETIME NOT NULL,
    interview_type VARCHAR(120) NOT NULL,
    interview_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_interviews_application FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
