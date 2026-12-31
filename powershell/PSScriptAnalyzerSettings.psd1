# The style of every script in this folder. The tests fail if one does not follow it.
@{
    Severity     = @('Error', 'Warning', 'Information')
    ExcludeRules = @(
        'PSUseBOMForUnicodeEncodedFile'
        'PSUseSingularNouns'
        'PSReviewUnusedParameter'
        'PSAvoidUsingWriteHost'
        'PSUseOutputTypeCorrectly'
    )
    Rules        = @{
        PSPlaceOpenBrace           = @{ Enable = $true; OnSameLine = $true; NewLineAfter = $true; IgnoreOneLineBlock = $true }
        PSPlaceCloseBrace          = @{ Enable = $true; NewLineAfter = $true; IgnoreOneLineBlock = $true; NoEmptyLineBefore = $true }
        PSUseConsistentIndentation = @{ Enable = $true; Kind = 'space'; IndentationSize = 4; PipelineIndentation = 'IncreaseIndentationForFirstPipeline' }
        PSUseConsistentWhitespace  = @{ Enable = $true; CheckOpenBrace = $true; CheckOpenParen = $true; CheckOperator = $false; CheckSeparator = $true; CheckPipe = $true; CheckInnerBrace = $true }
        PSUseCorrectCasing         = @{ Enable = $true }
        PSAvoidSemicolonsAsLineTerminators = @{ Enable = $true }
    }
}
