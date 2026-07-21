import sys
import os

# Agregar la raíz del proyecto a sys.path para importaciones correctas
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app

# Exportar la aplicación Flask para Vercel Serverless
app = app
