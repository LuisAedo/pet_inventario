import sqlite3
import os
from werkzeug.security import generate_password_hash

# Si estamos ejecutando en Vercel (servidor serverless), usamos /tmp para permitir escritura en SQLite
if os.environ.get('VERCEL'):
    DB_FILE = '/tmp/inventory.db'
else:
    DB_FILE = os.path.join(os.path.dirname(__file__), 'inventory.db')

def get_db_connection():
    """Establece conexión a la base de datos SQLite con formato de fila por diccionario."""
    # Asegurar que si el archivo no existe en /tmp, se ejecute init_db()
    db_exists = os.path.exists(DB_FILE)
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    if not db_exists:
        init_db()
    return conn

def reset_db_completely():
    """Vacía completamente la base de datos eliminando todos los registros de productos, ventas e intentos de login."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM products')
    cursor.execute('DELETE FROM sales')
    cursor.execute('DELETE FROM login_attempts')
    conn.commit()
    conn.close()
    print("-> Base de datos vaciada completamente (0 productos, 0 ventas, 0 intentos).")

def init_db():
    """Inicializa la base de datos creando las tablas vacías y registrando únicamente al usuario admin predeterminado."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Tabla de Usuarios
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Tabla de Productos (Alimentos de mascotas)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            purchase_cost REAL NOT NULL,
            sale_price REAL NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Tabla de Registro de Ventas / Salidas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            product_code TEXT NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_purchase_cost REAL NOT NULL,
            unit_sale_price REAL NOT NULL,
            total_sale REAL NOT NULL,
            profit REAL NOT NULL,
            sale_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
        )
    ''')

    # Tabla de Intentos de Inicio de Sesión (para Rate Limiting)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT NOT NULL,
            username TEXT NOT NULL,
            attempt_timestamp INTEGER NOT NULL,
            is_success INTEGER NOT NULL
        )
    ''')

    # Verificar si el usuario admin predeterminado ya existe
    cursor.execute('SELECT id FROM users WHERE username = ?', ('admin',))
    admin_user = cursor.fetchone()

    hashed_password = generate_password_hash('NaraApolo26.')
    if not admin_user:
        cursor.execute(
            'INSERT INTO users (username, password_hash) VALUES (?, ?)',
            ('admin', hashed_password)
        )
        print("-> Base de datos inicializada: Usuario 'admin' creado exitosamente.")
    else:
        cursor.execute('UPDATE users SET password_hash = ? WHERE username = ?', (hashed_password, 'admin'))

    conn.commit()
    conn.close()

if __name__ == '__main__':
    init_db()
