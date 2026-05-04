from supabase import create_client, Client
from config import settings

# Anon client — used for user-scoped operations (respects RLS)
def get_anon_client() -> Client:
    return create_client(settings.supabase_url, settings.supabase_anon_key)

# Service client — bypasses RLS, used only by background processing
def get_service_client() -> Client:
    return create_client(settings.supabase_url, settings.supabase_service_key)

service_client: Client = get_service_client()
