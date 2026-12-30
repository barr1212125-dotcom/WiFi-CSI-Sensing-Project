import serial
from serial.tools import list_ports
import csv
import json
from PySide6.QtCore import QObject, QEvent, Qt

RecordingPackets = []
DisplaySamples = []
RecordingActive = False

ser = serial.Serial(baudrate=921600, timeout=0, write_timeout=0.2)

ser.dtr = False
ser.rts = False

RXbuffer = b""
CSI_requested = False
WiFiNetworks = []
WiFiAction = None
WiFiState = "DISCONNECTED"

def UpdateWiFiStatus(MainWindow, State):
    global WiFiState

    WiFiState = State

    Colors = {
        "DISCONNECTED": "rgb(220, 0, 0)",
        "CONNECTING": "rgb(255, 215, 0)",
        "CONNECTED": "rgb(0, 200, 0)"
        }

    MainWindow.Status.setText(State)
    MainWindow.Status_LED.setStyleSheet(
        f"background-color: {Colors[State]};"
        "border-radius: 10px;"
        "border: 1px solid rgb(50, 50, 50);"
    )

    UpdateWiFiControls(MainWindow)

def UpdateWiFiControls(MainWindow):
    Busy = WiFiAction is not None
    Measuring = CSI_requested or RecordingActive
    Connected = WiFiState == "CONNECTED"
    Available = not Busy and not Measuring

    MainWindow.WiFi_Select.setEnabled(Available)
    MainWindow.Password_TXT.setEnabled(not Measuring)
    MainWindow.WiFiConnect_BTN.setEnabled(Available)
    MainWindow.WiFiDisconnect_BTN.setEnabled(Available and Connected)

    MainWindow.COMselect.setEnabled(Available)
    MainWindow.COMRefresh.setEnabled(Available)
    MainWindow.ENbtn.setEnabled(not Busy and (Connected or Measuring))

def COMRefresh_CB(MainWindow):
    MainWindow.COMselect.clear()
    ports = list_ports.comports()

    for port in ports:
        MainWindow.COMselect.addItem(port.device)


def OpenPort(MainWindow):
    global RXbuffer

    Port = MainWindow.COMselect.currentText()

    if not Port:
        raise serial.SerialException("Select COM port")

    if ser.is_open and ser.port != Port:
        ser.close()

    if not ser.is_open:
        RXbuffer = b""
        ser.port = Port
        ser.open()


def EBbtn_CB(MainWindow):
    global CSI_requested

    if WiFiAction is not None:
        return

    try:
        OpenPort(MainWindow)

        if not CSI_requested:
            if WiFiState != "CONNECTED":
                return

            ser.write(b"START\n")
            CSI_requested = True

        else:
            ser.write(b"STOP\n")
            CSI_requested = False

        UpdateWiFiControls(MainWindow)

    except serial.SerialException as Error:
        MainWindow.RawData.appendPlainText(str(Error))

def ResetMeasurementDisplay(MainWindow):
    DisplaySamples.clear()
    MainWindow.RSSIprint.display(0)
    MainWindow.SNRprint.display(0)
    MainWindow.PcktRecv.display(0)
    MainWindow.TimerPrint.display(0)

def WiFiFinish(MainWindow):
    global WiFiAction

    WiFiAction = None

    MainWindow.WiFiTimer.stop()
    UpdateWiFiControls(MainWindow)

def WiFiRequest(MainWindow, Command, Action):
    global WiFiAction

    if CSI_requested or RecordingActive:
        return

    if WiFiAction is not None:
        return

    try:
        OpenPort(MainWindow)
        ser.write(Command)
        WiFiAction = Action

        if Action == "CONNECT":
            UpdateWiFiStatus(MainWindow, "CONNECTING")
        UpdateWiFiControls(MainWindow)

        MainWindow.WiFiTimer.start(40000)
    except serial.SerialException as Error:
        MainWindow.RawData.appendPlainText(str(Error))

        WiFiFinish(MainWindow)

def WiFiScan_CB(MainWindow):
    if WiFiAction is not None:
        return
    WiFiNetworks.clear()
    WiFiRequest(MainWindow, b"SCAN\n", "SCAN")

