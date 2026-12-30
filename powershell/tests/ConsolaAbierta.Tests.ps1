BeforeAll {
    Import-Module "$PSScriptRoot/../ConsolaAbierta/ConsolaAbierta.psd1" -Force
    $data = "$PSScriptRoot/data"
}
Describe 'Test-CAPatchLevel' {
    It 'finds nothing missing on the latest build' { $r = Test-CAPatchLevel -Build 20348.300 -DataPath $data; $r.UpToDate | Should -BeTrue; $r.MissingFixes | Should -Be 0 }
    It 'adds up what came later' { $r = Test-CAPatchLevel -Build 10.0.20348.100 -DataPath $data; $r.MissingFixes | Should -Be 12; $r.MissingUpdates | Should -Be 2; $r.Exploited | Should -Be @('CVE-2026-0002'); $r.Install | Should -Be 'KB3000003'; $r.TargetBuild | Should -Be '20348.300' }
    It 'counts a hotpatch as its full update' { (Test-CAPatchLevel -Build 20348.290 -DataPath $data).UpToDate | Should -BeTrue }
    It 'takes builds from the pipeline' { @('20348.100', '20348.300' | Test-CAPatchLevel -DataPath $data).Count | Should -Be 2 }
    It 'refuses a short number' { { Test-CAPatchLevel -Build 20348 -DataPath $data -ErrorAction Stop } | Should -Throw }
    It 'refuses a version it does not cover' { { Test-CAPatchLevel -Build 19041.1 -DataPath $data -ErrorAction Stop } | Should -Throw }
}
Describe 'Test-CAPatchLevel on workstations' {
    It 'tells Windows 11 24H2 from Server 2025' { $r = Test-CAPatchLevel -Build 26100.100 -Product 'Windows 11 Enterprise' -DataPath $data; $r.Product | Should -Be 'Windows 11 24H2'; $r.MissingFixes | Should -Be 9; $r.Exploited | Should -Be @('CVE-2026-0003'); $r.Install | Should -Be 'KB4000002'; $r.Note | Should -BeNullOrEmpty }
    It 'counts a hotpatch as its full update' { (Test-CAPatchLevel -Build 26100.190 -Product 'Windows 11 Enterprise' -DataPath $data).UpToDate | Should -BeTrue }
    It 'says that Pro no longer gets updates' { $r = Test-CAPatchLevel -Build 26100.200 -Product 'Windows 11 Pro' -DataPath $data; $r.UpToDate | Should -BeFalse; $r.Note | Should -BeLike 'No more updates*2026-10-13*' }
    It 'keeps LTSC apart' { (Test-CAPatchLevel -Build 26100.200 -Product 'Windows 11 Enterprise LTSC 2024' -DataPath $data).UpToDate | Should -BeTrue }
    It 'does not call an ended version up to date' { (Test-CAPatchLevel -Build 22631.50 -DataPath $data).UpToDate | Should -BeFalse }
    It 'mentions ESU on Windows 10' { $r = Test-CAPatchLevel -Build 19045.20 -DataPath $data; $r.UpToDate | Should -BeTrue; $r.Note | Should -BeLike '*Extended Security Updates*' }
    It 'takes servers and workstations together' { $r = @([pscustomobject]@{ Computer = 'SRV1'; Product = 'Windows Server 2022 Standard'; Build = '20348.300' }, [pscustomobject]@{ Computer = 'PC1'; Product = 'Windows 10 Pro'; Build = '19045.10' } | Test-CAPatchLevel -DataPath $data); $r.Computer | Should -Be @('SRV1', 'PC1'); $r.MissingFixes | Should -Be @(0, 6) }
}
Describe 'Get-CASupportDate and Get-CADeadline' {
    It 'marks what has ended' { $r = Get-CASupportDate 'Old*' -DataPath $data; $r.Supported | Should -BeFalse; $r.DaysLeft | Should -BeLessThan 0 }
    It 'keeps products without an end date' { $r = Get-CASupportDate 'New*' -DataPath $data; $r.Supported | Should -BeTrue; $r.EndOfSupport | Should -BeNullOrEmpty }
    It 'hides past dates unless asked' { @(Get-CADeadline -DataPath $data).Count | Should -Be 1; @(Get-CADeadline -DataPath $data -IncludePast -Language es).Count | Should -Be 2 }
}
Describe 'Live data and this machine' -Tag Live {
    It 'reads the site' { (Get-CASupportDate 'Windows Server 2025').Product | Should -Be 'Windows Server 2025' }
    It 'checks this computer' { $r = Test-CAPatchLevel; $r.Product | Should -Be $(if ((Get-CABuild).Product -match 'Server (\d+)') { "Windows Server $($Matches[1])" } else { $r.Product }); $r.Product | Should -BeLike 'Windows *'; $r.Install | Should -Match '^KB\d{7}$'; Write-Host ($r | Format-List | Out-String) }
}
