#requires -Version 7.0
# Private, per-run entities under a restored test database. Existing sample rows are never rewritten.
$groupName="借期-$runId"
$rule=@{categoryName=$groupName;maxBorrowCount=1;borrowPeriodDays=11}
$group=(Invoke-Call POST reader-categories $admin $rule 201).readerCategoryId
$keyOne=New-RandomInput
$keyTwo=New-RandomInput
$numberOne="02$runId"
$numberTwo="03$runId"
$newOne=New-ReaderPayload $numberOne $group 周清
$newTwo=New-ReaderPayload $numberTwo $group 陆月
$numberFault="04$runId"
$blocked=New-Enrollment (New-ReaderPayload $numberFault $group 齐芸) (New-RandomInput)
Invoke-InjectedFailure Accounts INSERT "i.LoginName=N'$numberFault' AND EXISTS (SELECT 1 FROM dbo.Readers r WHERE r.ReaderID=i.ReaderID AND r.ReaderNumber=i.LoginName)" {
    Invoke-Call POST readers $admin $blocked 500 INTERNAL_ERROR
}
Assert-Case ((Get-BindingCount $numberFault) -eq 0) 'Account failure left an orphan'
Confirm-Case QA-E01 'injected after account insert and matching reader, no orphan and no partial profile'
$profileOne=Invoke-Call POST readers $admin (New-Enrollment $newOne $keyOne) 201
$profileTwo=Invoke-Call POST readers $admin (New-Enrollment $newTwo $keyTwo) 201
$ownerOne=$profileOne.readerId
$ownerTwo=$profileTwo.readerId
$sessionOne=Get-Login $numberOne $keyOne
$sessionTwo=Get-Login $numberTwo $keyTwo

$topic=(Invoke-Call POST book-categories $admin @{categoryName="馆藏-$runId"} 201).bookCategoryId
$small=New-BookPayload "馆藏甲-$runId" $topic
$other=New-BookPayload "馆藏乙-$runId" $topic
$smallId=(Invoke-Call POST books $admin $small 201).bookId
$otherId=(Invoke-Call POST books $admin $other 201).bookId
$leftItem=@{bookId=$smallId;quantity=1;sourceLine=2;shelfLocation='甲, 1'}
$rightItem=@{bookId=$otherId;quantity=2;sourceLine=5;shelfLocation='乙 "2"'}
$batch=@{previewOnly=$true;items=@($leftItem,$rightItem)}
$dry=Invoke-Call POST copies/batch $admin $batch
$batchCount='SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID IN (?,?)'
$bookIds=@($smallId,$otherId)
Assert-Case ($dry.recordCount -eq 2 -and $dry.totalCopies -eq 3 -and (Read-Scalar $batchCount $bookIds) -eq 0) 'Dry run changed inventory'
$batch.previewOnly=$false
$rightItem.quantity=1000
[void](Invoke-Call POST copies/batch $admin $batch 400 BATCH_SIZE_EXCEEDED)
$rightItem.quantity=2
$rightItem.bookId=2147483647
$problem=Invoke-Call POST copies/batch $admin $batch 400 INVALID_BATCH
$errors=$problem.error.issues
Assert-Case ($errors.Count -eq 1 -and $errors[0].recordNumber -eq 2 -and $errors[0].sourceLine -eq 5 -and
    $errors[0].field -ceq 'bookId' -and $errors[0].reason.Length -gt 0) 'CSV line not preserved'
$rightItem.bookId=$otherId
Assert-Case ((Read-Scalar $batchCount $bookIds) -eq 0) 'Invalid batch leaked writes'
Invoke-InjectedFailure BookCopies INSERT "i.BookID=$otherId AND EXISTS (SELECT 1 FROM dbo.BookCopies c WHERE c.BookID=$smallId)" {
    Invoke-Call POST copies/batch $admin $batch 500 INTERNAL_ERROR
}
Assert-Case ((Read-Scalar $batchCount $bookIds) -eq 0) 'First book not rolled back'
$records=(Invoke-Call POST copies/batch $admin $batch 201).copies
Assert-Case ($records.Count -eq 3 -and @($records.copyId | Sort-Object -Unique).Count -eq 3 -and
    (Read-Scalar $batchCount $bookIds) -eq 3) 'Batch cardinality'
$physical=(Invoke-Call GET "books/$smallId/copies" $admin).items[0].copyId
Assert-Case ((Invoke-Call GET "books/$smallId" $student).availableCopies -eq 1 -and
    (Invoke-Call GET "books/$otherId" $student).availableCopies -eq 2) 'Available counts before borrowing'
Confirm-Case QA-E02 "books=$smallId/$otherId, preview 0, 1001 rejected, missing record 2 line 5, second-book fault rolled back to 0, valid commit 3"

