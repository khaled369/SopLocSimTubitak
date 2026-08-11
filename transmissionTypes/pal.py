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
    FPS_I = 50
    SAMP_RATE = 13.5e6              # class variable for default sample rate

    def __init__(self):
        self.complete_lum_arr = []
        self.complete_chrom_arr = []
        self.lum_arr = []
        self.chrom_arr = []
        self.include_chroma=False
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
    def generate_signals(self, fs=SAMP_RATE, num_of_frames=10, include_chroma=False, save_sig=False):
        """ Generate PAL IQ samples. Should be called after initializing the class."""
        global SAMP_RATE
        if fs != SAMP_RATE:
            print("Warning: Changing sample rate from default value may lead to unexpected results!")
        SAMP_RATE = fs
        self.include_chroma = include_chroma
        self.num_of_frames = round(num_of_frames)
        return self.mainFunction()

if __name__ == "__main__" :
    palSignalGenerator = PalSignalGenerator()
    samples = palSignalGenerator.generate_signals()
    tempSamples = samples