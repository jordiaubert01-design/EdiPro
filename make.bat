:: MAKE FILE FOR EDIPRO
pause
path=%path%;C:\Program Files\7-Zip

:: REMOVE PREVIOUS BUILD FILES
del /s /q .\build
del /s /q .\dist

:: BUILD EXECUTABLE FILE
pyinstaller.exe -w --noconfirm -i ./varis/Edi.ico ./EdiPro.pyw 
pause

:: CREATE ZIP
del EdiPro.zip
cd .\dist\EdiPro
7z a ..\..\EdiPro.zip *
cd ..\..
7z a EdiPro.zip EdiCoder.py EdiCoderRTOS.py EdiCoderSCL.py diagram.xdi library.xdi EdiPro.xsd themes.json EdiPro.json license.txt AI User Manual.html .\svg 

:: MOVE TO DROPBOX PUBLIC FOLDER
cp EdiPro.zip C:\Users\IDJA01\Dropbox\Public\Idneo

pause