Invoke-InjectedFailure Loans INSERT "i.ReaderID=$ownerOne AND EXISTS(SELECT 1 FROM dbo.BookCopies c WHERE c.CopyID=i.CopyID AND c.IsBorrowed=1)" {
    Invoke-Call POST loans $sessionOne @{bookId=$smallId} 500 INTERNAL_ERROR
}
Assert-Stock
Assert-Case ((Read-Scalar 'SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=?' @($ownerOne)) -eq 0 -and
    (Invoke-Call GET "books/$smallId" $student).availableCopies -eq 1) 'Failed loan held the last copy'
$open=Invoke-Call POST loans $sessionOne @{bookId=$smallId} 201
$initialLoan=$open.loanId
Assert-Case ($open.copyId -eq $physical -and $open.readerId -eq $ownerOne -and $open.readerCategorySnapshot -ceq $groupName -and
    $open.borrowPeriodDaysSnapshot -eq 11 -and $open.status -ceq 'BORROWED' -and
    (([datetimeoffset]$open.dueAt)-([datetimeoffset]$open.borrowedAt)).TotalDays -eq 11) 'Initial loan terms'
Invoke-InjectedFailure BookCopies UPDATE "i.CopyID=$physical AND i.IsBorrowed=0 AND EXISTS(SELECT 1 FROM dbo.Loans WHERE LoanID=$initialLoan AND LoanStatus='RETURNED')" {
    Invoke-Call POST "loans/$initialLoan/return" $sessionOne $null 500 INTERNAL_ERROR
}
Assert-Case ((Read-Scalar 'SELECT LoanStatus FROM dbo.Loans WHERE LoanID=? AND ReturnedAt IS NULL AND CancelledAt IS NULL' @($initialLoan)) -ceq 'BORROWED' -and
    (Invoke-Call GET "books/$smallId" $student).availableCopies -eq 0) 'Failed release changed the active state'
Assert-Stock
Confirm-Case QA-E03 "claim rollback and release rollback verified against loan=$initialLoan copy=$physical API and SQL"

$rule.borrowPeriodDays=17
$rule.categoryName="新借期-$runId"
[void](Invoke-Call PUT "reader-categories/$group" $admin $rule)
$small.title="再版-$runId"
[void](Invoke-Call PUT "books/$smallId" $admin $small)
[void](Invoke-Call PUT "book-categories/$topic" $admin @{categoryName="重分类-$runId"})
$newOne.displayName='周晴'
$newOne.isActive=$false
[void](Invoke-Call PUT "readers/$ownerOne" $admin $newOne)
[void](Invoke-Call POST loans $sessionOne @{bookId=$otherId} 409 READER_INACTIVE)
$frozen=Invoke-Call GET "loans/$initialLoan" $sessionOne
Assert-Case ($frozen.readerCategorySnapshot -ceq $groupName -and $frozen.borrowPeriodDaysSnapshot -eq 11 -and
    $frozen.dueAt -ceq $open.dueAt -and $frozen.displayName -ceq '周晴' -and
    $frozen.currentReaderCategoryName -ceq $rule.categoryName -and $frozen.title -ceq $small.title -and
    $frozen.bookCategoryName -ceq "重分类-$runId") 'Borrow-time facts or live joins changed incorrectly'
$returned=Invoke-Call POST "loans/$initialLoan/return" $sessionOne
Assert-Case ($returned.status -ceq 'RETURNED' -and $null -ne $returned.returnedAt -and
    $null -eq $returned.cancelledAt -and !$returned.isOverdue) 'Return timestamps'
[void](Invoke-Call DELETE "loans/$initialLoan" $sessionOne $null 409 LOAN_NOT_ACTIVE)
[void](Invoke-Call POST "loans/$initialLoan/return" $sessionOne $null 409 LOAN_NOT_ACTIVE)
[void](Invoke-Call DELETE "readers/$ownerOne" $admin $null 409 IN_USE)
[void](Invoke-Call DELETE "copies/$physical" $admin $null 409 IN_USE)
$newOne.isActive=$true
[void](Invoke-Call PUT "readers/$ownerOne" $admin $newOne)
Assert-Stock
Confirm-Case QA-C05 "loan=$initialLoan preserved 11 days after 17-day change, live joins updated, inactive return, terminal and deletion protection"

$one=@('POST','loans',$sessionOne,@{bookId=$smallId})
$two=@('POST','loans',$sessionTwo,@{bookId=$smallId})
$claimed=Invoke-Competition QA-E04 book $smallId $one $two 201 NO_AVAILABLE_COPY
Assert-Case ($claimed.copyId -eq $physical -and $claimed.borrowPeriodDaysSnapshot -eq 17 -and
    (Read-Scalar "SELECT COUNT(*) FROM dbo.Loans WHERE CopyID=? AND LoanStatus='BORROWED'" @($physical)) -eq 1) 'Double checkout'
