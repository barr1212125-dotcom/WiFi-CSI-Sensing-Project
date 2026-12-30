from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QDialog, QFileDialog
from datetime import datetime
from pathlib import Path
import os
from Database import CreateDatabase
from Communication import RecordingPackets
from PySide6.QtCore import QSettings

UI_DIRECTORY = Path(__file__).resolve().parent

Settings = QSettings("WiFi Sensing Project", "CSI_GUI")
LastSavedPath = Settings.value("recording/last_path", "")
LastMetadata = Settings.value("recording/last_metadata", {})

def RecordSave_CB(MainWindow):
    global LastSavedPath, LastMetadata
    Packets = tuple(RecordingPackets)

    loader = QUiLoader()
    RecGUI = loader.load(str(UI_DIRECTORY / "RecordingGUI.ui"), MainWindow)
    RecGUI.QSavePath.setEnabled(bool(LastSavedPath))

    if LastMetadata:
        RecGUI.MeasureName.setText(LastMetadata["Name"])
        RecGUI.Location.setText(LastMetadata["Location"])
        RecGUI.MeasureType.setCurrentText(LastMetadata["Type"])
        RecGUI.DoorStatus.setCurrentText(LastMetadata["Door"])
        RecGUI.LinkType.setCurrentText(LastMetadata["Link"])
        RecGUI.PplCount.setValue(LastMetadata["People_Count"])
        RecGUI.TXRXDistance.setValue(LastMetadata["AntDistance"])
        RecGUI.Notes.setPlainText(LastMetadata["Notes"])

    RecGUI.SavePath.setText(LastSavedPath)

    RecGUI.BrowseFolder.clicked.connect(lambda: BrowseFolder_CB(RecGUI))
    RecGUI.QSavePath.clicked.connect(lambda: RecGUI.done(2))

    Result = RecGUI.exec()
    RecGUI.deleteLater()
    if Result == QDialog.DialogCode.Accepted or Result == 2:
        Metadata = {
            "Name": RecGUI.MeasureName.text(),
            "Location": RecGUI.Location.text(),
            "Type": RecGUI.MeasureType.currentText(),
            "Door": RecGUI.DoorStatus.currentText(),
            "Link": RecGUI.LinkType.currentText(),
            "People_Count": RecGUI.PplCount.value(),
            "AntDistance": RecGUI.TXRXDistance.value(),
            "Notes": RecGUI.Notes.toPlainText()
            }

        if not Metadata["Name"].strip():
            print("Measurement name is empty. Data will not be saved.")
            return

        if Result == QDialog.DialogCode.Accepted:
            Path = RecGUI.SavePath.text()

            if not Path:
                print("No folder selected. Data will not be saved.")
                return

        elif Result == 2:
            Path = os.path.join(LastSavedPath, Metadata["Type"])
            os.makedirs(Path, exist_ok=True)

        StartTime = datetime.now().astimezone()

        Metadata["Date"] = StartTime.strftime("%d/%m/%Y")
        Metadata["Time"] = StartTime.strftime("%H:%M:%S")

        DatabasePath = GetUniquePath(Path, Metadata["Name"], ".db")
        CreateDatabase(DatabasePath, Metadata, Packets)

        LastMetadata = Metadata.copy()

        if Result == QDialog.DialogCode.Accepted:
            LastSavedPath = Path

        Settings.setValue("recording/last_path", LastSavedPath)
        Settings.setValue("recording/last_metadata", LastMetadata)



def BrowseFolder_CB(RecGUI):
    Folder = QFileDialog.getExistingDirectory(RecGUI, "Select Folder")

    if Folder:
        RecGUI.SavePath.setText(Folder)

def GetUniquePath(Path, FileName, Extension):
    Counter = 1
    FullPath = os.path.join(Path, FileName + Extension)

    while os.path.exists(FullPath):
        FullPath = os.path.join(Path, f"{FileName} ({Counter}){Extension}")
        Counter += 1

    return FullPath
