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
    It 'does not take a workstation for a server' { { [pscustomobject]@{ Computer = 'PC1'; Product = 'Windows 11 Pro'; Build = '20348.100' } | Test-CAPatchLevel -DataPath $data -ErrorAction Stop } | Should -Throw '*Only Windows Server*' }
    It 'refuses a version it does not cover' { { Test-CAPatchLevel -Build 19045.1 -DataPath $data -ErrorAction Stop } | Should -Throw }
}
Describe 'Get-CASupportDate and Get-CADeadline' {
    It 'marks what has ended' { $r = Get-CASupportDate 'Old*' -DataPath $data; $r.Supported | Should -BeFalse; $r.DaysLeft | Should -BeLessThan 0 }
    It 'keeps products without an end date' { $r = Get-CASupportDate 'New*' -DataPath $data; $r.Supported | Should -BeTrue; $r.EndOfSupport | Should -BeNullOrEmpty }
    It 'hides past dates unless asked' { @(Get-CADeadline -DataPath $data).Count | Should -Be 1; @(Get-CADeadline -DataPath $data -IncludePast -Language es).Count | Should -Be 2 }
}
Describe 'Live data and this machine' -Tag Live {
    It 'reads the site' { (Get-CASupportDate 'Windows Server 2025').Product | Should -Be 'Windows Server 2025' }
    It 'checks this server' { $r = Test-CAPatchLevel; $r.Product | Should -BeLike 'Windows Server*'; $r.Install | Should -Match '^KB\d{7}$'; Write-Host ($r | Format-List | Out-String) }
}
