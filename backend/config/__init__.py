"""Django package initialization for config."""
# Enable PyMySQL as MySQLdb driver fallback for Windows compatibility
try:
    import pymysql
    pymysql.install_as_MySQLdb()
except ImportError:
    pass
