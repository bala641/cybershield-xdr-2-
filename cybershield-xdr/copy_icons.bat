@echo off
echo Copying icon files to dist folder...
copy /Y icon.png dist\CyberShield\icon.png
copy /Y icon.ico dist\CyberShield\icon.ico
echo Done!
dir dist\CyberShield\icon.*
