#! /usr/bin/env python3
"""
This is a simple program with the purpose of generating a IQ sample file containing a PAL signal.
Dokumentation of the PAL signal:
https://en.wikipedia.org/wiki/PAL
http://www.retroleum.co.uk/electronics-articles/pal-tv-timing-and-voltages/
http://trznadel.info/kuba/avr/index2.php
http://www.ni.com/white-paper/4750/de/
http://stjarnhimlen.se/tv/tv.html
https://en.wikipedia.org/wiki/576i
http://www.batsocks.co.uk/readme/video_timing.htm
"""

from PIL import Image
import struct
import sys
from math import pi, sqrt, sin, cos
import numpy as np

### timing relevant values
SUBC_FREQ = 4.43361875e6        # subcarrier frquency
SAMP_RATE = 13.5e6              # sample rate
TIME_PS = 1/SAMP_RATE           # time per sample
TIME_FP = 1.65e-6               # front porch time
TIME_VIDEO = 51.95e-6           # video time
TIME_BP = 5.7e-6                # back porch time
TIME_LINE = TIME_FP + TIME_VIDEO + TIME_BP
TIME_H_SYNC = 4.7e-6
TIME_S_SYNC = 2.35e-6           # short sync pulse
TIME_L_SYNC = 4.7e-6            # long sync pulse

### chroma burst relevant valuesh
BURST_CYCLES = 10
BURST_TIME = BURST_CYCLES/SUBC_FREQ
BURST_DELAY = 0.9e-6
BURST_AMP = 4/14
# lines
NUMBER_LINES = 625
VISIB_LINES = 576
VISIB_PIXELS = 702
TIME_PIXEL = TIME_VIDEO/VISIB_PIXELS
### signal levels
LEVEL_SYNC = 0.0
LEVEL_BLANK = 0.285
LEVEL_BLACK = 0.339
LEVEL_WHITE = 1.0
### luminance RGB composition
Y_ARR = [ 0.299,  0.587,  0.114]
U_ARR = [-0.147, -0.289,  0.436]
V_ARR = [ 0.615, -0.515, -0.100]



