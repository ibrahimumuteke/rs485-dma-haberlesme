"""RS-485 üzerinde kullanılan ikili protokol için ana bilgisayar sürücüsü."""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from typing import Callable, Optional

try:
    import serial
except ImportError:  # Test ve simülatör, pyserial kurulu olmadan da kullanılabilir.
    serial = None

SOF = b"\xAA\x55"
MAX_PAYLOAD = 64
CMD_SET_PAN_TILT_TARGET = 0x10
CMD_BMS_TELEMETRY_REPORT = 0x20
CMD_HEARTBEAT = 0x30


def crc16_ccitt(data: bytes, initial: int = 0xFFFF) -> int:
    """CRC-16-CCITT (polinom 0x1021, başlangıç 0xFFFF) hesaplar."""
    crc = initial
    for value in data:
        crc ^= value << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def encode_packet(command_id: int, payload: bytes = b"") -> bytes:
    """Komut, uzunluk ve yükü CRC korumalı tel çerçevesine dönüştürür."""
    if not 0 <= command_id <= 0xFF:
        raise ValueError("Komut kimliği bir bayt olmalıdır")
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("Yük en fazla 64 bayt olabilir")
    body = bytes((command_id, len(payload))) + payload
    return SOF + body + struct.pack("<H", crc16_ccitt(body))


@dataclass(frozen=True)
class Packet:
    command_id: int
    payload: bytes


class PacketParser:
    """Bayt bayt çalışan, bozuk çerçevelerden yeniden eşzamanlanan ayrıştırıcı."""

    WAIT_SOF1, WAIT_SOF2, CMD, LENGTH, PAYLOAD, CRC = range(6)
    COMMAND_LENGTHS = {
        CMD_SET_PAN_TILT_TARGET: 12,
        CMD_BMS_TELEMETRY_REPORT: 8,
        CMD_HEARTBEAT: 5,
    }

    def __init__(self) -> None:
        self.reset()
        self.valid_packets = 0
        self.crc_errors = 0
        self.framing_errors = 0

    def reset(self) -> None:
        self.state = self.WAIT_SOF1
        self.command_id = 0
        self.length = 0
        self.payload = bytearray()
        self.body = bytearray()
        self.crc_low = 0
        self.crc_count = 0

    def feed(self, value: int) -> Optional[Packet]:
        value &= 0xFF
        if self.state == self.WAIT_SOF1:
            if value == 0xAA:
                self.state = self.WAIT_SOF2
        elif self.state == self.WAIT_SOF2:
            if value == 0x55:
                self.state = self.CMD
                self.body.clear()
            elif value != 0xAA:
                self.state = self.WAIT_SOF1
        elif self.state == self.CMD:
            self.command_id = value
            self.body.append(value)
            self.state = self.LENGTH
        elif self.state == self.LENGTH:
            self.length = value
            self.body.append(value)
            expected_length = self.COMMAND_LENGTHS.get(self.command_id)
            if value > MAX_PAYLOAD or expected_length is None or value != expected_length:
                self.framing_errors += 1
                self.reset()
                if value == 0xAA:
                    self.state = self.WAIT_SOF2
            else:
                self.payload.clear()
                self.state = self.CRC if value == 0 else self.PAYLOAD
        elif self.state == self.PAYLOAD:
            self.payload.append(value)
            self.body.append(value)
            if len(self.payload) == self.length:
                self.state = self.CRC
        elif self.state == self.CRC:
            if self.crc_count == 0:
                self.crc_low = value
                self.crc_count = 1
                return None
            received = self.crc_low | (value << 8)
            expected = crc16_ccitt(self.body)
            if received == expected:
                packet = Packet(self.command_id, bytes(self.payload))
                self.valid_packets += 1
                self.reset()
                return packet
            self.crc_errors += 1
            self.reset()
            if value == 0xAA:
                self.state = self.WAIT_SOF2
        return None


class Rs485Master:
    """PySerial tabanlı sürücü; seri port açılışı donanım bağlantısı gerektirir."""

    def __init__(self, port: str, baudrate: int = 921600, timeout: float = 0.05) -> None:
        if serial is None:
            raise RuntimeError("Seri port için pyserial kurun: pip install pyserial")
        self.port = serial.Serial(port, baudrate=baudrate, timeout=timeout,
                                  write_timeout=timeout)
        self.parser = PacketParser()

    def close(self) -> None:
        self.port.close()

    def send_packet(self, command_id: int, payload: bytes = b"") -> None:
        self.port.write(encode_packet(command_id, payload))

    def set_pan_tilt_target(self, pan_deg: float, tilt_deg: float, max_vel: float) -> None:
        self.send_packet(CMD_SET_PAN_TILT_TARGET,
                         struct.pack("<fff", pan_deg, tilt_deg, max_vel))

    def send_heartbeat(self, uptime_ms: int, system_state: int = 1) -> None:
        self.send_packet(CMD_HEARTBEAT, struct.pack("<IB", uptime_ms, system_state))

    def read_packets(self, callback: Optional[Callable[[Packet], None]] = None) -> list[Packet]:
        packets: list[Packet] = []
        for value in self.port.read(max(1, self.port.in_waiting)):
            packet = self.parser.feed(value)
            if packet is not None:
                packets.append(packet)
                if callback is not None:
                    callback(packet)
        return packets

    def wait_for_packet(self, command_id: int, timeout: float = 1.0) -> Optional[Packet]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for packet in self.read_packets():
                if packet.command_id == command_id:
                    return packet
        return None


def pack_bms_telemetry(cell1_mv: int, cell2_mv: int, current_ma: int,
                       soc_percent: int, status_flags: int) -> bytes:
    return struct.pack("<HHhBB", cell1_mv, cell2_mv, current_ma,
                       soc_percent, status_flags)
