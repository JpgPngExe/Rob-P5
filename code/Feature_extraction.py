import numpy as np
from numba import njit
from time import perf_counter

@njit(nogil=True, cache=True)
def feature_extraction(window, threshold_wamp, threshold_ssc):
    features = np.zeros((window.shape[0], 4))
    for idx, channel in enumerate(window):
        mav = np.mean(np.abs(channel)) #Mean absolute value
        #Wilson Amplitude

        wamp = 0
        for i in range(len(channel) -1):
            if (np.abs(channel[i] - channel[i+1])) > threshold_wamp:
                wamp +=1
                
        ssc = 0 
        # Slope sign change
        for i in range(1, len(channel) - 1):
            if ((channel[i] - channel[i-1]) * (channel[i] - channel[i+1])) >= threshold_ssc:
                ssc +=1

        #wavefrom length
        #wl = np.sum(np.abs(np.diff(channel)))
        wl = 0.0
        for i in range(len(channel) - 1):
            wl += abs(channel[i] - channel[i+1])

        features[idx] = [mav, wamp, ssc, wl]

    return features

# window = np.random.randn(8,100)
# start = perf_counter()
# feature_extraction(window)
# end = perf_counter()
# print(f"Time: {(end - start)*1000:.3f} ms")
# start = perf_counter()
# features = feature_extraction(window)
# end = perf_counter()
# print(f"Time: {(end - start)*1000:.3f} ms")
# print(features.shape)
# print(features) 
# # window = np.random.randn(8,10000)
# # feature_extraction(window)  # warmup

# N = 1000

# start = perf_counter()

# for _ in range(N):
#     window = np.random.randn(8,10000)
#     feature_extraction(window)

# end = perf_counter()

# print(
#     f"{(end-start)/N*1000:.6f} ms per call"
# )