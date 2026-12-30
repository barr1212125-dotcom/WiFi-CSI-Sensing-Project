import json
import numpy as np
import pyqtgraph as pg
from bisect import bisect_left
from time import monotonic
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QStackedLayout

from Communication import DisplaySamples

def CalculateFFT(Times, Amplitudes, Live):
    T = np.rint(np.asarray(Times) * 1_000_000).astype(np.int64)
    A = np.asarray(Amplitudes, dtype=float)

    Valid = np.isfinite(A)

    T, Indices = np.unique(T[Valid], return_index=True)
    A = A[Valid][Indices]

    if len(T) < 2:
        return None

    N = int((T[-1] - T[0]) // 100_000) + 1
    if Live:
        N = min(N, 100)

    if N < 50:
        return None
    
    Grid = T[-1] - np.arange(N - 1, -1 , -1) * 100_000
    X = np.interp(Grid, T ,A)
    Window = np.hanning(N)
    X -= np.average(X, weights=Window)
    Frequency = np.fft.rfftfreq(N, d=0.1)

    Magnitude = np.abs(np.fft.rfft(X * Window)) / Window.sum()
    Magnitude[1:(N+1) // 2] *= 2
    MagnitudeDB = 20 * np.log10(np.maximum(Magnitude, 1e-6))

    return Frequency[1:], Magnitude[1:], MagnitudeDB[1:]

def SetupGraph(GraphWindow):
    GraphWindow.CSIPair_Slider.setRange(0, 63)
    
    def UpdatePairLabel(Value):
        GraphWindow.CSIPair_Label.setText(f"CSI Pair #{Value}")

    GraphWindow.CSIPair_Slider.valueChanged.connect(UpdatePairLabel)
    UpdatePairLabel(GraphWindow.CSIPair_Slider.value())

    Pages = QStackedLayout(GraphWindow.PlotHost)
    SignalPage = pg.GraphicsLayoutWidget()
    Pages.addWidget(SignalPage)
    RSSIPlot = SignalPage.addPlot(row=0, col=0)
    SNRPlot = SignalPage.addPlot(row=1, col=0)
    RSSIPlot.setLabel("left", "RSSI", units="[dBm]")
    SNRPlot.setLabel("left", "SNR", units="[dB]")
    SNRPlot.setLabel("bottom", "Time", units="[s]")
    SNRPlot.setXLink(RSSIPlot)
    RSSICurve = RSSIPlot.plot(pen=pg.mkPen("c", width=2), antialias=True)
    SNRCurve = SNRPlot.plot(pen=pg.mkPen("y", width=2), antialias=True)

    for Plot in (RSSIPlot, SNRPlot):
        Plot.getAxis("left").setWidth(85)

    CSIPage = pg.GraphicsLayoutWidget()
    Pages.addWidget(CSIPage)

    AmplitudePlot = CSIPage.addPlot(row=0, col=0)
    PhasePlot = CSIPage.addPlot(row=1, col=0)

    AmplitudePlot.setLabel("left", "Amplitude", units="[a.u.]")
    PhasePlot.setLabel("left", "Phase", units="[rad]")
    PhasePlot.setLabel("bottom", "Time", units="[s]")

    PhasePlot.setXLink(AmplitudePlot)

    PhasePlot.setYRange(-np.pi, np.pi, padding=0)
    PhasePlot.getAxis("left").setTicks([[
                     (-np.pi, "-π"),
                     (-np.pi / 2, "-π/2"),
                     (0, "0"),
                     (np.pi / 2, "π/2"),
                     (np.pi, "π")
                    ]])
    

    AmplitudeCurve = AmplitudePlot.plot(pen=pg.mkPen("c", width=2), antialias=True, connect="finite")
    PhaseCurve = PhasePlot.plot(pen=pg.mkPen("y", width=2), antialias=True, connect="finite")

    for Plot in (AmplitudePlot, PhasePlot):
        Plot.getAxis("left").setWidth(85)
        Plot.showGrid(x=True, y=True, alpha=0.3)

    FFTPage = pg.GraphicsLayoutWidget()
    Pages.addWidget(FFTPage)

    FFTLinearPlot = FFTPage.addPlot(row=0, col=0)
    FFTLogPlot = FFTPage.addPlot(row=1, col=0)

    FFTLinearPlot.setLabel("left", "Magnitude [a.u.]")
    FFTLogPlot.setLabel("left", "Magnitude [dB]")
    FFTLogPlot.setLabel("bottom", "Frequency [Hz]")

    FFTLogPlot.setXLink(FFTLinearPlot)

    FFTLinearCurve = FFTLinearPlot.plot(pen=pg.mkPen("c", width=2),antialias=True)
    FFTLogCurve = FFTLogPlot.plot(pen=pg.mkPen("y", width=2),antialias=True)
    for Plot in (FFTLinearPlot, FFTLogPlot):
        Plot.getAxis("left").setWidth(85)
        Plot.showGrid(x=True, y=True, alpha=0.3)
        Plot.setLimits(xMin=0, xMax=5)

    FFTLinearPlot.setXRange(0, 5, padding=0)
    LastFFTUpdate = 0.0

    PreviousState = None

    def Refresh():
        nonlocal PreviousState, LastFFTUpdate

        if not GraphWindow.isVisible():
            return

        PageIndex = GraphWindow.GraphType.currentIndex()
        GraphWindow.CSIPair_Slider.setVisible(PageIndex != 0)
        GraphWindow.CSIPair_Label.setVisible(PageIndex != 0)
        Live = GraphWindow.Live_Plot.currentIndex() == 0
        Pair = GraphWindow.CSIPair_Slider.value()

        LastSample = DisplaySamples[-1] if DisplaySamples else None
        State = (PageIndex, Live, Pair, len(DisplaySamples), LastSample)
        if State == PreviousState:
            return

        Pages.setCurrentIndex(PageIndex)
        if PageIndex == 2:
            Now = monotonic()

            SameView = (PreviousState is not None and State[:3] == PreviousState[:3])
            if(SameView and LastSample is not None and Now - LastFFTUpdate < 1.0):
                return
            LastFFTUpdate = Now

        LastTime = LastSample[0] / 1_000_000 if LastSample else 0
        if Live:
            Left, Right = max(0, LastTime - 10), max(10, LastTime)
            Start = bisect_left(
                DisplaySamples, Left * 1_000_000, key=lambda Sample: Sample[0]
            )
            Samples = DisplaySamples[Start:]
        else:
            Left, Right = 0, max(1, LastTime) if LastSample else 10
            Samples = DisplaySamples

        Times = [Time / 1_000_000 for Time, Packet in Samples]

        if PageIndex == 0:
            RSSICurve.setData(Times, [Packet["RSSI"] for Time, Packet in Samples])
            SNRCurve.setData(Times, [Packet["SNR"] for Time, Packet in Samples])
            RSSIPlot.setXRange(Left, Right, padding=0)
        
        elif PageIndex in (1,2):
            Amplitudes = []
            Phases = []
            for Time, Packet in Samples:
                Raw = json.loads(Packet["CSI_Raw"])

                if len(Raw) < 2 * Pair + 2 or (Packet["First_Word_Invalid"] and Pair < 2):
                    Amplitudes.append(np.nan)
                    Phases.append(np.nan)
                    continue

                Q = Raw[2 * Pair]
                I = Raw[2 * Pair + 1]

                Amplitude = np.hypot(I, Q)
                Phase = np.arctan2(Q, I)

                if Amplitude == 0:
                    Phase = np.nan

                Amplitudes.append(Amplitude)
                Phases.append(Phase)
 
            if PageIndex == 2:
                Spectrum = CalculateFFT(Times, Amplitudes, Live)
                if Spectrum is None:
                    FFTLinearCurve.clear()
                    FFTLogCurve.clear()

                else:
                    Frequency, Magnitude, MagnitudeDB = Spectrum
                    FFTLinearCurve.setData(Frequency, Magnitude)
                    FFTLogCurve.setData(Frequency, MagnitudeDB)

                PreviousState = State
                return
            
            AmplitudeCurve.setData(Times, Amplitudes)    
            PhaseCurve.setData(Times, Phases)

            AmplitudePlot.setXRange(Left, Right, padding=0)

        PreviousState = State

    GraphTimer = QTimer(GraphWindow)
    GraphTimer.timeout.connect(Refresh)
    GraphTimer.start(150)