-- =============================
-- Database & Tables
-- =============================
CREATE DATABASE notice_board;
USE notice_board;

CREATE TABLE Department (
    dept_id INT PRIMARY KEY AUTO_INCREMENT,
    dept_name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE Users (
    user_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password VARCHAR(100) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('student', 'faculty', 'admin')),
    year_of_study INT CHECK (year_of_study BETWEEN 1 AND 8 OR year_of_study IS NULL),
    dept_id INT,
    FOREIGN KEY (dept_id) REFERENCES Department(dept_id)
        ON DELETE SET NULL ON UPDATE CASCADE
);

CREATE TABLE Category (
    category_id INT PRIMARY KEY AUTO_INCREMENT,
    category_name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE Notice (
    notice_id INT PRIMARY KEY AUTO_INCREMENT,
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    date_posted DATE NOT NULL DEFAULT (CURRENT_DATE),
    expiry_date DATE DEFAULT NULL,
    posted_by INT,
    dept_id INT,
    category_id INT,
    FOREIGN KEY (posted_by) REFERENCES Users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (dept_id) REFERENCES Department(dept_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (category_id) REFERENCES Category(category_id)
        ON DELETE SET NULL ON UPDATE CASCADE
);

CREATE TABLE Notice_Access (
    notice_id INT,
    user_id INT,
    status VARCHAR(50) NOT NULL DEFAULT 'unread' CHECK (status IN ('read','unread')),
    PRIMARY KEY (notice_id, user_id),
    FOREIGN KEY (notice_id) REFERENCES Notice(notice_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (user_id) REFERENCES Users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE Attachment (
    attachment_id INT PRIMARY KEY AUTO_INCREMENT,
    file_path VARCHAR(255) NOT NULL,
    notice_id INT,
    FOREIGN KEY (notice_id) REFERENCES Notice(notice_id)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- =============================
-- Sample Inserts
-- =============================
INSERT INTO Department (dept_name) VALUES
('CSE'), ('ECE'), ('Mechanical'), ('Civil'), ('MBA');

INSERT INTO Users (name, email, password, role, year_of_study, dept_id) VALUES
('Alice Kumar', 'alice@pes.edu', 'pass123', 'student', 2, 1),
('Bob Singh', 'bob@pes.edu', 'pass456', 'student', 3, 2),
('Dr. Meena Rao', 'meena@pes.edu', 'fac789', 'faculty', NULL, 1),
('Admin User', 'admin@pes.edu', 'admin@123', 'admin', NULL, 1),
('Rahul Verma', 'rahul@pes.edu', 'rahul321', 'student', 1, 3);

INSERT INTO Category (category_name) VALUES
('Exam'), ('Event'), ('Placement'), ('Holiday'), ('Circular');

INSERT INTO Notice (title, content, posted_by, dept_id, category_id, expiry_date) VALUES
('Mid-Sem Exam Schedule', 'The mid-sem exams will start from Sept 10.', 3, 1, 1, '2025-09-30'),
('Campus Placement Drive', 'Infosys is visiting campus on Oct 15.', 4, 1, 3, '2025-10-15'),
('Holiday Notice', 'College closed on Sept 5.', 4, NULL, 4, '2025-09-05'),
('Workshop on AI', 'AI workshop on Sept 20.', 3, 1, 2, '2025-09-20'),
('Library Circular', 'Return overdue books.', 4, NULL, 5, '2025-09-12');

INSERT INTO Notice_Access (notice_id, user_id, status) VALUES
(1,1,'unread'), (2,1,'unread'), (3,1,'read'), (2,2,'unread'), (4,5,'unread');

INSERT INTO Attachment (file_path, notice_id) VALUES
('/files/midsem_schedule.pdf',1),('/files/infosys_drive.pdf',2),
('/files/holiday_notice.pdf',3),('/files/ai_workshop.pdf',4),
('/files/library_circular.pdf',5);

-- =============================
-- Trigger
-- =============================
DELIMITER $$

CREATE TRIGGER trg_populate_notice_access
AFTER INSERT ON Notice
FOR EACH ROW
BEGIN
    IF NEW.dept_id IS NOT NULL THEN
        INSERT INTO Notice_Access (notice_id, user_id, status)
        SELECT NEW.notice_id, user_id, 'unread'
        FROM Users
        WHERE dept_id = NEW.dept_id;
    ELSE
        INSERT INTO Notice_Access (notice_id, user_id, status)
        SELECT NEW.notice_id, user_id, 'unread'
        FROM Users;
    END IF;
END$$

DELIMITER ;

-- =============================
-- Stored Procedure
-- =============================
DELIMITER $$

CREATE PROCEDURE sp_get_unread_notices(IN p_user_id INT)
BEGIN
    SELECT 
        N.notice_id, N.title, N.content, N.date_posted, 
        N.expiry_date, C.category_name, U.name AS posted_by_name
    FROM Notice N
    JOIN Notice_Access NA ON N.notice_id = NA.notice_id
    LEFT JOIN Category C ON N.category_id = C.category_id
    LEFT JOIN Users U ON N.posted_by = U.user_id
    WHERE NA.user_id = p_user_id
      AND NA.status = 'unread'
      AND (N.expiry_date IS NULL OR N.expiry_date >= CURRENT_DATE)
    ORDER BY N.date_posted DESC;
END$$

DELIMITER ;

-- =============================
-- Stored Function (Aggregate)
-- =============================
DELIMITER $$

CREATE FUNCTION fn_get_unread_count(p_user_id INT)
RETURNS INT
READS SQL DATA
BEGIN
    DECLARE unread_count INT;

    SELECT COUNT(*)
    INTO unread_count
    FROM Notice_Access NA
    JOIN Notice N ON NA.notice_id = N.notice_id
    WHERE NA.user_id = p_user_id
      AND NA.status = 'unread'
      AND (N.expiry_date IS NULL OR N.expiry_date >= CURRENT_DATE);

    RETURN unread_count;
END$$

DELIMITER ;

-- ============================================================
-- SQL JOIN QUERIES (Extracted)
-- ============================================================

-- Join #1: Category-wise count
SELECT 
    c.category_name, 
    COUNT(n.notice_id) AS total_notices
FROM Notice n 
JOIN Category c ON n.category_id = c.category_id
GROUP BY c.category_name;

-- Join #2: Dept-wise notice count
SELECT 
    d.dept_name, 
    COUNT(n.notice_id) AS total_notices
FROM Notice n 
JOIN Department d ON n.dept_id = d.dept_id
GROUP BY d.dept_name;

-- Join #3: Notice + Users + Notice_Access
SELECT 
    n.notice_id, n.title, n.content, n.date_posted, u.name
FROM Notice n
JOIN Users u ON n.posted_by = u.user_id
JOIN Notice_Access na ON n.notice_id = na.notice_id
WHERE na.user_id = 1
ORDER BY n.date_posted DESC;

-- Join #4: Admin view (Notice + Users)
SELECT 
    n.notice_id, n.title, n.content, n.date_posted, u.name
FROM Notice n
JOIN Users u ON n.posted_by = u.user_id
ORDER BY n.date_posted DESC;

-- ============================================================
-- AGGREGATE QUERIES (Extracted)
-- ============================================================

-- Aggregate #1: Count by category
SELECT 
    c.category_name, 
    COUNT(n.notice_id) AS total_notices
FROM Notice n
JOIN Category c ON n.category_id = c.category_id
GROUP BY c.category_name;

-- Aggregate #2: Count by department
SELECT 
    d.dept_name, 
    COUNT(n.notice_id) AS total_notices
FROM Notice n
JOIN Department d ON n.dept_id = d.dept_id
GROUP BY d.dept_name;

-- Aggregate #3: Count unread notices for a user
SELECT 
    COUNT(*)
FROM Notice_Access NA
JOIN Notice N ON NA.notice_id = N.notice_id
WHERE NA.user_id = 1
  AND NA.status = 'unread'
  AND (N.expiry_date IS NULL OR N.expiry_date >= CURRENT_DATE);

-- ============================================================
-- NESTED (SUBQUERY)
-- ============================================================

-- Nested Query #1: List users who have unread notices
SELECT 
    name 
FROM Users 
WHERE user_id IN (
    SELECT user_id 
    FROM Notice_Access 
    WHERE status = 'unread'
);
