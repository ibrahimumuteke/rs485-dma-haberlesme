"""Deterministik, gürültü enjekte edilen RS-485 paket stres simülatörü."""

from __future__ import annotations

import random
import struct
from comm_master import (CMD_BMS_TELEMETRY_REPORT, CMD_SET_PAN_TILT_TARGET,
                         PacketParser, encode_packet, pack_bms_telemetry)


def noisy_channel(frame: bytes, rng: random.Random) -> tuple[bytes, bool]:
    """Bayt düşürme, bit bozulması ve ani EMI baytları uygular."""
    output = bytearray()
    damaged = False
    for value in frame:
        if rng.random() < 0.0015:
            damaged = True
            continue
        if rng.random() < 0.003:
            value ^= 1 << rng.randrange(8)
            damaged = True
        output.append(value)
        if rng.random() < 0.0008:
            output.insert(len(output) - 1, rng.randrange(256))
            damaged = True
    if rng.random() < 0.001:
        output.extend(bytes(rng.randrange(256) for _ in range(rng.randint(1, 4))))
        damaged = True
    return bytes(output), damaged


def run_simulation(packet_count: int = 10_000, seed: int = 485) -> dict[str, float | int]:
    rng = random.Random(seed)
    parser = PacketParser()
    transmitted_packets: set[tuple[int, bytes]] = set()
    wire_bytes = 0
    clean_frame_bytes = 0
    detected_corrupt = 0
    corrupted = 0
    accepted_corrupt = 0
    accepted_clean = 0
    false_accepts = 0
    for index in range(packet_count):
        if index % 2 == 0:
            payload = struct.pack("<fff", rng.uniform(-180, 180),
                                  rng.uniform(-90, 90), rng.uniform(1, 120))
            command = CMD_SET_PAN_TILT_TARGET
        else:
            payload = pack_bms_telemetry(rng.randint(3000, 4200), rng.randint(3000, 4200),
                                         rng.randint(-30000, 30000), rng.randint(0, 100),
                                         rng.randrange(256))
            command = CMD_BMS_TELEMETRY_REPORT
        frame = encode_packet(command, payload)
        transmitted_packets.add((command, payload))
        received, damaged = noisy_channel(frame, rng)
        wire_bytes += len(received)
        corrupted += int(damaged)
        accepted = []
        for byte in received:
            packet = parser.feed(byte)
            if packet is not None:
                accepted.append(packet)
        expected = (command, payload)
        accepted_expected = any((packet.command_id, packet.payload) == expected
                                for packet in accepted)
        detected = damaged and not accepted_expected
        detected_corrupt += int(detected)
        accepted_corrupt += int(damaged and accepted_expected)
        accepted_clean += int((not damaged) and accepted_expected)
        clean_frame_bytes += len(frame) if (not damaged and accepted_expected) else 0
        false_accepts += sum((packet.command_id, packet.payload) not in transmitted_packets
                             for packet in accepted)
    return {
        "frames_sent": packet_count,
        "corrupted_frames": corrupted,
        "corruptions_detected": detected_corrupt,
        "false_accepts": false_accepts,
        "false_accept_percent": round(false_accepts / max(1, packet_count) * 100, 4),
        "clean_frames_accepted": accepted_clean,
        "corruption_detection_percent": round(
            detected_corrupt / max(1, corrupted) * 100, 2),
        "line_efficiency_percent": round(clean_frame_bytes / max(1, wire_bytes) * 100, 2),
        "crc_errors": parser.crc_errors,
        "framing_errors": parser.framing_errors,
    }


if __name__ == "__main__":
    results = run_simulation()
    print("RS-485 gürültü stres simülasyonu")
    for key, value in results.items():
        print(f"{key}: {value}")
