# Plan
Use authenticated account namespaces for LangGraph, clear browser state on logout and restrict database queries.
Route chat through shared validated handlers with progress events. Test with fake models.
Centralize refund checks and ledger writes in Store. Validate transitions at persistence boundaries.
Ship an explicit Supabase migration and test the client contract offline. Never change a live database during local tests.
Time stages without logging content. Cache public data only. Verify UI syntax and run pytest.
