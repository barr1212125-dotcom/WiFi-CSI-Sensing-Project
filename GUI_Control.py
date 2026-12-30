from Communication import ResetMeasurementDisplay


def ResetData_CB(MainWindow):
   ResetMeasurementDisplay(MainWindow)
   MainWindow.RawData.clear()
