# ABOUTME: Frequency spectrum of 3-axis acceleration.
# ABOUTME: sampling_frequency must match the rate the data was recorded at.
import numpy as np
from scipy.fftpack import fft


def convert_to_freq_domain(x, y, z, sampling_frequency=20):
    spectrum = []
    for values in (x, y, z):
        n = len(values)
        spectrum.append(np.fft.rfftfreq(n, 1.0 / sampling_frequency)[1:n // 2])
        spectrum.append((2.0 / n * np.abs(fft(values)[0:n // 2]))[1:])
    return tuple(spectrum)