def WiFiConnect_CB(MainWindow):
    SSID = MainWindow.WiFi_Select.currentText()
    Password = MainWindow.Password_TXT.text()

    if not SSID:
        MainWindow.RawData.appendPlainText("Select a WiFi network")
        return
    if "|" in SSID or len(SSID.encode("utf-8")) > 32:
        MainWindow.RawData.appendPlainText("Invalid network name")
        return
    if any(Char in SSID or Char in Password for Char in "\r\n\x00"):
        MainWindow.RawData.appendPlainText("Invalid character")
        return
    if Password and not 8 <= len (Password.encode("utf-8")) <= 63:
        MainWindow.RawData.appendPlainText("Invalid password length")
        return

    Command = f"WIFI|{SSID}|{Password}\n"
    WiFiRequest(MainWindow, Command.encode("utf-8"), "CONNECT")

def WiFiDisconnect_CB(MainWindow):
    WiFiRequest(MainWindow, b"DISCONNECT\n", "DISCONNECT")

def WiFiStatus_CB(MainWindow):
    if WiFiAction is not None:
        return

    if not ser.is_open or ser.port != MainWindow.COMselect.currentText():
        UpdateWiFiStatus(MainWindow, "DISCONNECTED")

        MainWindow.WiFi_Select.clear()
        MainWindow.Password_TXT.clear()

    WiFiRequest(MainWindow, b"STATUS\n", "STATUS")

def WiFiTimeout_CB(MainWindow):
    Action = WiFiAction
    MainWindow.RawData.appendPlainText("ESP32 communication timeout")
    WiFiFinish(MainWindow)

    if Action == "STATUS":
        UpdateWiFiStatus(MainWindow, "DISCONNECTED")
    elif Action in ("CONNECT", "DISCONNECT"):
        WiFiStatus_CB(MainWindow)

class WiFiFilter(QObject):
    def __init__(self, MainWindow):
        super().__init__(MainWindow)
        self.MainWindow = MainWindow

    def eventFilter(self, Source, Event):
        if Event.type() == QEvent.Type.MouseButtonPress:
            if Event.button() == Qt.MouseButton.LeftButton:
                WiFiScan_CB(self.MainWindow)
                return True
        return False

def WiFiResponse(MainWindow, Line):
    global CSI_requested

    if Line == "SCAN_BEGIN":

        WiFiNetworks.clear()

        return True

    elif Line.startswith("SCAN_AP|"):

        if WiFiAction != "SCAN":
            return True

        try:
            SSID = bytes.fromhex(Line[8:]).decode("utf-8")

        except ValueError:
            return True

        if SSID and SSID not in WiFiNetworks:

            if not any(Char in SSID for Char in "|\r\n\x00"):

                WiFiNetworks.append(SSID)

        return True

    elif Line == "SCAN_END":

        if WiFiAction != "SCAN":
            return True

        PreviousSSID = MainWindow.WiFi_Select.currentText()

        MainWindow.WiFi_Select.blockSignals(True)

        MainWindow.WiFi_Select.clear()

        MainWindow.WiFi_Select.addItems(WiFiNetworks)

        MainWindow.WiFi_Select.setCurrentIndex(-1)

        MainWindow.WiFi_Select.setEditText(PreviousSSID)

        MainWindow.WiFi_Select.blockSignals(False)

        WiFiFinish(MainWindow)

        if WiFiNetworks:

            MainWindow.WiFi_Select.showPopup()

        else:

            MainWindow.RawData.appendPlainText(
                "No WiFi networks found"
            )

        return True

    elif Line == "SCAN_ERROR":

        WiFiFinish(MainWindow)

    elif Line == "WIFI_CONNECTING":

        UpdateWiFiStatus(MainWindow, "CONNECTING")

    elif Line == "WIFI_CONNECTED":

        UpdateWiFiStatus(MainWindow, "CONNECTED")

        MainWindow.Password_TXT.clear()

        if WiFiAction == "CONNECT":
            WiFiFinish(MainWindow)

    elif Line == "WIFI_DISCONNECTED":

        if WiFiAction != "CONNECT":

            UpdateWiFiStatus(MainWindow, "DISCONNECTED")

    elif Line == "WIFI_DISCONNECT_OK":

        UpdateWiFiStatus(MainWindow, "DISCONNECTED")

        MainWindow.Password_TXT.clear()

        WiFiFinish(MainWindow)

    elif Line == "STATUS_CONNECTED":

        UpdateWiFiStatus(MainWindow, "CONNECTED")

        WiFiFinish(MainWindow)

    elif Line == "STATUS_DISCONNECTED":

        UpdateWiFiStatus(MainWindow, "DISCONNECTED")

        WiFiFinish(MainWindow)

    elif Line == "WIFI_NOT_CONNECTED":

        CSI_requested = False

        UpdateWiFiStatus(MainWindow, "DISCONNECTED")

        WiFiFinish(MainWindow)

    elif Line == "WIFI_FAILED":

        UpdateWiFiStatus(MainWindow, "DISCONNECTED")

        if WiFiAction == "CONNECT":
            WiFiFinish(MainWindow)

    elif Line == "WIFI_STOP_FIRST":

        CSI_requested = True

        WiFiFinish(MainWindow)

    elif Line in (
        "WIFI_CONFIG_ERROR",
        "WIFI_STOP_ERROR",
        "WIFI_PING_ERROR",
        "WIFI_INVALID_INPUT"
    ):

        WiFiFinish(MainWindow)

        WiFiStatus_CB(MainWindow)

    elif Line == "UNKNOWN COMMAND":

        WiFiFinish(MainWindow)

        if WiFiState == "CONNECTING":
            UpdateWiFiStatus(MainWindow, "DISCONNECTED")

    return False



