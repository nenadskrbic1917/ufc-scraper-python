-- UFC Database - Full schema for fresh install
-- Run: mysql -u root -p < db/schema.sql

CREATE DATABASE IF NOT EXISTS cagerank
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE cagerank;

-- fighters must be created before fights (foreign key dependency)
CREATE TABLE IF NOT EXISTS fighters (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    first_name    VARCHAR(100),
    last_name     VARCHAR(100),
    full_name     VARCHAR(255),
    nickname      VARCHAR(255),
    nationality   VARCHAR(100),
    height_cm     INT,
    weight_kg     INT,
    reach_cm      INT,
    weight_class  VARCHAR(100),
    stance        VARCHAR(50),
    date_of_birth DATE,
    place_of_birth VARCHAR(255),
    team          VARCHAR(255),
    trainer       VARCHAR(255),
    wins          INT DEFAULT 0,
    losses        INT DEFAULT 0,
    draws         INT DEFAULT 0,
    no_contest    INT DEFAULT 0,
    status        VARCHAR(50) DEFAULT 'Unknown',
    wiki_url      VARCHAR(500),
    sherdog_url   VARCHAR(500),

    UNIQUE INDEX idx_fighters_wiki_url (wiki_url),
    INDEX idx_fighters_full_name (full_name),
    INDEX idx_fighters_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- events must be created before fights (foreign key dependency)
CREATE TABLE IF NOT EXISTS events (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(255) NOT NULL,
    -- Sequential UFC number (1, 2, 300…). NULL for Fight Night / TUF Finale etc.
    event_number  INT NULL,
    location      VARCHAR(255),
    event_date    DATE,
    status        VARCHAR(50),
    wiki_url      VARCHAR(500),

    UNIQUE INDEX idx_events_wiki_url (wiki_url),
    INDEX idx_events_date (event_date),
    INDEX idx_events_number (event_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS fights (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    event_id       INT NOT NULL,
    fighter1_id    INT NOT NULL,
    fighter2_id    INT NOT NULL,
    winner_id      INT NULL,
    method         VARCHAR(100),
    method_details VARCHAR(500),
    round          INT,
    time           VARCHAR(10),
    weight_class   VARCHAR(100),
    fight_order    INT,
    is_title_fight BOOLEAN DEFAULT FALSE,
    is_main_event  BOOLEAN DEFAULT FALSE,
    referee        VARCHAR(255),
    bonus_award    VARCHAR(100),

    -- Prevents duplicate fight rows on re-runs
    UNIQUE KEY uq_fight (event_id, fighter1_id, fighter2_id),
    INDEX idx_fights_event_order (event_id, fight_order),

    FOREIGN KEY (event_id)    REFERENCES events(id),
    FOREIGN KEY (fighter1_id) REFERENCES fighters(id),
    FOREIGN KEY (fighter2_id) REFERENCES fighters(id),
    FOREIGN KEY (winner_id)   REFERENCES fighters(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