$borrower=if ($claimed.readerId -eq $ownerOne) {$sessionOne} elseif ($claimed.readerId -eq $ownerTwo) {$sessionTwo} else {throw 'Unknown borrower'}
$cleared=Invoke-Call DELETE "loans/$($claimed.loanId)" $borrower
Assert-Case ($cleared.status -ceq 'CANCELLED' -and $null -eq $cleared.returnedAt -and $null -ne $cleared.cancelledAt) 'Cancel state'
[void](Invoke-Call POST "loans/$($claimed.loanId)/return" $borrower $null 409 LOAN_NOT_ACTIVE)
[void](Invoke-Call DELETE "loans/$($claimed.loanId)" $borrower $null 409 LOAN_NOT_ACTIVE)
$activeOnly=Invoke-Call GET loans $borrower
$complete=Invoke-Call GET 'loans?includeCancelled=true' $borrower
Assert-Case ($complete.total -eq $activeOnly.total+1 -and $complete.items[0].loanId -eq $claimed.loanId) 'Default history masking'
Assert-Stock
Confirm-Case QA-E04 "copy=$physical one winner 201, one NO_AVAILABLE_COPY, cancel retained and hidden by default"

$sameOwner=@('POST','loans',$sessionOne,@{bookId=$otherId})
$quota=Invoke-Competition QA-E05 reader $ownerOne $one $sameOwner 201 BORROW_LIMIT_REACHED
Assert-Case ($quota.readerId -eq $ownerOne -and
    (Read-Scalar "SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=? AND LoanStatus='BORROWED'" @($ownerOne)) -eq 1) 'Reader over quota'
[void](Invoke-Call POST "loans/$($quota.loanId)/return" $sessionOne)
Assert-Stock
Confirm-Case QA-E05 "reader=$ownerOne one winner, BORROW_LIMIT_REACHED for other request, returned to full stock"

Test-CompetingClosures QA-E06 RETURNED $sessionOne $ownerOne $smallId
Test-CompetingClosures QA-E07 CANCELLED $sessionOne $ownerOne $smallId
$history=Invoke-Call GET "admin/loans?readerId=$ownerOne&bookId=$smallId" $admin
Assert-Case ($history.total -ge 3 -and $history.items[0].status -ceq 'CANCELLED') 'Staff history'
$latest=$history.items[0].loanId
$detail=Invoke-Call GET "admin/loans/$latest" $admin
Assert-Case ($detail.readerId -eq $ownerOne -and $detail.borrowPeriodDaysSnapshot -eq 17 -and
    $detail.copyId -eq $physical) 'Final detail'
[void](Invoke-Call GET "loans/$latest" $sessionTwo $null 404 NOT_FOUND)
$birth=$serverBirth
Invoke-Launcher -Stop
Invoke-Launcher
Assert-Case ($serverBirth -gt $birth) 'No actual server restart'
[void](Invoke-Call GET books $admin $null 401 UNAUTHENTICATED)
[void](Invoke-Call GET loans $sessionOne $null 401 UNAUTHENTICATED)
$freshAdmin=Get-Login librarian $seedUsers['librarian'].GetNetworkCredential().Password ADMIN
$freshReader=Get-Login $numberOne $keyOne
$persisted=Invoke-Call GET "admin/loans/$latest" $freshAdmin
$own=Invoke-Call GET "loans/$latest" $freshReader
Assert-Case ($persisted.status -ceq 'CANCELLED' -and $own.loanId -eq $latest -and
    $persisted.cancelledAt -ceq $detail.cancelledAt -and $persisted.copyId -eq $own.copyId -and
    (Read-Scalar "SELECT COUNT(*) FROM dbo.Loans WHERE LoanID=? AND LoanStatus='CANCELLED' AND CancelledAt IS NOT NULL" @($latest)) -eq 1) 'History lost after restart'
[void](Invoke-Call POST auth/logout $freshReader)
[void](Invoke-Call POST auth/logout $freshAdmin)
Assert-Stock
Assert-Target
Assert-Case ((Read-Scalar 'SELECT COUNT(*) FROM sys.triggers WHERE is_ms_shipped=0') -eq 1 -and
    (Read-Scalar 'SELECT COUNT(*) FROM sys.sequences') -eq 0) 'Fault fixtures remain'
Assert-Case ((Read-Scalar 'SELECT COUNT(*) FROM dbo.Readers') -eq $before+2) 'Unexpected readers added'
$summary=Read-Scalar @'
SELECT CONCAT((SELECT COUNT(*) FROM dbo.Accounts),'/',(SELECT COUNT(*) FROM dbo.Readers),'/',
 (SELECT COUNT(*) FROM dbo.Books),'/',(SELECT COUNT(*) FROM dbo.BookCopies),'/',
 (SELECT COUNT(*) FROM dbo.Loans),'/',(SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='BORROWED'))
'@
Confirm-Case QA-C06 "restart invalidated old sessions; loan=$latest SQL and both roles agree; accounts/readers/books/copies/loans/active=$summary"
