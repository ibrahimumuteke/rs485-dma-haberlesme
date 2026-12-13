"""Protokol ve akış ayrıştırıcısı için otomatik birim testleri."""

import struct
import unittest

from comm_master import (CMD_HEARTBEAT, CMD_SET_PAN_TILT_TARGET, PacketParser,
                         crc16_ccitt, encode_packet)


class ProtocolTests(unittest.TestCase):
    def test_crc_known_check_value(self):
        self.assertEqual(crc16_ccitt(b"123456789"), 0x29B1)

    def test_crc_empty_and_single_byte_boundaries(self):
        self.assertEqual(crc16_ccitt(b""), 0xFFFF)
        self.assertEqual(crc16_ccitt(b"\x00"), 0xE1F0)

    def test_packet_encoding_and_float_payload(self):
        payload = struct.pack("<fff", 12.5, -3.0, 40.0)
        frame = encode_packet(CMD_SET_PAN_TILT_TARGET, payload)
        self.assertEqual(frame[:4], b"\xAA\x55\x10\x0C")
        parser = PacketParser()
        packets = [packet for byte in frame if (packet := parser.feed(byte)) is not None]
        self.assertEqual(len(packets), 1)
        self.assertEqual(packets[0].payload, payload)

    def test_bad_crc_is_rejected_and_next_frame_recovers(self):
        bad = bytearray(encode_packet(CMD_HEARTBEAT, struct.pack("<IB", 100, 1)))
        bad[-1] ^= 0x80
        good = encode_packet(CMD_HEARTBEAT, struct.pack("<IB", 101, 1))
        parser = PacketParser()
        packets = []
        for byte in bad + good:
            packet = parser.feed(byte)
            if packet:
                packets.append(packet)
        self.assertEqual(len(packets), 1)
        self.assertEqual(packets[0].payload, struct.pack("<IB", 101, 1))
        self.assertEqual(parser.crc_errors, 1)

    def test_malformed_header_resynchronizes(self):
        malformed = b"\xAA\x55\x99\xFF\xAA\x00noise"
        good = encode_packet(CMD_HEARTBEAT, struct.pack("<IB", 42, 2))
        parser = PacketParser()
        packets = []
        for byte in malformed + good:
            packet = parser.feed(byte)
            if packet:
                packets.append(packet)
        self.assertEqual(len(packets), 1)
        self.assertEqual(packets[0].command_id, CMD_HEARTBEAT)
        self.assertGreaterEqual(parser.framing_errors, 1)


if __name__ == "__main__":
    unittest.main()
