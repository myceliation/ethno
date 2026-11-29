@echo off
rem Publishes this folder to github.com/myceliation/ethno and turns on GitHub Pages.
rem Needs Git for Windows. The GitHub CLI (gh) is optional but lets this script create the repo for you.
cd /d "%~dp0"
setlocal

where git >nul 2>nul
if errorlevel 1 (
  echo [X] Git is not installed. Get it from https://git-scm.com/download/win
  pause & exit /b 1
)

if not exist .git (
  git init -b main
  echo [OK] Created local repository.
)
git add -A
git commit -m "Update Ethno" >nul 2>nul
echo [OK] Changes committed.

git remote get-url origin >nul 2>nul
if errorlevel 1 (
  where gh >nul 2>nul
  if errorlevel 1 (
    echo [!] GitHub CLI not found. Create an EMPTY public repo named "ethno" at https://github.com/new
    echo     then press any key to continue.
    pause >nul
    git remote add origin https://github.com/myceliation/ethno.git
  ) else (
    gh repo view myceliation/ethno >nul 2>nul
    if errorlevel 1 (
      gh repo create myceliation/ethno --public --source . --remote origin
      echo [OK] Created github.com/myceliation/ethno
    ) else (
      git remote add origin https://github.com/myceliation/ethno.git
    )
  )
)

git push -u origin main
if errorlevel 1 (
  echo [X] Push failed. Check the message above.
  pause & exit /b 1
)
echo [OK] Pushed.

where gh >nul 2>nul
if errorlevel 1 (
  echo [!] Turn on Pages yourself: repo Settings, Pages, Branch "main", folder "/docs", Save.
) else (
  gh api -X POST repos/myceliation/ethno/pages -f "source[branch]=main" -f "source[path]=/docs" >nul 2>nul
  echo [OK] GitHub Pages turned on, or was already on.
)
echo.
echo Site: https://myceliation.github.io/ethno/  (first build takes a minute or two)
pause
