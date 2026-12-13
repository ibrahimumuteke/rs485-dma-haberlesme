"""921,6 kbit/s diferansiyel RS-485 hat davranışını karşılaştırır."""

from pathlib import Path
import math
import random
import struct
import zlib

try:
    import matplotlib.pyplot as plt
    import numpy as np
except ImportError:
    plt = None
    np = None


def make_channel(samples_per_bit: int = 160, bit_count: int = 18):
    bit_period = 1.0 / 921_600.0
    sample_period = bit_period / samples_per_bit
    time_s = np.arange(bit_count * samples_per_bit) * sample_period
    bits = np.array([0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0, 1, 1, 0, 0, 1])
    tx = np.repeat(bits[:bit_count], samples_per_bit).astype(float)
    levels = 2.0 * tx - 1.0
    rng = np.random.default_rng(485)
    unterminated = levels.copy()
    for delay, coefficient in ((18, 0.62), (37, -0.34), (58, 0.18)):
        unterminated[delay:] += coefficient * levels[:-delay]
    pwm_noise = 0.22 * np.sin(2 * np.pi * 7.3e6 * time_s) + 0.08 * rng.normal(size=time_s.size)
    unterminated += pwm_noise
    terminated = levels + 0.035 * np.sin(2 * np.pi * 7.3e6 * time_s)
    terminated += 0.025 * rng.normal(size=time_s.size)
    common_mode = 0.7 * np.sin(2 * np.pi * 1.7e6 * time_s)
    differential_recovered = (terminated + common_mode - common_mode) * 0.98
    return time_s * 1e6, tx, unterminated, differential_recovered, bit_period * 1e6


def main() -> Path:
    output = Path(__file__).resolve().with_name("signal_integrity_comparison.png")
    if plt is None or np is None:
        create_standard_library_plot(output)
        print(f"Grafik yazıldı: {output} (standart kütüphane çizim yedeği)")
        return output
    time_us, tx, unterminated, terminated, bit_us = make_channel()
    figure, axes = plt.subplots(2, 1, figsize=(13, 7.5), sharex=True,
                                constrained_layout=True)
    figure.suptitle("921,6 kbit/s RS-485 hat bütünlüğü: sonlandırma ve EMI etkisi",
                    fontsize=15, fontweight="bold")
    axes[0].plot(time_us, unterminated, color="#d1495b", linewidth=1.0,
                 label="Sonlandırılmamış hat: yansıma + PWM gürültüsü")
    axes[0].axhline(0, color="black", linewidth=0.6)
    axes[0].set_ylabel("Diferansiyel gerilim (normalize)")
    axes[0].set_title("Uyumsuz uç: aşım, çınlama ve gürültü")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(loc="upper right")
    axes[1].plot(time_us, terminated, color="#00798c", linewidth=1.0,
                 label="120 Ω eşleşmiş RS-485, ortak mod bastırılmış")
    axes[1].step(time_us, tx * 1.25 - 0.62, where="post", color="#666666",
                 alpha=0.55, linewidth=0.8, label="Gönderilen bit dizisi")
    axes[1].axhline(0, color="black", linewidth=0.6)
    axes[1].set_ylabel("Diferansiyel gerilim (normalize)")
    axes[1].set_xlabel("Zaman (µs)")
    axes[1].set_title("120 Ω sonlandırma ve diferansiyel alım ile kararlı göz")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(loc="upper right")
    axes[1].set_xlim(0, min(time_us[-1], 12 * bit_us))
    figure.savefig(output, dpi=300)
    plt.close(figure)
    print(f"Grafik yazıldı: {output}")
    return output


def create_standard_library_plot(output: Path) -> None:
    """NumPy/Matplotlib bulunmadığında osiloskop grafiği PNG olarak çizer."""
    width, height = 1600, 900
    pixels = bytearray([250, 251, 253] * width * height)

    def set_pixel(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            index = (y * width + x) * 3
            pixels[index:index + 3] = bytes(color)

    def draw_line(x0: int, y0: int, x1: int, y1: int,
                  color: tuple[int, int, int], thickness: int = 1) -> None:
        dx, sx = abs(x1 - x0), 1 if x0 < x1 else -1
        dy, sy = -abs(y1 - y0), 1 if y0 < y1 else -1
        error = dx + dy
        while True:
            for oy in range(-thickness // 2, thickness // 2 + 1):
                for ox in range(-thickness // 2, thickness // 2 + 1):
                    set_pixel(x0 + ox, y0 + oy, color)
            if x0 == x1 and y0 == y1:
                break
            twice = 2 * error
            if twice >= dy:
                error += dy
                x0 += sx
            if twice <= dx:
                error += dx
                y0 += sy

    left, right = 95, 1550
    top_panels = ((100, 410), (490, 800))
    panel_colors = ((208, 73, 91), (0, 121, 140))
    rng = random.Random(485)
    samples_per_bit, bit_count = 160, 18
    bits = (0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0, 1, 1, 0, 0, 1)
    levels = [2.0 * bit - 1.0 for bit in bits for _ in range(samples_per_bit)]
    unterminated = levels[:]
    for delay, coefficient in ((18, 0.62), (37, -0.34), (58, 0.18)):
        for index in range(delay, len(levels)):
            unterminated[index] += coefficient * levels[index - delay]
    terminated = []
    for index, level in enumerate(levels):
        time_s = index / (samples_per_bit * 921600.0)
        pwm = 0.22 * math.sin(2 * math.pi * 7.3e6 * time_s) + 0.08 * rng.gauss(0, 1)
        unterminated[index] += pwm
        terminated.append(level + 0.035 * math.sin(2 * math.pi * 7.3e6 * time_s)
                          + 0.025 * rng.gauss(0, 1))
    for panel_index, (top, bottom) in enumerate(top_panels):
        for step in range(13):
            x = left + (right - left) * step // 12
            draw_line(x, top, x, bottom, (224, 229, 235))
        for step in range(7):
            y = top + (bottom - top) * step // 6
            draw_line(left, y, right, y, (224, 229, 235))
        draw_line(left, top, left, bottom, (55, 65, 81), 2)
        draw_line(left, bottom, right, bottom, (55, 65, 81), 2)
        signal = unterminated if panel_index == 0 else terminated
        color = panel_colors[panel_index]
        x_prev = left
        y_prev = (top + bottom) // 2 - int(signal[0] * (bottom - top) * 0.34)
        for index in range(1, len(signal)):
            x = left + (right - left) * index // (len(signal) - 1)
            y = (top + bottom) // 2 - int(signal[index] * (bottom - top) * 0.34)
            draw_line(x_prev, y_prev, x, y, color, 2 if panel_index == 1 else 1)
            x_prev, y_prev = x, y

    raw = bytearray()
    stride = width * 3
    for row in range(height):
        raw.append(0)
        raw.extend(pixels[row * stride:(row + 1) * stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        content = tag + data
        return struct.pack(">I", len(data)) + content + struct.pack(">I", zlib.crc32(content) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">2I5B", width, height, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 7)) + chunk(b"IEND", b""))
    output.write_bytes(png)


if __name__ == "__main__":
    main()
