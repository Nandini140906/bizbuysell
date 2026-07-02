from supabase import create_client

supabase = create_client(
    "https://svlbjmrcdeeiwqojphll.supabase.co",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InN2bGJqbXJjZGVlaXdxb2pwaGxsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzgwNzY1ODQsImV4cCI6MjA5MzY1MjU4NH0.bbX4Ga8Z0Sw_lHKccvX7ji5F3DOgFFrHwVeOKDBx7qo"
)

res = supabase.table("buyers").select("*").eq("id", "48ebf1aa-8c1c-45c5-95d0-3e5bcc6f863c").execute()
print(res.data)