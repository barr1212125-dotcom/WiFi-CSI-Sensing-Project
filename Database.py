import sqlite3

def CreateDatabase(DatabasePath, Metadata, Packets=()):
    with open(DatabasePath, "xb"):
        pass

    DB = sqlite3.connect(DatabasePath)
    
    try:
        DB.execute("""CREATE TABLE Experiment_Metadata (Parameter TEXT PRIMARY KEY, Value)""")
        DB.executemany("""INSERT INTO Experiment_Metadata (Parameter, Value) VALUES (?, ?)""", Metadata.items())

        DB.execute("""CREATE TABLE CSI_Packets (
            Raw_ID INTEGER PRIMARY KEY,
            Packet_ID INTEGER,
            Device_Timestamp INTEGER,
            MAC_Address TEXT,
            RSSI INTEGER,
            Noise_Floor INTEGER,
            SNR INTEGER,
            Channel INTEGER,
            MCS INTEGER,
            Bandwidth INTEGER,
            Antenna INTEGER,
            CSI_Length INTEGER,
            First_Word_Invalid INTEGER,
            CSI_Raw TEXT
        )""")
        DB.executemany("""
            INSERT INTO CSI_Packets (
                Packet_ID, Device_Timestamp, MAC_Address,
                RSSI, Noise_Floor, SNR, Channel, MCS, Bandwidth,
                Antenna, CSI_Length, First_Word_Invalid, CSI_Raw
            ) VALUES (
                :Packet_ID, :Device_Timestamp, :MAC_Address,
                :RSSI, :Noise_Floor, :SNR, :Channel, :MCS, :Bandwidth,
                :Antenna, :CSI_Length, :First_Word_Invalid, :CSI_Raw
            )""", Packets)

        DB.commit()

    finally:
        DB.close()