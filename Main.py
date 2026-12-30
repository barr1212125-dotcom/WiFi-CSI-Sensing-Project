import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication,QComboBox,QLineEdit
from PySide6.QtUiTools import QUiLoader
from PySide6.QtCore import QTimer
from GUI_Control import ResetData_CB
from Communication import COMRefresh_CB, EBbtn_CB, ReadData_CB
from Communication import UpdateWiFiStatus, WiFiConnect_CB, WiFiDisconnect_CB, WiFiStatus_CB,WiFiTimeout_CB,WiFiFilter
from Recording import RecordSave_CB
from Graphs import SetupGraph

UI_DIRECTORY = Path(__file__).resolve().parent

app = QApplication(sys.argv)
loader = QUiLoader()
MainWindow = loader.load(str(UI_DIRECTORY / "mainGUI.ui"))

MainWindow.RSTdata.clicked.connect(lambda: ResetData_CB(MainWindow))
MainWindow.COMRefresh.clicked.connect(lambda: COMRefresh_CB(MainWindow))
MainWindow.ENbtn.clicked.connect(lambda: EBbtn_CB(MainWindow))
MainWindow.Status_LED.setFixedSize(20, 20)
MainWindow.Status_LED.setText("")
MainWindow.Password_TXT.setEchoMode(QLineEdit.EchoMode.Password)
MainWindow.WiFi_Select.setEditable(True)
MainWindow.WiFi_Select.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
MainWindow.WiFi_Select.setCompleter(None)
MainWindow.WiFi_Select.lineEdit().setPlaceholderText("Select Network")
MainWindow.WiFi_Select.clear()
MainWindow.WiFiTimer = QTimer(MainWindow)
MainWindow.WiFiTimer.setSingleShot(True)
MainWindow.WiFiTimer.timeout.connect(lambda: WiFiTimeout_CB(MainWindow))
MainWindow.WiFiFilter = WiFiFilter(MainWindow)

MainWindow.WiFi_Select.installEventFilter(MainWindow.WiFiFilter)
MainWindow.WiFiConnect_BTN.clicked.connect(lambda: WiFiConnect_CB(MainWindow))
MainWindow.WiFiDisconnect_BTN.clicked.connect(lambda: WiFiDisconnect_CB(MainWindow))
MainWindow.Password_TXT.returnPressed.connect(lambda: WiFiConnect_CB(MainWindow))
MainWindow.WiFi_Select.currentTextChanged.connect(lambda: MainWindow.Password_TXT.clear())
MainWindow.COMselect.activated.connect(lambda: WiFiStatus_CB(MainWindow))
UpdateWiFiStatus(MainWindow, "DISCONNECTED")
COMRefresh_CB(MainWindow)

ReadTimer = QTimer(MainWindow)
ReadTimer.timeout.connect(lambda: ReadData_CB(MainWindow))
ReadTimer.start(20)

MainWindow.RecordSave.clicked.connect(lambda: RecordSave_CB(MainWindow))

GraphWindow = loader.load(str(UI_DIRECTORY / "GraphView.ui"))
GraphWindow.setWindowTitle("Graph View")
SetupGraph(GraphWindow)
MainWindow.GraphView.clicked.connect(GraphWindow.show)

MainWindow.show()

if MainWindow.COMselect.count() == 1:
    WiFiStatus_CB(MainWindow)

sys.exit(app.exec())