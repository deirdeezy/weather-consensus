# DEV only

## DEV highs FAIL

1. Pooled 10% lower (PASS) 1.505 C (2.709 F) to 1.345 C (2.421 F) (-10.64%), 95% CI [-0.2219, -0.1092] C ([-0.3994, -0.1966] F)
2. Three quarters of stations (FAIL) 32/43 (74.4%)
3. Few stations hurt (PASS) 0/43 (0.0%), worst +4.34%
4. Leads 1, 3 and 5 (PASS) lead 1: 1.429 C (2.572 F) to 1.274 C (2.294 F) (-10.80%), lead 3: 1.478 C (2.661 F) to 1.338 C (2.408 F) (-9.50%), lead 5: 1.673 C (3.011 F) to 1.482 C (2.667 F) (-11.42%)
5. Beat every raw model (PASS) 1.345 C (2.421 F)

First against raw models at 27/43 stations (62.8%).

Raw model | Rows | Mean absolute miss
:---|---:|---:
ecmwf_ifs | 11022 | 1.784 C (3.212 F)
ecmwf_aifs025_single | 11022 | 1.929 C (3.472 F)
gfs_seamless | 11022 | 1.970 C (3.547 F)
gem_seamless | 11022 | 1.777 C (3.199 F)
icon_seamless | 10822 | 1.569 C (2.823 F)
ukmo_seamless | 11022 | 1.757 C (3.163 F)
jma_seamless | 9748 | 1.937 C (3.486 F)
cma_grapes_global | 5803 | 2.101 C (3.782 F)
meteofrance_seamless | 6989 | 2.637 C (4.746 F)

Scope | Method | Rows | Mean absolute miss | Lean | Within 2 C (3.6 F)
:---|:---|---:|---:|---:|---:
pooled | plain | 11022 | 1.505 C (2.709 F) | -0.325 C (-0.586 F) | 73.7%
pooled | weighted | 11022 | 1.345 C (2.421 F) | -0.149 C (-0.268 F) | 77.4%
group coast | plain | 5149 | 1.291 C (2.324 F) | -0.387 C (-0.697 F) | 79.6%
group coast | weighted | 5149 | 1.083 C (1.949 F) | -0.242 C (-0.436 F) | 84.5%
group inland | plain | 4350 | 1.785 C (3.213 F) | -0.190 C (-0.341 F) | 66.0%
group inland | weighted | 4350 | 1.680 C (3.024 F) | -0.071 C (-0.128 F) | 68.1%
group north | plain | 1523 | 1.428 C (2.571 F) | -0.505 C (-0.908 F) | 76.0%
group north | weighted | 1523 | 1.274 C (2.292 F) | -0.057 C (-0.103 F) | 79.8%
lead 1 | plain | 2457 | 1.429 C (2.572 F) | +0.081 C (+0.146 F) | 75.7%
lead 1 | weighted | 2457 | 1.274 C (2.294 F) | -0.050 C (-0.090 F) | 79.4%
lead 2 | plain | 2331 | 1.434 C (2.581 F) | -0.111 C (-0.200 F) | 76.1%
lead 2 | weighted | 2331 | 1.280 C (2.305 F) | -0.106 C (-0.191 F) | 78.8%
lead 3 | plain | 2201 | 1.478 C (2.661 F) | -0.257 C (-0.463 F) | 75.1%
lead 3 | weighted | 2201 | 1.338 C (2.408 F) | -0.178 C (-0.320 F) | 77.0%
lead 4 | plain | 2076 | 1.546 C (2.782 F) | -0.658 C (-1.184 F) | 72.2%
lead 4 | weighted | 2076 | 1.379 C (2.483 F) | -0.190 C (-0.342 F) | 76.7%
lead 5 | plain | 1957 | 1.673 C (3.011 F) | -0.815 C (-1.467 F) | 68.6%
lead 5 | weighted | 1957 | 1.482 C (2.667 F) | -0.249 C (-0.448 F) | 74.3%
lead 6 | plain | 1836 | 1.900 C (3.420 F) | -1.207 C (-2.173 F) | 61.9%
lead 6 | weighted | 1836 | 1.633 C (2.939 F) | -0.333 C (-0.600 F) | 69.8%
lead 7 | plain | 1709 | 2.115 C (3.806 F) | -1.402 C (-2.524 F) | 57.2%
lead 7 | weighted | 1709 | 1.830 C (3.294 F) | -0.377 C (-0.678 F) | 64.0%

