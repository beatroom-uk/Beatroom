# Accounts – test tool
Run: `python3 tests/accounts/run.py`. Fakes Google + Supabase with the same privacy rules as the real setup
(private `songs` bucket, own-folder uploads, own-rows-only, admin Gmails see all) and checks login, saving,
playing via signed links, delete, session refresh, logout, admin access, and that the login panel stays hidden
until Google login is switched on.