def ReadData_CB(MainWindow):
    global RXbuffer,RecordingActive, CSI_requested

    if not ser.is_open:
        return

    try:
        RXbuffer += ser.read(ser.in_waiting)
    except serial.SerialException as Error:
        ser.close()

        RXbuffer = b""
        CSI_requested = False
        RecordingActive = False

        MainWindow.CSIindicator.setChecked(False)
        UpdateWiFiStatus(MainWindow, "DISCONNECTED")
        WiFiFinish(MainWindow)
        MainWindow.RawData.appendPlainText(str(Error))
        return

    while b"\n" in RXbuffer:
        Line, RXbuffer = RXbuffer.split(b"\n", 1)
        Line = Line.decode("utf-8", errors="replace").strip()

        if WiFiResponse(MainWindow, Line):
            continue
        
        MainWindow.RawData.appendPlainText(Line)

        if Line.upper() == "OK STARTED":

            RecordingPackets.clear()

            ResetMeasurementDisplay(MainWindow)

            RecordingActive = True
            CSI_requested = True

            MainWindow.CSIindicator.setChecked(True)

            UpdateWiFiControls(MainWindow)

        elif Line.upper() == "OK STOPPED":

            RecordingActive = False
            CSI_requested = False

            MainWindow.CSIindicator.setChecked(False)

            UpdateWiFiControls(MainWindow)

        elif RecordingActive and Line.startswith("CSI_DATA,"):
            try:
                Packet = ParseCSIPacket(Line)
            except (ValueError, csv.Error) as Error:
                print(f"Invalid CSI packet: {Error}")
            else:
                RecordingPackets.append(Packet)
                ElapsedMicroseconds = 0
                if DisplaySamples:
                    PreviousTime, PreviousPacket = DisplaySamples[-1]
                    Gap = Packet["Device_Timestamp"] - PreviousPacket["Device_Timestamp"]
                    ElapsedMicroseconds = PreviousTime + Gap % (2**32)

                DisplaySamples.append((ElapsedMicroseconds, Packet))
                MainWindow.RSSIprint.display(Packet["RSSI"])
                MainWindow.SNRprint.display(Packet["SNR"])
                MainWindow.PcktRecv.display(len(DisplaySamples))
                MainWindow.TimerPrint.display(ElapsedMicroseconds // 1_000_000)


def ParseCSIPacket(Line):
    Fields = next(csv.reader([Line], strict=True))
    if len(Fields) != 25:
        raise ValueError("Expected 25 fields")

    Raw = json.loads(Fields[24])
    Length = int(Fields[22])
    FirstWordInvalid = int(Fields[23])
    if(
        not isinstance(Raw, list)
        or Length <= 0
        or Length % 2
        or len(Raw) != Length
        or any(type(Value) is not int for Value in Raw)
        or FirstWordInvalid not in (0, 1)
    ):
        raise ValueError("Invalid CSI payload")
    
    RSSI = int(Fields[3])
    NoiseFloor = int(Fields[14])
    return {
        "Packet_ID": int(Fields[1]),
        "Device_Timestamp": int(Fields[18]),
        "MAC_Address": Fields[2],
        "RSSI": RSSI,
        "Noise_Floor": NoiseFloor,
        "SNR": RSSI - NoiseFloor,
        "Channel": int(Fields[16]),
        "MCS": int(Fields[6]),
        "Bandwidth": int(Fields[7]),
        "Antenna": int(Fields[19]),
        "CSI_Length": Length,
        "First_Word_Invalid": FirstWordInvalid,
        "CSI_Raw": json.dumps(Raw, separators=(",", ":")),
    }