## DEV lows PASS

1. Pooled 10% lower (PASS) 1.640 C (2.952 F) to 1.358 C (2.445 F) (-17.18%), 95% CI [-0.3167, -0.2550] C ([-0.5700, -0.4591] F)
2. Three quarters of stations (PASS) 41/43 (95.3%)
3. Few stations hurt (PASS) 0/43 (0.0%), worst +5.62%
4. Leads 1, 3 and 5 (PASS) lead 1: 1.604 C (2.887 F) to 1.255 C (2.260 F) (-21.74%), lead 3: 1.607 C (2.892 F) to 1.322 C (2.380 F) (-17.70%), lead 5: 1.767 C (3.181 F) to 1.538 C (2.768 F) (-13.00%)
5. Beat every raw model (PASS) 1.358 C (2.445 F)

First against raw models at 36/43 stations (83.7%).

Raw model | Rows | Mean absolute miss
:---|---:|---:
ecmwf_ifs | 11027 | 2.128 C (3.830 F)
ecmwf_aifs025_single | 11027 | 1.986 C (3.574 F)
gfs_seamless | 11027 | 2.068 C (3.723 F)
gem_seamless | 11027 | 2.060 C (3.708 F)
icon_seamless | 10827 | 2.128 C (3.830 F)
ukmo_seamless | 11027 | 2.312 C (4.162 F)
jma_seamless | 9753 | 2.413 C (4.343 F)
cma_grapes_global | 5806 | 2.617 C (4.710 F)
meteofrance_seamless | 6992 | 3.356 C (6.041 F)

Scope | Method | Rows | Mean absolute miss | Lean | Within 2 C (3.6 F)
:---|:---|---:|---:|---:|---:
pooled | plain | 11027 | 1.640 C (2.952 F) | +0.395 C (+0.711 F) | 70.5%
pooled | weighted | 11027 | 1.358 C (2.445 F) | +0.153 C (+0.276 F) | 77.2%
group coast | plain | 5154 | 1.270 C (2.286 F) | +0.123 C (+0.221 F) | 80.4%
group coast | weighted | 5154 | 0.988 C (1.779 F) | +0.125 C (+0.225 F) | 88.6%
group inland | plain | 4350 | 1.954 C (3.518 F) | +0.545 C (+0.982 F) | 62.6%
group inland | weighted | 4350 | 1.679 C (3.023 F) | +0.061 C (+0.109 F) | 66.9%
group north | plain | 1523 | 1.993 C (3.587 F) | +0.887 C (+1.597 F) | 59.8%
group north | weighted | 1523 | 1.692 C (3.046 F) | +0.513 C (+0.923 F) | 67.8%
lead 1 | plain | 2458 | 1.604 C (2.887 F) | +0.655 C (+1.179 F) | 71.7%
lead 1 | weighted | 2458 | 1.255 C (2.260 F) | +0.300 C (+0.539 F) | 79.5%
lead 2 | plain | 2332 | 1.552 C (2.794 F) | +0.476 C (+0.857 F) | 72.7%
lead 2 | weighted | 2332 | 1.251 C (2.253 F) | +0.192 C (+0.345 F) | 79.9%
lead 3 | plain | 2202 | 1.607 C (2.892 F) | +0.483 C (+0.870 F) | 71.4%
lead 3 | weighted | 2202 | 1.322 C (2.380 F) | +0.209 C (+0.377 F) | 78.2%
lead 4 | plain | 2077 | 1.695 C (3.052 F) | +0.186 C (+0.335 F) | 68.9%
lead 4 | weighted | 2077 | 1.468 C (2.643 F) | +0.022 C (+0.040 F) | 74.5%
lead 5 | plain | 1958 | 1.767 C (3.181 F) | +0.095 C (+0.171 F) | 67.3%
lead 5 | weighted | 1958 | 1.538 C (2.768 F) | -0.000 C (-0.001 F) | 72.5%
lead 6 | plain | 1837 | 1.762 C (3.171 F) | +0.073 C (+0.132 F) | 66.7%
lead 6 | weighted | 1837 | 1.679 C (3.022 F) | -0.463 C (-0.833 F) | 68.4%
lead 7 | plain | 1710 | 1.914 C (3.446 F) | -0.129 C (-0.232 F) | 63.7%
lead 7 | weighted | 1710 | 1.827 C (3.289 F) | -0.474 C (-0.854 F) | 64.9%