class PalSignalGenerator:
    """Generate PAL-B/G-style composite-colour baseband frames.

    The active picture is random RGB content.  It is converted to YUV and
    quadrature-modulated onto the PAL subcarrier with line-by-line V phase
    alternation.  Horizontal sync, blanking, and colour burst are included.
    """

    FPS_I = 25
    SAMP_RATE = 13.5e6
    FRAME_SAMPLES = 540_000
    SAMPLES_PER_LINE = 864
    FRAME_LINES = 625
    HALF_LINE_SAMPLES = SAMPLES_PER_LINE // 2
    VISIBLE_LINES = 576
    H_SYNC_SAMPLES = 63
    BACK_PORCH_SAMPLES = 77
    ACTIVE_SAMPLES = 702
    FRONT_PORCH_SAMPLES = 22
    ACTIVE_START = H_SYNC_SAMPLES + BACK_PORCH_SAMPLES
    BURST_START = H_SYNC_SAMPLES + 12
    BURST_SAMPLES = 30
    BURST_AMPLITUDE = 0.20
    EQUALIZATION_PULSE_SAMPLES = 32  # 2.35 us at 13.5 MHz
    BROAD_SYNC_SAMPLES = 369  # 27.3 us at 13.5 MHz
    EQUALIZATION_PULSES_PER_SEQUENCE = 5
    BROAD_SYNC_PULSES = 5
    FIELD_SYNC_HALF_LINES = (
        2 * EQUALIZATION_PULSES_PER_SEQUENCE + BROAD_SYNC_PULSES
    )

    def __init__(self, seed=None):
        self.complete_lum_arr = []
        self.complete_chrom_arr = []
        self.lum_arr = []
        self.chrom_arr = []
        self.include_chroma=False
        self.rng = np.random.default_rng(seed)
        self.frame_index = 0

    def generate_composite_frame(self, include_chroma=True):
        """Return one 625-line, 40 ms PAL composite baseband frame."""
        lines = np.full((self.FRAME_LINES, self.SAMPLES_PER_LINE), LEVEL_BLANK, dtype=np.float32)
        lines[:, :self.H_SYNC_SAMPLES] = LEVEL_SYNC

        # Two 288-line active fields, separated by vertical blanking.
        visible_lines = np.concatenate((np.arange(24, 312), np.arange(336, 624)))
        rgb = self.rng.random((self.VISIBLE_LINES, self.ACTIVE_SAMPLES, 3), dtype=np.float32)
        y = rgb @ np.asarray(Y_ARR, dtype=np.float32)
        active = LEVEL_BLACK + y * (LEVEL_WHITE - LEVEL_BLACK)

        sample_offsets = np.arange(self.ACTIVE_SAMPLES)
        absolute_indices = (
            (self.frame_index * self.FRAME_SAMPLES)
            + visible_lines[:, None] * self.SAMPLES_PER_LINE
            + self.ACTIVE_START
            + sample_offsets[None, :]
        )
        phase = 2.0 * np.pi * SUBC_FREQ * absolute_indices / self.SAMP_RATE
        if include_chroma:
            u = rgb @ np.asarray(U_ARR, dtype=np.float32)
            v = rgb @ np.asarray(V_ARR, dtype=np.float32)
            # PAL reverses the V axis on alternate lines.
            v *= np.where((visible_lines % 2)[:, None] == 0, 1.0, -1.0)
            active += 0.35 * (u * np.sin(phase) + v * np.cos(phase))

        lines[visible_lines, self.ACTIVE_START:self.ACTIVE_START + self.ACTIVE_SAMPLES] = np.clip(
            active, LEVEL_SYNC, LEVEL_WHITE
        )

        if include_chroma:
            burst_offsets = np.arange(self.BURST_SAMPLES)
            burst_indices = (
                self.frame_index * self.FRAME_SAMPLES
                + np.arange(self.FRAME_LINES)[:, None] * self.SAMPLES_PER_LINE
                + self.BURST_START
                + burst_offsets[None, :]
            )
            burst_phase = 2.0 * np.pi * SUBC_FREQ * burst_indices / self.SAMP_RATE
            burst_sign = np.where((np.arange(self.FRAME_LINES) % 2)[:, None] == 0, 1.0, -1.0)
            lines[:, self.BURST_START:self.BURST_START + self.BURST_SAMPLES] = (
                LEVEL_BLANK + self.BURST_AMPLITUDE * burst_sign * np.sin(burst_phase)
            )

        frame = lines.reshape(-1)
        self._write_field_sync(frame, 0)
        # The second field starts half a line later, providing 2:1 interlace.
        self._write_field_sync(frame, self.FRAME_SAMPLES // 2)

        self.frame_index += 1
        return frame

    def _write_field_sync(self, frame, field_start):
        """Write PAL equalization and serrated broad-sync pulses for one field.

        A field begins with 2.5 H of pre-equalizing pulses, 2.5 H of broad
        sync pulses, and 2.5 H of post-equalizing pulses.  The caller places
        the second sequence at 312.5 H to retain the required half-line offset.
        """
        for half_line in range(self.FIELD_SYNC_HALF_LINES):
            start = field_start + half_line * self.HALF_LINE_SAMPLES
            end = start + self.HALF_LINE_SAMPLES
            frame[start:end] = LEVEL_BLANK
            width = (
                self.BROAD_SYNC_SAMPLES
                if self.EQUALIZATION_PULSES_PER_SEQUENCE <= half_line
                < self.EQUALIZATION_PULSES_PER_SEQUENCE + self.BROAD_SYNC_PULSES
                else self.EQUALIZATION_PULSE_SAMPLES
            )
            frame[start:start + width] = LEVEL_SYNC
    def t2n(self, time):
        return int(round(time*SAMP_RATE))

    def m2a(self, matrix):
        return [item for sublist in matrix for item in sublist]

    def write_front_porch(self):
        # global lum_arr, chrom_arr
        self.lum_arr += [[LEVEL_BLANK, 0]] * self.t2n(TIME_FP)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n(TIME_FP)

    def write_back_porch(self, even):
        # global lum_arr, chrom_arr
        self.lum_arr += [[LEVEL_BLANK, 0]] * self.t2n(BURST_DELAY)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n(BURST_DELAY)
        self.lum_arr += [[LEVEL_BLANK, 0]] * self.t2n(BURST_TIME)
        if self.include_chroma:
            self.chrom_arr += [[-sqrt(1/2)*BURST_AMP, (1 if even else -1)*sqrt(1/2)*BURST_AMP]] * self.t2n(BURST_TIME)
        self.lum_arr += [[LEVEL_BLANK, 0]] * self.t2n(TIME_BP-BURST_DELAY)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n(TIME_BP-BURST_DELAY)

    def write_horiz_sync(self):
        # global lum_arr, chrom_arr
        self.lum_arr += [[LEVEL_SYNC, 0]] * self.t2n(TIME_H_SYNC)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n(TIME_H_SYNC)

    def get_short_sync(self):
        # global lum_arr, chrom_arr
        ret=[]
        ret += [[LEVEL_SYNC, 0]] * self.t2n(TIME_S_SYNC)
        # if self.include_chroma:
        #     self.chrom_arr += [[0, 0]] * self.t2n(TIME_S_SYNC)
        ret += [[LEVEL_BLANK, 0]] * self.t2n((TIME_LINE/2)-TIME_S_SYNC)
        # if self.include_chroma:
        #     self.chrom_arr += [[0, 0]] * self.t2n((TIME_LINE/2)-TIME_S_SYNC)
    def write_short_sync(self):
        # global lum_arr, chrom_arr
        self.lum_arr += [[LEVEL_SYNC, 0]] * self.t2n(TIME_S_SYNC)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n(TIME_S_SYNC)
        self.lum_arr += [[LEVEL_BLANK, 0]] * self.t2n((TIME_LINE/2)-TIME_S_SYNC)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n((TIME_LINE/2)-TIME_S_SYNC)

    def get_long_sync(self):
        # global lum_arr, chrom_arr
        ret=[]
        ret += [[LEVEL_SYNC, 0]] * self.t2n((TIME_LINE / 2) - TIME_L_SYNC)
        # if self.include_chroma:
        #     self.chrom_arr += [[0, 0]] * self.t2n((TIME_LINE / 2) - TIME_L_SYNC)
        ret += [[LEVEL_BLANK, 0]] * self.t2n(TIME_L_SYNC)
        # if self.include_chroma:
        #     self.chrom_arr += [[0, 0]] * self.t2n(TIME_L_SYNC)
        return ret
    
    def write_long_sync(self):
        # global lum_arr, chrom_arr
        self.lum_arr += [[LEVEL_SYNC, 0]] * self.t2n((TIME_LINE / 2) - TIME_L_SYNC)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n((TIME_LINE / 2) - TIME_L_SYNC)
        self.lum_arr += [[LEVEL_BLANK, 0]] * self.t2n(TIME_L_SYNC)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n(TIME_L_SYNC)

    def write_blank_line(self, even):
        # global lum_arr, chrom_arr
        self.write_horiz_sync()
        self.write_back_porch(even)
        self.lum_arr += [[LEVEL_BLACK, 0]] * VISIB_PIXELS * self.t2n(TIME_PIXEL)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * VISIB_PIXELS * self.t2n(TIME_PIXEL)
        self.write_front_porch()

    def write_pixel(self, rgb_arr, even):
        # global lum_arr, chrom_arr
        rgb_arr = [val/255 for val in rgb_arr]
        Y = sum([a*b for (a,b) in zip(rgb_arr,Y_ARR) ])
        self.lum_arr += [[LEVEL_BLACK + Y * (LEVEL_WHITE - LEVEL_BLACK), 0]] * self.t2n(TIME_PIXEL)
        if self.include_chroma:
            U = sum([a*b for (a,b) in zip(rgb_arr,U_ARR) ])
            V = sum([a*b for (a,b) in zip(rgb_arr,V_ARR) ])
            self.chrom_arr += [[U, (1 if even else -1)*V]] * self.t2n(TIME_PIXEL)

    def write_video(self, im, line_num, even):
        for x in range(VISIB_PIXELS):
            pixel = im[int(round(x / VISIB_PIXELS * 760)), line_num]
            self.write_pixel(pixel, even)

    def write_line(self, im, line_num, even):
        self.write_horiz_sync()
        self.write_back_porch(even)
        self.write_video(im, line_num, even)
        self.write_front_porch()

    def write_frame(self, im):
        # global lum_arr, chrom_arr
        even = True
        # Field 1
        for _ in range(5): self.write_long_sync()
        for _ in range(5): self.write_short_sync()
        for _ in range(17):
            self.write_blank_line(even)
            even = not even
        for i in range(0, 576, 2):
            self.write_line(im, i, even)
            even = not even
        for _ in range(5): self.write_short_sync()

        even = not even
        
        # Field 2
        for _ in range(5): self.write_long_sync()
        for _ in range(5): self.write_short_sync()
        self.lum_arr += [[LEVEL_BLACK, 0]] * self.t2n(TIME_LINE / 2) * self.t2n(TIME_PIXEL)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n(TIME_LINE / 2) * self.t2n(TIME_PIXEL)
        for _ in range(17):
            self.write_blank_line(even)
            even = not even
        for i in range(1, 576, 2):
            self.write_line(im, i, even)
            even = not even
        self.write_horiz_sync()
        self.write_back_porch(even)
        even = not even
        self.lum_arr += [[LEVEL_BLACK, 0]] * self.t2n(TIME_LINE/2 - TIME_H_SYNC - TIME_BP) * self.t2n(TIME_PIXEL)
        if self.include_chroma:
            self.chrom_arr += [[0, 0]] * self.t2n(TIME_LINE/2 - TIME_H_SYNC - TIME_BP) * self.t2n(TIME_PIXEL)
        for _ in range(5): self.write_short_sync()


    # def write_frame(self, im):
    #     TIME_LONG_SYNC = self.get_long_sync()
    #     even = True
    #     # Field 1
    #     sync_data = np.array([[LEVEL_SYNC, 0]] * self.t2n(TIME_LONG_SYNC))
    #     self.lum_arr = np.concatenate((self.lum_arr, sync_data, sync_data, sync_data, sync_data, sync_data))
    #     if self.include_chroma:
    #         chrom_arr = np.concatenate((chrom_arr, np.zeros((self.t2n(TIME_LONG_SYNC), 2))))

    #     blank_line_data = np.array([[LEVEL_BLACK, 0]] * self.t2n(TIME_PIXEL) * VISIB_PIXELS)
    #     for _ in range(17):
    #         self.lum_arr = np.concatenate((self.lum_arr, blank_line_data))
    #         if self.include_chroma:
    #             chrom_arr = np.concatenate((chrom_arr, np.zeros((self.t2n(TIME_PIXEL) * VISIB_PIXELS, 2))))
    #         even = not even

    #     for i in range(0, 576, 2):
    #         line_data = self.write_line(im, i, even)
    #         self.lum_arr = np.concatenate((self.lum_arr, line_data))
    #         if self.include_chroma:
    #             chrom_arr = np.concatenate((chrom_arr, line_data))
    #         even = not even

    #     # Field 2
    #     self.lum_arr = np.concatenate((self.lum_arr, sync_data, sync_data, sync_data, sync_data, sync_data))
    #     if self.include_chroma:
    #         chrom_arr = np.concatenate((chrom_arr, np.zeros((self.t2n(TIME_LONG_SYNC), 2))))

    #     self.lum_arr = np.concatenate((self.lum_arr, np.array([[LEVEL_BLACK, 0]] * self.t2n(TIME_LINE / 2) * self.t2n(TIME_PIXEL))))
    #     if self.include_chroma:
    #         chrom_arr = np.concatenate((chrom_arr, np.zeros((self.t2n(TIME_LINE / 2) * self.t2n))))

    # array to samples
    def a2s(self, array):
        return struct.pack('f'*len(array), *array)
    
    def get_preamble(self):
        self.include_chroma=False
        im = np.zeros((760, 576, 4), dtype=np.uint8)
        self.write_frame(im)
        self.lum_arr = self.m2a(self.lum_arr)
        return np.array(self.lum_arr)
        # return self.lum_arr

    def mainFunction(self):
        # global lum_arr, chrom_arr
        # if len(sys.argv) < 2:
        #     print("Usage: " + sys.argv[0] + " <input_filename> [output_filename]")
        #     return
        # input_filename = sys.argv[1]
        # input_filename = "/home/khaled/Pictures/Screenshot from 2025-06-14 16-57-24.png"
    # 760*576
        # tempIm = np.random.rand(760, 576)
        # write_frame(tempIm)
        # im = Image.open(input_filename).load()
        
        batch_lum_arr = []
        batch_chrom_arr = []

        for i in range(self.num_of_frames):
            self.lum_arr = []
            self.chrom_arr = []
            im = np.random.randint(0, 256, size=(760, 576, 4), dtype=np.uint8)
            self.write_frame(im)
            self.lum_arr = self.m2a(self.lum_arr)
            
            # append to local batch instead of persistent history
            batch_lum_arr.append(self.lum_arr)
            
            if self.include_chroma:
                self.chrom_arr = self.m2a(self.chrom_arr)
                batch_chrom_arr.append(self.chrom_arr)

        # sample creation from local batch
        samples = sum(batch_lum_arr, [])
        return np.array(samples)
        # samples = self.a2s(chrom_arr)
        # with open("uv.out", "wb") as f:
        #     f.write(samples)

        # exit()
    def generate_signals(self, fs=SAMP_RATE, num_of_frames=10, include_chroma=True, save_sig=False):
        """Generate one or more PAL composite-colour frames at 13.5 MHz."""
        if float(fs) != self.SAMP_RATE:
            raise ValueError("PAL composite generation requires the 13.5 MHz sample rate")
        frame_count = int(round(num_of_frames))
        if frame_count < 1:
            return np.empty(0, dtype=np.float32)
        return np.concatenate([
            self.generate_composite_frame(include_chroma=include_chroma)
            for _ in range(frame_count)
        ])

if __name__ == "__main__" :
    palSignalGenerator = PalSignalGenerator()
    samples = palSignalGenerator.generate_signals()
    tempSamples = samples
