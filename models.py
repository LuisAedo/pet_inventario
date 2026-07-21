from database import get_db_connection

# --- MODULO DE INVENTARIO (CRUD DE PRODUCTOS) ---

def get_all_products(search_query=None, category_filter=None):
    """Obtiene la lista de productos con soporte para búsqueda y filtrado por categoría."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = 'SELECT * FROM products WHERE 1=1'
    params = []

    if search_query:
        query += ' AND (name LIKE ? OR code LIKE ? OR category LIKE ?)'
        term = f'%{search_query.strip()}%'
        params.extend([term, term, term])

    if category_filter and category_filter != 'Todas':
        query += ' AND category = ?'
        params.append(category_filter.strip())

    query += ' ORDER BY id DESC'

    cursor.execute(query, params)
    products = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return products

def get_product_by_id(product_id):
    """Obtiene un producto específico por su ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM products WHERE id = ?', (product_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_categories():
    """Obtiene la lista de categorías únicas registradas."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT category FROM products ORDER BY category ASC')
    categories = [row['category'] for row in cursor.fetchall()]
    conn.close()
    return categories

def add_product(code, name, category, purchase_cost, sale_price, stock):
    """Añade un nuevo alimento de mascota al inventario."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT id FROM products WHERE code = ?', (code.strip(),))
    if cursor.fetchone():
        conn.close()
        return False, f"El código '{code}' ya está registrado en el sistema."

    cursor.execute('''
        INSERT INTO products (code, name, category, purchase_cost, sale_price, stock)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (code.strip(), name.strip(), category.strip(), float(purchase_cost), float(sale_price), int(stock)))

    conn.commit()
    conn.close()
    return True, "Producto agregado exitosamente al inventario."

def update_product(product_id, code, name, category, purchase_cost, sale_price, stock):
    """Actualiza la información de un producto existente."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT id FROM products WHERE code = ? AND id != ?', (code.strip(), product_id))
    if cursor.fetchone():
        conn.close()
        return False, f"El código '{code}' ya pertenece a otro producto."

    cursor.execute('''
        UPDATE products
        SET code = ?, name = ?, category = ?, purchase_cost = ?, sale_price = ?, stock = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (code.strip(), name.strip(), category.strip(), float(purchase_cost), float(sale_price), int(stock), product_id))

    conn.commit()
    conn.close()
    return True, "Producto actualizado correctamente."

def adjust_stock(product_id, additional_stock):
    """Añade unidades al stock de un producto."""
    additional_stock = int(additional_stock)
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT stock, name FROM products WHERE id = ?', (product_id,))
    prod = cursor.fetchone()
    if not prod:
        conn.close()
        return False, "Producto no encontrado."

    new_stock = prod['stock'] + additional_stock
    if new_stock < 0:
        conn.close()
        return False, "El stock no puede ser negativo."

    cursor.execute('UPDATE products SET stock = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', (new_stock, product_id))
    conn.commit()
    conn.close()
    return True, f"Stock de '{prod['name']}' actualizado a {new_stock} unidades."

def delete_product(product_id):
    """Elimina un producto del inventario."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM products WHERE id = ?', (product_id,))
    conn.commit()
    conn.close()
    return True, "Producto eliminado exitosamente."


# --- MODULO DE REGISTRO DE VENTAS Y SALIDAS DE STOCK ---

def register_sale(product_id, quantity):
    """Registra una salida/venta de producto y descuenta el stock."""
    quantity = int(quantity)
    if quantity <= 0:
        return False, "La cantidad a vender debe ser mayor a 0."

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM products WHERE id = ?', (product_id,))
    product = cursor.fetchone()

    if not product:
        conn.close()
        return False, "El producto seleccionado no existe."

    if product['stock'] < quantity:
        conn.close()
        return False, f"Stock insuficiente. Stock disponible de {product['name']}: {product['stock']} unidades."

    unit_cost = float(product['purchase_cost'])
    unit_price = float(product['sale_price'])
    total_sale = quantity * unit_price
    profit = quantity * (unit_price - unit_cost)

    try:
        new_stock = product['stock'] - quantity
        cursor.execute('UPDATE products SET stock = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', (new_stock, product_id))

        cursor.execute('''
            INSERT INTO sales (product_id, product_code, product_name, quantity, unit_purchase_cost, unit_sale_price, total_sale, profit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (product_id, product['code'], product['name'], quantity, unit_cost, unit_price, total_sale, profit))

        conn.commit()
        conn.close()
        return True, f"¡Venta registrada con éxito! Stock de '{product['name']}' actualizado a {new_stock} u."
    except Exception as e:
        conn.rollback()
        conn.close()
        return False, f"Error al procesar la venta: {str(e)}"


# --- DASHBOARD Y BUSINESS INTELLIGENCE (ESTADÍSTICAS) ---

def get_dashboard_stats(low_stock_threshold=2):
    """
    Calcula métricas clave en tiempo real.
    Alerta de Stock Bajo configurada para productos con stock <= 2 unidades.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT SUM(purchase_cost * stock) AS total_cost, COUNT(*) as total_count FROM products')
    inv_row = cursor.fetchone()
    total_inventory_cost = inv_row['total_cost'] if inv_row['total_cost'] is not None else 0.0
    total_products_count = inv_row['total_count'] if inv_row['total_count'] is not None else 0

    cursor.execute('SELECT SUM(total_sale) AS total_sales, SUM(profit) AS total_profits, COUNT(*) AS sales_count FROM sales')
    sales_row = cursor.fetchone()
    total_sales_amount = sales_row['total_sales'] if sales_row['total_sales'] is not None else 0.0
    total_profits = sales_row['total_profits'] if sales_row['total_profits'] is not None else 0.0
    total_sales_count = sales_row['sales_count'] if sales_row['sales_count'] is not None else 0

    cursor.execute('''
        SELECT id, code, name, category, stock, sale_price, purchase_cost
        FROM products
        WHERE stock <= ?
        ORDER BY stock ASC
    ''', (low_stock_threshold,))
    low_stock_products = [dict(row) for row in cursor.fetchall()]

    cursor.execute('''
        SELECT category, SUM(stock) as total_stock, SUM(purchase_cost * stock) as total_value
        FROM products
        GROUP BY category
    ''')
    category_stats = [dict(row) for row in cursor.fetchall()]

    cursor.execute('''
        SELECT id, product_code, product_name, quantity, total_sale, profit, sale_date
        FROM sales
        ORDER BY id DESC
        LIMIT 15
    ''')
    recent_sales = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return {
        "total_inventory_cost": round(total_inventory_cost, 2),
        "total_sales_amount": round(total_sales_amount, 2),
        "total_profits": round(total_profits, 2),
        "total_products_count": total_products_count,
        "total_sales_count": total_sales_count,
        "low_stock_products": low_stock_products,
        "category_stats": category_stats,
        "recent_sales": recent_sales
    }
