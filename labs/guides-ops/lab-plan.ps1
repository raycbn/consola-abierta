$r = & "$PSScriptRoot\dr-plan-check.ps1" "$PSScriptRoot\dr-plan-sample.csv" -Today '2026-12-30'; $r | Format-Table -AutoSize -Wrap | Out-String -Width 160
$t = $r | ForEach-Object { "$($_.Service): $($_.Problem)" }
foreach ($want in 'SQL Server: Last tested 576 days ago', "ERP: No owner", "ERP: Starts before or together with 'File server', which it needs", 'ERP: Back after 245 min, with a target of 180', 'File server: Restore never tested, or no date', "Intranet: Depends on 'Reports', which is not in the plan", 'Intranet: Test date in the future') { if ($t -notcontains $want) { throw "Missing: $want" } }
if ($t.Count -ne 7) { throw "Count $($t.Count)" }
Set-Content C:\loop.csv "service,depends_on,step,restore_minutes,rto_minutes,owner,last_restore_test`nA,B,1,5,60,x,2026-12-01`nB,A,2,5,60,x,2026-12-01"; $l = & "$PSScriptRoot\dr-plan-check.ps1" C:\loop.csv -Today '2026-12-30'; $l | Out-String; if (-not ($l.Problem -contains 'Circular dependency')) { throw 'loop' }; 'PLAN: PASSED'
