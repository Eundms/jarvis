LOCAL-OPS-1 | vvue notification | Synthetic exercise, no live incident
Environment: simulation, KST, 2026-12-18. Each window is ten minutes.
Endpoint: notification write. Service logs and database records unavailable.
Units: p95 and pool acquisition p95 are ms. Active and waiting are peak
counts per window, and need not be simultaneous. One application instance.
No change history or measurements after 11:20 available.

start,requests,status5xx,p95,pool_limit,active_peak,waiters_peak,acquire_p95,db_lock_waits
11:00,1200,6,190,10,7,0,8,2
11:10,1250,75,2450,10,10,26,1400,41
