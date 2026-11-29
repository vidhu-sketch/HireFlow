"""
Configure PyMySQL so Django can connect to MySQL without needing C++ build tools.
"""
import pymysql

pymysql.install_as_MySQLdb()

# Django 6 checks that the MySQL driver reports version >= 2.2.1.
if getattr(pymysql, 'version_info', (0,)) < (2, 2, 1):
    pymysql.version_info = (2, 2, 7, 'final', 0)
