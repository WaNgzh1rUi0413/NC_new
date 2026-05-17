@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem 1) Run data.exe first to generate *new_node.csv / *new_link.csv.
rem 2) Run gOD.exe next to generate *new_od.csv.
rem 3) Then run this script to process all cities and OD multipliers 1-10.
rem Optional city id:
rem   ncrun.bat revised 63
rem runs only files whose base name starts with "63-".

set "SCRIPT_DIR=%~dp0"
set "REPO_ROOT=%SCRIPT_DIR%.."
set "NETWORK_DIR=%REPO_ROOT%\network"
set "REVISED_DIR=%REPO_ROOT%\revised_network"

set "MODE=%~1"
if /I "%MODE%"=="" set "MODE=both"
set "CITY_FILTER=%~2"
if /I not "%MODE%"=="network" if /I not "%MODE%"=="revised" if /I not "%MODE%"=="both" (
    echo Usage: ncrun.bat [network ^| revised ^| both] [city_id]
    exit /b 1
)

if /I "%MODE%"=="network" if not exist "%NETWORK_DIR%" (
    echo Missing network directory: %NETWORK_DIR%
    exit /b 1
)
if /I "%MODE%"=="revised" if not exist "%REVISED_DIR%" (
    echo Missing revised_network directory: %REVISED_DIR%
    exit /b 1
)
if /I "%MODE%"=="both" if not exist "%NETWORK_DIR%" if not exist "%REVISED_DIR%" (
    echo Missing network directories: %NETWORK_DIR% and %REVISED_DIR%
    exit /b 1
)

pushd "%SCRIPT_DIR%"
g++ -o data.exe -std=c++14 -g data.cpp -fopenmp
if errorlevel 1 (
    echo Failed to compile data.cpp
    popd
    exit /b 1
)
g++ -o gOD.exe -std=c++14 -g gOD.cpp -fopenmp
if errorlevel 1 (
    echo Failed to compile gOD.cpp
    popd
    exit /b 1
)
g++ -o temp.exe -std=c++14 -g igp.cpp -fopenmp
if errorlevel 1 (
    echo Failed to compile igp.cpp
    popd
    exit /b 1
)
popd

set "DATA_EXE=%SCRIPT_DIR%data.exe"
set "GOD_EXE=%SCRIPT_DIR%gOD.exe"
set "IGP_EXE=%SCRIPT_DIR%temp.exe"

if /I "%MODE%"=="network" call :processDir "%NETWORK_DIR%"
if /I "%MODE%"=="revised" call :processDir "%REVISED_DIR%"
if /I "%MODE%"=="both" (
    call :processDir "%NETWORK_DIR%"
    call :processDir "%REVISED_DIR%"
)

endlocal

exit /b 0

:processDir
set "SOURCE_DIR=%~1"
if not exist "%SOURCE_DIR%" exit /b 0

pushd "%REPO_ROOT%"
echo Processing: %SOURCE_DIR%
set "LINK_GLOB=*_link.csv"
if not "%CITY_FILTER%"=="" (
    set "LINK_GLOB=%CITY_FILTER%-*_link.csv"
    echo City filter: %CITY_FILTER%
)
set /a found=0
for /f "delims=" %%F in ('dir /b "%SOURCE_DIR%\!LINK_GLOB!" 2^>nul') do (
    set /a found+=1
    set "name=%%~nF"
    if /I "!name:~-8!"=="new_link" (
        rem skip *new_link.csv
    ) else (
        set "base=!name:_link=!"
        echo Running !base!
        set "nodeFile=%SOURCE_DIR%\!base!_node.csv"
        set "linkFile=%SOURCE_DIR%\!base!_link.csv"
        set "centerBase=!base!"
        if /I "!centerBase:~-9!"=="-original" set "centerBase=!centerBase:~0,-9!"
        set "centerFileRevised=%REPO_ROOT%\k_center\results\!centerBase!_kcenter_k10_binary_search_revised.csv"
        set "centerFilePlain=%REPO_ROOT%\k_center\results\!centerBase!_kcenter_k10_binary_search.csv"
        set "hasCenter=0"
        if exist "!centerFileRevised!" set "hasCenter=1"
        if exist "!centerFilePlain!" set "hasCenter=1"

        if not exist "!nodeFile!" (
            echo Skip !base!: missing source node/link files
        ) else if not exist "!linkFile!" (
            echo Skip !base!: missing source node/link files
        ) else if "!hasCenter!"=="0" (
            echo Skip !base!: missing center file
        ) else (
            set "runOk=1"
            pushd "%SCRIPT_DIR%"
            "%DATA_EXE%" "!base!"
            set "dataRc=!ERRORLEVEL!"
            popd
            if not "!dataRc!"=="0" (
                echo Skip !base!: data.exe failed
                set "runOk=0"
            ) else (
                echo data.exe ok for !base!
            )
            if "!runOk!"=="1" (
                set "newNode=%SOURCE_DIR%\!base!new_node.csv"
                set "newLink=%SOURCE_DIR%\!base!new_link.csv"
                if not exist "!newNode!" (
                    echo Skip !base!: missing new_node.csv
                    set "runOk=0"
                ) else if not exist "!newLink!" (
                    echo Skip !base!: missing new_link.csv
                    set "runOk=0"
                ) else (
                    echo new files: !newNode! and !newLink!
                )
            )
            if "!runOk!"=="1" (
                "%GOD_EXE%" "!base!"
                if errorlevel 1 (
                    echo Skip !base!: gOD.exe failed
                    set "runOk=0"
                ) else (
                    echo gOD.exe ok for !base!
                )
            )
            if "!runOk!"=="1" (
                set "newOd=%SOURCE_DIR%\!base!new_od.csv"
                if not exist "!newOd!" (
                    echo Skip !base!: missing new_od.csv
                    set "runOk=0"
                ) else (
                    echo new OD: !newOd!
                )
            )
            if "!runOk!"=="1" (
                for /L %%D in (1,1,10) do (
                    echo igp: !base! OD %%D
                    "%IGP_EXE%" "!base!" %%D
                )
            )
        )
    )
)
if "!found!"=="0" echo No !LINK_GLOB! files found in %SOURCE_DIR%
popd
exit /b 0
