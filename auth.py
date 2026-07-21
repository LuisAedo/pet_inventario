import time
from werkzeug.security import check_password_hash
from database import get_db_connection

LOCKOUT_DURATION_SECONDS = 300  # 5 minutos de bloqueo
MAX_FAILED_ATTEMPTS = 3         # 3 intentos fallidos consecutivos

def check_rate_limit(ip_address, username):
    """
    Verifica si la combinación (IP, Usuario) tiene 3 o más intentos fallidos
    consecutivos en los últimos 5 minutos (300 segundos).
    Retorna (is_locked: bool, remaining_seconds: int).
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    now = int(time.time())
    cutoff_time = now - LOCKOUT_DURATION_SECONDS

    # Obtener los intentos recientes dentro de la ventana de 5 minutos
    cursor.execute('''
        SELECT attempt_timestamp, is_success
        FROM login_attempts
        WHERE ip_address = ? AND username = ? AND attempt_timestamp >= ?
        ORDER BY id DESC
        LIMIT ?
    ''', (ip_address, username, cutoff_time, MAX_FAILED_ATTEMPTS))

    attempts = cursor.fetchall()
    conn.close()

    if len(attempts) >= MAX_FAILED_ATTEMPTS:
        # Si los últimos 3 intentos dentro del rango de 5 min son fallidos
        all_failed = all(attempt['is_success'] == 0 for attempt in attempts)
        if all_failed:
            # El tiempo transcurrido se mide desde el intento fallido más reciente
            most_recent_failed_time = attempts[0]['attempt_timestamp']
            elapsed = now - most_recent_failed_time
            if elapsed < LOCKOUT_DURATION_SECONDS:
                remaining_seconds = LOCKOUT_DURATION_SECONDS - elapsed
                return True, max(1, remaining_seconds)

    return False, 0

def clear_failed_attempts(ip_address, username):
    """Limpia los intentos fallidos tras un inicio de sesión exitoso."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        DELETE FROM login_attempts
        WHERE ip_address = ? AND username = ?
    ''', (ip_address, username))
    conn.commit()
    conn.close()

def record_login_attempt(ip_address, username, is_success):
    """Registra un intento de inicio de sesión."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now_ts = int(time.time())
    cursor.execute('''
        INSERT INTO login_attempts (ip_address, username, attempt_timestamp, is_success)
        VALUES (?, ?, ?, ?)
    ''', (ip_address, username, now_ts, 1 if is_success else 0))
    conn.commit()
    conn.close()

def authenticate_user(username, password, ip_address):
    """
    Procesa el intento de login aplicando hashing seguro y rate-limiting estricto.
    """
    username = username.strip() if username else ''

    # 1. Verificar si la IP/Usuario está actualmente bloqueado por Rate Limiting
    is_locked, remaining_seconds = check_rate_limit(ip_address, username)
    if is_locked:
        minutes = remaining_seconds // 60
        seconds = remaining_seconds % 60
        time_str = f"{minutes:02d}:{seconds:02d}"
        return {
            "success": False,
            "locked": True,
            "remaining_seconds": remaining_seconds,
            "message": f"Acceso bloqueado por seguridad tras {MAX_FAILED_ATTEMPTS} intentos fallidos consecutivos. Intente nuevamente en {time_str} minutos."
        }

    # 2. Consultar usuario en la base de datos
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()

    # 3. Validar credenciales
    if user and check_password_hash(user['password_hash'], password):
        # Limpiar contador de intentos fallidos al tener éxito
        clear_failed_attempts(ip_address, username)
        record_login_attempt(ip_address, username, is_success=True)
        return {
            "success": True,
            "locked": False,
            "message": "Inicio de sesión exitoso.",
            "user": {
                "id": user['id'],
                "username": user['username']
            }
        }

    # 4. Registrar intento fallido
    record_login_attempt(ip_address, username, is_success=False)

    # 5. Verificar si este intento provocó el bloqueo
    is_locked_now, new_remaining = check_rate_limit(ip_address, username)
    if is_locked_now:
        minutes = new_remaining // 60
        seconds = new_remaining % 60
        time_str = f"{minutes:02d}:{seconds:02d}"
        return {
            "success": False,
            "locked": True,
            "remaining_seconds": new_remaining,
            "message": f"Ha alcanzado el límite de {MAX_FAILED_ATTEMPTS} intentos fallidos consecutivos. Su acceso ha sido bloqueado exactamente por 5 minutos ({time_str})."
        }

    # Calcular intentos restantes antes del bloqueo
    conn = get_db_connection()
    cursor = conn.cursor()
    now = int(time.time())
    cutoff_time = now - LOCKOUT_DURATION_SECONDS
    cursor.execute('''
        SELECT is_success FROM login_attempts
        WHERE ip_address = ? AND username = ? AND attempt_timestamp >= ?
        ORDER BY id DESC LIMIT ?
    ''', (ip_address, username, cutoff_time, MAX_FAILED_ATTEMPTS))
    recent = cursor.fetchall()
    conn.close()

    consecutive_failed = sum(1 for r in recent if r['is_success'] == 0)
    remaining_attempts = max(0, MAX_FAILED_ATTEMPTS - consecutive_failed)

    return {
        "success": False,
        "locked": False,
        "remaining_attempts": remaining_attempts,
        "message": f"Credenciales incorrectas. Le quedan {remaining_attempts} intento(s) antes de ser bloqueado por 5 minutos."
    }
