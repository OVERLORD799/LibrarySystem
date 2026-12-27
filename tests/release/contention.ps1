#requires -Version 7.0
# Monitor actual SQL lock waits for just the service process launched by this suite.
function Wait-BlockedRequest([int]$Expected) {
    $deadline=[datetime]::UtcNow.AddSeconds(3)
    do {
        $blocked=Read-Scalar "SELECT COUNT(DISTINCT r.session_id) FROM sys.dm_exec_requests r
          JOIN sys.dm_exec_sessions s ON s.session_id=r.session_id
          WHERE r.database_id=DB_ID() AND s.host_process_id=$serverPid
          AND r.wait_type LIKE 'LCK[_]M[_]%' AND r.blocking_session_id>0
          AND r.command='SELECT'"
        if ($blocked -eq $Expected) {return}
        Start-Sleep -Milliseconds 20
    } while ([datetime]::UtcNow -lt $deadline)
    throw [Data.DataException]::new("Expected $Expected waiting database sessions, saw $blocked")
}
function Invoke-Competition([string]$Id,[string]$Resource,[int]$EntityId,[array]$First,[array]$Second,
                            [int]$Status,[string]$Failure) {
    Assert-Target
    $lock=if ($Resource -eq 'reader') {
        "SELECT ReaderID FROM dbo.Readers WITH(UPDLOCK,HOLDLOCK,INDEX(PK_Readers),ROWLOCK) WHERE ReaderID=$EntityId"
    } elseif ($Resource -eq 'book') {
        "SELECT BookID FROM dbo.Books WITH(XLOCK,HOLDLOCK,INDEX(PK_Books),ROWLOCK) WHERE BookID=$EntityId"
    } else {throw 'Bad race type'}
    try {
        Assert-Case ((Read-Scalar "SET NOCOUNT ON; BEGIN TRANSACTION; $lock") -eq $EntityId) 'Lock target absent'
        $one=Start-Call @First
        Wait-BlockedRequest 1
        $two=Start-Call @Second
        Wait-BlockedRequest 2
        Assert-Case (!$one.Job.IsCompleted -and !$two.Job.IsCompleted) 'HTTP requests did not overlap'
    } finally {
        [void](Read-Scalar 'IF @@TRANCOUNT>0 ROLLBACK TRANSACTION')
    }
    $left=Read-Call $one
    $right=Read-Call $two
    Write-Host "RACE $Id locked $Resource=$EntityId, SQL blocked sessions 1 then 2, HTTP $($left.Status)/$($right.Status)"
    $results=@($left,$right)
    $win=@($results|Where-Object Status -eq $Status)
    $fail=@($results|Where-Object Status -eq 409)
    Assert-Case ($win.Count -eq 1 -and $fail.Count -eq 1 -and $fail[0].Code -ceq $Failure) "$Id expected single winner and $Failure"
    Assert-Stock
    return $win[0].Data
}

# A nontransactional sequence is a witness that the exact AFTER trigger was reached.
# All names are new to this run. Do not disable or modify the production history trigger.
function Invoke-InjectedFailure([string]$Table,[string]$Event,[string]$Predicate,[scriptblock]$Attempt) {
    Assert-Target
    Assert-Case ($Table -cin 'BookCopies','Accounts','Loans' -and $Event -cin 'INSERT','UPDATE') 'Unexpected fault location'
    $name='qa_'+[guid]::NewGuid().ToString('N')
    $seq=$name+'_witness'
    $createdSequence=$false
    $createdTrigger=$false
    try {
        [void](Read-Scalar "CREATE SEQUENCE dbo.$seq AS int START WITH 1 INCREMENT BY 1 NO CACHE")
        $createdSequence=$true
        [void](Read-Scalar "CREATE TRIGGER dbo.$name ON dbo.$Table AFTER $Event AS
        BEGIN
          SET NOCOUNT ON;
          IF EXISTS (SELECT 1 FROM inserted i WHERE $Predicate)
          BEGIN
            DECLARE @observed int=NEXT VALUE FOR dbo.$seq;
            THROW 54052, 'QA_INJECT', 1;
          END
        END")
        $createdTrigger=$true
        [void](& $Attempt)
        Assert-Case ((Read-Scalar "SELECT COUNT(*) FROM sys.sequences WHERE object_id=OBJECT_ID('dbo.$seq') AND CONVERT(int,last_used_value)=1") -eq 1) 'Failed to reach targeted statement'
        Write-Host "FAULT $Table AFTER $Event observed sequence=1, HTTP 500 INTERNAL_ERROR"
    } finally {
        if ($createdTrigger) {[void](Read-Scalar "DROP TRIGGER dbo.$name")}
        if ($createdSequence) {[void](Read-Scalar "DROP SEQUENCE dbo.$seq")}
        Assert-Case ((Read-Scalar "SELECT COUNT(*) FROM sys.objects WHERE name IN ('$name','$seq')") -eq 0) 'Temporary fault object remains'
    }
}

function Test-CompetingClosures([string]$Id,[string]$FirstAction,[string]$Key,[int]$Owner,[int]$Target) {
    $open=Invoke-Call POST loans $Key @{bookId=$Target} 201
    $idLoan=$open.loanId
    $giveBack=@('POST',"loans/$idLoan/return",$Key,$null)
    $cancel=@('DELETE',"loans/$idLoan",$Key,$null)
    if ($FirstAction -eq 'RETURNED') {
        $winner=Invoke-Competition $Id reader $Owner $giveBack $cancel 200 LOAN_NOT_ACTIVE
    } else {
        $winner=Invoke-Competition $Id reader $Owner $cancel $giveBack 200 LOAN_NOT_ACTIVE
    }
    Assert-Case ($winner.loanId -eq $idLoan -and $winner.copyId -eq $open.copyId -and
        $winner.status -ceq $FirstAction) "Unexpected first completion $Id"
    $final=Read-Scalar @'
SELECT CONCAT(l.LoanStatus,':',CONVERT(int,c.IsBorrowed),':',
 CASE WHEN l.ReturnedAt IS NULL THEN 0 ELSE 1 END,':',CASE WHEN l.CancelledAt IS NULL THEN 0 ELSE 1 END)
 FROM dbo.Loans l JOIN dbo.BookCopies c ON c.CopyID=l.CopyID WHERE l.LoanID=?
'@ @($idLoan)
    $expected=if ($FirstAction -eq 'RETURNED') {'RETURNED:0:1:0'} else {'CANCELLED:0:0:1'}
    Assert-Case ($final -ceq $expected) 'Terminal state and copy or timestamp differ'
    Confirm-Case $Id "loan=$idLoan copy=$($open.copyId) status/occupied/returned/cancelled=$final"
}
