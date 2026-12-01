@echo off
rem Ethno 404 fix: GitHub Pages publishes from branch "main", folder /docs, but this repo's branch is "master".
cd /d "%~dp0"
echo Folder: %cd%
echo.
echo [1/3] Renaming local branch master to main...
git branch -M main
git branch
echo.
echo [2/3] Pushing main to GitHub...
git push -u origin main
if errorlevel 1 (echo [X] Push failed. The error is shown above.& pause & exit /b 1)
echo [OK] Pushed.
echo.
echo [3/3] Pointing GitHub Pages at main /docs...
where gh >nul 2>nul
if errorlevel 1 (
  echo [!] GitHub CLI not installed. Do this by hand:
  echo     github.com/myceliation/ethno  ^>  Settings  ^>  Pages  ^>  Branch: main, Folder: /docs  ^>  Save
  start https://github.com/myceliation/ethno/settings/pages
) else (
  gh api -X POST repos/myceliation/ethno/pages -f "source[branch]=main" -f "source[path]=/docs" 2>nul
  gh api -X PUT repos/myceliation/ethno/pages -f "source[branch]=main" -f "source[path]=/docs"
  gh api -X PATCH repos/myceliation/ethno -f default_branch=main >nul
  echo [OK] Pages set. Opening the settings page so you can see it says "Your site is live".
  start https://github.com/myceliation/ethno/settings/pages
)
echo.
echo The site appears at https://myceliation.github.io/ethno/ 1-5 minutes after this.
pause
