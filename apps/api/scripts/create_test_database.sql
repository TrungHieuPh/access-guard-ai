-- Run once by the postgres container on first start: a separate database for the test suite,
-- so running the tests never wipes the data of the local app.
CREATE DATABASE itops_test;
