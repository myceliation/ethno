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
  rem Plain "git init" works on every Git version; the branch is renamed to main after the first commit.
  git init
  echo [OK] Created local repository.
)

rem A crash or a closed window leaves .git\index.lock behind, and every later command then fails on it.
if exist .git\index.lock (
  echo [!] Removing a leftover lock from an earlier run.
  del /q .git\index.lock >nul 2>nul
)

rem Run the key check only when Python is installed, so a machine without it can still publish.
where python >nul 2>nul
if errorlevel 1 (
  echo [!] Python not found. Skipping the API key check.
) else (
  python tools\check_no_keys.py
  if errorlevel 1 (
    echo [X] The key check failed. Fix what it reports, then run this script again.
    pause & exit /b 1
  )
)

rem Without a name and address every commit stops with "Please tell me who you are".
git config user.email >nul 2>nul
if errorlevel 1 (
  git config user.email "ethno@users.noreply.github.com"
  git config user.name "Ethno publisher"
  echo [!] Gave this repository a local git name and address. Change them with "git config".
)

git add -A

rem Show git's own message instead of hiding it, and treat "nothing to commit" as success.
git commit -m "Update Ethno"
if errorlevel 1 (
  git diff --cached --quiet
  if not errorlevel 1 (
    echo [!] Nothing new to commit. The files already match the last commit.
  ) else (
    echo [X] Commit failed. Read the message above, fix it, then run this script again.
    pause & exit /b 1
  )
) else (
  echo [OK] Changes committed.
)

rem Some Git versions still start on master. Rename it so the push to main works.
for /f "delims=" %%b in ('git rev-parse --abbrev-ref HEAD 2^>nul') do set "ETHNO_BRANCH=%%b"
if not "%ETHNO_BRANCH%"=="main" if not "%ETHNO_BRANCH%"=="" (
  git branch -M main
  echo [!] Renamed the local branch %ETHNO_BRANCH% to main.
)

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

rem Without a remote there is nothing to push to, so say that plainly.
git remote get-url origin >nul 2>nul
if errorlevel 1 (
  echo [X] No remote named origin. Sign in with "gh auth login", or add it yourself with
  echo     git remote add origin https://github.com/myceliation/ethno.git
  pause & exit /b 1
)

git push -u origin main
if errorlevel 1 (
  rem A repo made with a README, or work done on another machine, makes the first push fail.
  echo [!] The push was refused. Lining the local history up with the remote and trying again.
  git fetch origin main
  git rebase origin/main
  if errorlevel 1 (
    git rebase --abort >nul 2>nul
    echo [X] The two histories do not line up. In this folder run
    echo     git pull --rebase --allow-unrelated-histories origin main
    echo     then run this script again.
    pause & exit /b 1
  )
  git push -u origin main
  if errorlevel 1 (
    echo [X] Push failed. Check the message above.
    pause & exit /b 1
  )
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
