@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  ============================================
echo    Vstavka tokena dlya bota Igra s klassom
echo  ============================================
echo.
echo  Chto delat:
echo    1) Skopiruy token iz BotFather (klikni po nemu v chate)
echo    2) Klikni PRAVOY knopkoy myshi po etomu chyornomu oknu
echo       (token vstavitsya - mozhet byt ne viden, eto normalno)
echo    3) Nazhmi Enter
echo.
set /p "TOKEN=Vstav token i nazhmi Enter: "
>.env echo BOT_TOKEN=%TOKEN%
echo.
echo  Gotovo! Token zapisan v fayl .env
echo  Mozhesh zakryt eto okno i napisat Claude: gotovo
echo.
pause
