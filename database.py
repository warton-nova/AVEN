import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

# Extraemos las credenciales
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Inicializamos el cliente una sola vez aquí
if SUPABASE_URL and SUPABASE_KEY:
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
else:
    supabase = None
    print("⚠️ Error: No se encontraron credenciales en .env")