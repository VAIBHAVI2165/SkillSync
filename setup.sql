-- Run once as the postgres superuser (pgAdmin Query Tool or: psql -U postgres -f setup.sql)
CREATE USER skillsync WITH PASSWORD 'skillsync_dev_pw';
CREATE DATABASE skillsync OWNER skillsync;
