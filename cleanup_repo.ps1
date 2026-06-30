# cleanup_repo.ps1
# Run this from the project root: C:\Users\Krunal Bhatia\Desktop\smartflow-rpa
#
# What it does:
#   - Creates scripts/ and archive/ folders
#   - Moves one-off/generator scripts out of keywords/ into scripts/
#   - Archives old/uncertain files instead of deleting them
#   - Deletes confirmed leftover run artifacts at the project root
#
# Safe to re-run - uses -ErrorAction SilentlyContinue so it won't fail
# if a file was already moved or never existed on your machine.

Write-Host "Creating new folders..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path "scripts" | Out-Null
New-Item -ItemType Directory -Force -Path "archive" | Out-Null

Write-Host "Moving generator/one-off scripts into scripts/..." -ForegroundColor Cyan
Move-Item -Path "keywords/build_mock_data_v2.py"        -Destination "scripts/"  -ErrorAction SilentlyContinue
Move-Item -Path "keywords/run_batch_classification.py"  -Destination "scripts/"  -ErrorAction SilentlyContinue
Move-Item -Path "keywords/extract_already_paid_source.py" -Destination "scripts/" -ErrorAction SilentlyContinue
Move-Item -Path "load_data.py"                           -Destination "scripts/"  -ErrorAction SilentlyContinue

Write-Host "Archiving old/uncertain files (not deleted, just moved)..." -ForegroundColor Cyan
Move-Item -Path "keywords/credit_card_workflow.py"  -Destination "archive/" -ErrorAction SilentlyContinue
Move-Item -Path "test_credit_card.py"               -Destination "archive/" -ErrorAction SilentlyContinue
Move-Item -Path "keywords/debt_collection_workflow.py" -Destination "archive/" -ErrorAction SilentlyContinue
Move-Item -Path "pipeline_a.robot"                  -Destination "archive/" -ErrorAction SilentlyContinue

Write-Host "Deleting confirmed leftover run artifacts at root..." -ForegroundColor Cyan
Remove-Item -Path "log.html"   -ErrorAction SilentlyContinue
Remove-Item -Path "output.xml" -ErrorAction SilentlyContinue
Remove-Item -Path "report.html" -ErrorAction SilentlyContinue

Write-Host "Removing __pycache__ folders..." -ForegroundColor Cyan
Get-ChildItem -Path . -Filter "__pycache__" -Recurse -Directory | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "`nDone. Review the changes with: git status" -ForegroundColor Green
Write-Host "debt_collection_workflow.py was archived but you weren't sure if it's still needed -" -ForegroundColor Yellow
Write-Host "check archive/debt_collection_workflow.py against operational_actions.py before your next commit." -ForegroundColor Yellow