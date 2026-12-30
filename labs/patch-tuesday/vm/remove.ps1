# Removes the last cumulative update, as an administrator would do if it broke something.
$v = '@@BUILD@@' -split '\.'
$list = & dism.exe /Online /Get-Packages /English | Select-String 'Package Identity : (Package_for_RollupFix\S+)' | ForEach-Object { $_.Matches[0].Groups[1].Value }
$list; $name = @($list | Where-Object { $_ -match "~~$($v[0])\.$($v[1])\." })[0]
if (-not $name) { "not found"; exit 1 }
$r = Start-Process dism.exe "/Online /Remove-Package /PackageName:$name /Quiet /NoRestart" -Wait -PassThru
"exit $($r.ExitCode)"
if ($r.ExitCode -notin 0, 3010) { Get-Content C:\Windows\Logs\DISM\dism.log -Tail 25; exit 1 }
exit 3010
