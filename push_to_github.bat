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
python tools\check_no_keys.py
if errorlevel 1 (
  pause & exit /b 1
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
rem Copy API keys from tools\keys.json into encrypted GitHub repository secrets, so the
rem monthly refresh can use them. The keys never enter the repository or the site.
where gh >nul 2>nul
if not errorlevel 1 if exist tools\keys.json (
  python -c "import json,subprocess;k=json.load(open(r'tools\keys.json'));n=[x for x in ('MINDAT_KEY','SI_KEY','DPLA_KEY','BHL_KEY','CORE_KEY','NATIVE_LAND_KEY') if k.get(x)];[subprocess.run(['gh','secret','set',x,'--repo','myceliation/ethno'],input=k[x],text=True,check=False,capture_output=True) for x in n];print('[OK] Set',len(n),'repository secrets:',', '.join(n))"
)
echo.
echo Site: https://myceliation.github.io/ethno/  (first build takes a minute or two)
pause
