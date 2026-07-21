from flask import Flask, render_template, request, jsonify, redirect, url_for, session
import os

from database import init_db
from auth import authenticate_user
import models

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'templates'),
    static_folder=os.path.join(BASE_DIR, 'static')
)
app.secret_key = os.urandom(24)

# Inicializar base de datos al arrancar
init_db()

def is_authenticated():
    return 'user_id' in session

# --- RUTAS DE AUTENTICACIÓN ---

@app.route('/')
def index():
    if is_authenticated():
        return redirect(url_for('dashboard'))
    return redirect(url_for('login_page'))

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'GET':
        if is_authenticated():
            return redirect(url_for('dashboard'))
        return render_template('login.html')

    data = request.get_json(silent=True) or request.form
    username = data.get('username', '')
    password = data.get('password', '')
    client_ip = request.headers.get('X-Forwarded-For', request.remote_addr)

    result = authenticate_user(username, password, client_ip)

    if result['success']:
        session['user_id'] = result['user']['id']
        session['username'] = result['user']['username']

    return jsonify(result), (200 if result['success'] else (429 if result.get('locked') else 401))

@app.route('/logout', methods=['GET', 'POST'])
def logout():
    session.clear()
    return redirect(url_for('login_page'))


# --- RUTA PANEL PRINCIPAL ---

@app.route('/dashboard')
def dashboard():
    if not is_authenticated():
        return redirect(url_for('login_page'))
    return render_template('dashboard.html', username=session.get('username'))


# --- RUTAS API REST (PRODUCTOS, STOCK, VENTAS Y MÉTRICAS) ---

@app.route('/api/products', methods=['GET', 'POST'])
def api_products():
    if not is_authenticated():
        return jsonify({"error": "No autorizado"}), 401

    if request.method == 'GET':
        search = request.args.get('q', None)
        category = request.args.get('category', None)
        products = models.get_all_products(search, category)
        categories = models.get_categories()
        return jsonify({
            "products": products,
            "categories": categories
        })

    if request.method == 'POST':
        data = request.get_json()
        code = data.get('code')
        name = data.get('name')
        category = data.get('category')
        purchase_cost = data.get('purchase_cost')
        sale_price = data.get('sale_price')
        stock = data.get('stock')

        if not all([code, name, category, purchase_cost is not None, sale_price is not None, stock is not None]):
            return jsonify({"success": False, "message": "Todos los campos son obligatorios."}), 400

        try:
            success, msg = models.add_product(code, name, category, purchase_cost, sale_price, stock)
            return jsonify({"success": success, "message": msg}), (200 if success else 400)
        except Exception as e:
            return jsonify({"success": False, "message": f"Error del servidor: {str(e)}"}), 500

@app.route('/api/products/<int:product_id>', methods=['PUT', 'DELETE'])
def api_product_detail(product_id):
    if not is_authenticated():
        return jsonify({"error": "No autorizado"}), 401

    if request.method == 'PUT':
        data = request.get_json()
        code = data.get('code')
        name = data.get('name')
        category = data.get('category')
        purchase_cost = data.get('purchase_cost')
        sale_price = data.get('sale_price')
        stock = data.get('stock')

        if not all([code, name, category, purchase_cost is not None, sale_price is not None, stock is not None]):
            return jsonify({"success": False, "message": "Todos los campos son obligatorios."}), 400

        success, msg = models.update_product(product_id, code, name, category, purchase_cost, sale_price, stock)
        return jsonify({"success": success, "message": msg}), (200 if success else 400)

    if request.method == 'DELETE':
        success, msg = models.delete_product(product_id)
        return jsonify({"success": success, "message": msg}), 200

@app.route('/api/products/<int:product_id>/adjust_stock', methods=['POST'])
def api_adjust_stock(product_id):
    if not is_authenticated():
        return jsonify({"error": "No autorizado"}), 401

    data = request.get_json()
    additional_stock = data.get('additional_stock', 0)

    success, msg = models.adjust_stock(product_id, additional_stock)
    return jsonify({"success": success, "message": msg}), (200 if success else 400)

@app.route('/api/sales', methods=['POST'])
def api_sales():
    if not is_authenticated():
        return jsonify({"error": "No autorizado"}), 401

    data = request.get_json()
    product_id = data.get('product_id')
    quantity = data.get('quantity')

    if not product_id or not quantity:
        return jsonify({"success": False, "message": "Seleccione un producto y una cantidad válida."}), 400

    success, msg = models.register_sale(product_id, quantity)
    return jsonify({"success": success, "message": msg}), (200 if success else 400)

@app.route('/api/stats', methods=['GET'])
def api_stats():
    if not is_authenticated():
        return jsonify({"error": "No autorizado"}), 401

    stats = models.get_dashboard_stats()
    return jsonify(stats)

if __name__ == '__main__':
    print("==========================================================")
    print("  SISTEMA DE INVENTARIO Y VENTAS - PET FOOD (LOCAL)     ")
    print("  Servidor iniciado en: http://localhost:5000           ")
    print("==========================================================")
    app.run(host='127.0.0.1', port=5000, debug=True)
