# HOLDOUT PASS

Frozen low rule: half_cooling.
Only HOLDOUT decides the verdict. DEV was used for selection.

## HOLDOUT highs PASS

1. Pooled 10% lower (PASS) 1.445 C (2.601 F) to 1.277 C (2.299 F) (-11.62%), 95% CI [-0.2292, -0.1145] C ([-0.4126, -0.2061] F)
2. Three quarters of stations (PASS) 39/44 (88.6%)
3. Few stations hurt (PASS) 2/44 (4.5%), worst +13.65%
4. Leads 1, 3 and 5 (PASS) lead 1: 1.346 C (2.422 F) to 1.204 C (2.167 F) (-10.55%), lead 3: 1.403 C (2.526 F) to 1.252 C (2.253 F) (-10.79%), lead 5: 1.665 C (2.997 F) to 1.433 C (2.579 F) (-13.95%)
5. Beat every raw model (PASS) 1.277 C (2.299 F)

First against raw models at 32/44 stations (72.7%).

Raw model | Rows | Mean absolute miss
:---|---:|---:
ecmwf_ifs | 11069 | 1.748 C (3.147 F)
ecmwf_aifs025_single | 11069 | 1.913 C (3.444 F)
gfs_seamless | 11069 | 1.978 C (3.560 F)
gem_seamless | 11069 | 1.676 C (3.017 F)
icon_seamless | 10855 | 1.471 C (2.647 F)
ukmo_seamless | 11069 | 1.729 C (3.111 F)
jma_seamless | 9785 | 1.849 C (3.328 F)
cma_grapes_global | 5817 | 1.924 C (3.464 F)
meteofrance_seamless | 7014 | 2.190 C (3.942 F)

Scope | Method | Rows | Mean absolute miss | Lean | Within 2 C (3.6 F)
:---|:---|---:|---:|---:|---:
pooled | plain | 11069 | 1.445 C (2.601 F) | -0.423 C (-0.762 F) | 74.4%
pooled | weighted | 11069 | 1.277 C (2.299 F) | -0.174 C (-0.313 F) | 79.3%
group coast | plain | 5080 | 1.103 C (1.986 F) | -0.576 C (-1.036 F) | 84.6%
group coast | weighted | 5080 | 0.960 C (1.729 F) | -0.175 C (-0.316 F) | 88.9%
group inland | plain | 4278 | 1.848 C (3.327 F) | -0.161 C (-0.290 F) | 61.9%
group inland | weighted | 4278 | 1.694 C (3.049 F) | -0.251 C (-0.452 F) | 65.9%
group north | plain | 1711 | 1.452 C (2.614 F) | -0.628 C (-1.130 F) | 75.7%
group north | weighted | 1711 | 1.177 C (2.118 F) | +0.023 C (+0.041 F) | 84.0%
lead 1 | plain | 2467 | 1.346 C (2.422 F) | -0.045 C (-0.082 F) | 77.1%
lead 1 | weighted | 2467 | 1.204 C (2.167 F) | -0.071 C (-0.127 F) | 80.2%
lead 2 | plain | 2337 | 1.348 C (2.427 F) | -0.256 C (-0.461 F) | 77.2%
lead 2 | weighted | 2337 | 1.202 C (2.164 F) | -0.128 C (-0.230 F) | 81.9%
lead 3 | plain | 2210 | 1.403 C (2.526 F) | -0.390 C (-0.701 F) | 76.4%
lead 3 | weighted | 2210 | 1.252 C (2.253 F) | -0.196 C (-0.353 F) | 79.6%
lead 4 | plain | 2089 | 1.508 C (2.715 F) | -0.690 C (-1.242 F) | 72.1%
lead 4 | weighted | 2089 | 1.329 C (2.392 F) | -0.223 C (-0.401 F) | 78.0%
lead 5 | plain | 1966 | 1.665 C (2.997 F) | -0.852 C (-1.533 F) | 68.1%
lead 5 | weighted | 1966 | 1.433 C (2.579 F) | -0.282 C (-0.507 F) | 75.8%
lead 6 | plain | 1837 | 1.903 C (3.425 F) | -1.231 C (-2.216 F) | 61.6%
lead 6 | weighted | 1837 | 1.571 C (2.827 F) | -0.332 C (-0.598 F) | 70.9%
lead 7 | plain | 1703 | 2.066 C (3.719 F) | -1.392 C (-2.506 F) | 58.4%
lead 7 | weighted | 1703 | 1.739 C (3.131 F) | -0.356 C (-0.641 F) | 67.1%

## HOLDOUT lows PASS

1. Pooled 10% lower (PASS) 1.555 C (2.800 F) to 1.290 C (2.322 F) (-17.06%), 95% CI [-0.2960, -0.2387] C ([-0.5327, -0.4296] F)
2. Three quarters of stations (PASS) 42/44 (95.5%)
3. Few stations hurt (PASS) 0/44 (0.0%), worst +1.69%
4. Leads 1, 3 and 5 (PASS) lead 1: 1.455 C (2.619 F) to 1.164 C (2.095 F) (-20.00%), lead 3: 1.500 C (2.701 F) to 1.243 C (2.237 F) (-17.16%), lead 5: 1.774 C (3.193 F) to 1.528 C (2.750 F) (-13.89%)
5. Beat every raw model (PASS) 1.290 C (2.322 F)

First against raw models at 38/44 stations (86.4%).

Raw model | Rows | Mean absolute miss
:---|---:|---:
ecmwf_ifs | 11074 | 2.147 C (3.864 F)
ecmwf_aifs025_single | 11074 | 1.827 C (3.288 F)
gfs_seamless | 11074 | 1.997 C (3.595 F)
gem_seamless | 11074 | 1.976 C (3.556 F)
icon_seamless | 10860 | 1.964 C (3.536 F)
ukmo_seamless | 11074 | 2.191 C (3.944 F)
jma_seamless | 9790 | 2.193 C (3.947 F)
cma_grapes_global | 5820 | 2.592 C (4.666 F)
meteofrance_seamless | 7017 | 2.746 C (4.942 F)

Scope | Method | Rows | Mean absolute miss | Lean | Within 2 C (3.6 F)
:---|:---|---:|---:|---:|---:
pooled | plain | 11074 | 1.555 C (2.800 F) | +0.226 C (+0.407 F) | 71.8%
pooled | weighted | 11074 | 1.290 C (2.322 F) | +0.089 C (+0.161 F) | 79.2%
group coast | plain | 5080 | 1.226 C (2.206 F) | +0.185 C (+0.333 F) | 82.0%
group coast | weighted | 5080 | 0.978 C (1.761 F) | +0.184 C (+0.330 F) | 89.4%
group inland | plain | 4283 | 1.818 C (3.273 F) | +0.223 C (+0.401 F) | 63.6%
group inland | weighted | 4283 | 1.595 C (2.870 F) | -0.116 C (-0.209 F) | 69.2%
group north | plain | 1711 | 1.875 C (3.375 F) | +0.355 C (+0.640 F) | 61.9%
group north | weighted | 1711 | 1.453 C (2.615 F) | +0.323 C (+0.582 F) | 74.2%
lead 1 | plain | 2468 | 1.455 C (2.619 F) | +0.397 C (+0.715 F) | 75.3%
lead 1 | weighted | 2468 | 1.164 C (2.095 F) | +0.203 C (+0.366 F) | 83.4%
lead 2 | plain | 2338 | 1.438 C (2.588 F) | +0.246 C (+0.443 F) | 75.1%
lead 2 | weighted | 2338 | 1.177 C (2.118 F) | +0.101 C (+0.181 F) | 83.0%
lead 3 | plain | 2211 | 1.500 C (2.701 F) | +0.291 C (+0.523 F) | 73.0%
lead 3 | weighted | 2211 | 1.243 C (2.237 F) | +0.135 C (+0.243 F) | 80.4%
lead 4 | plain | 2090 | 1.658 C (2.984 F) | +0.119 C (+0.214 F) | 69.0%
lead 4 | weighted | 2090 | 1.392 C (2.506 F) | +0.013 C (+0.024 F) | 76.2%
lead 5 | plain | 1967 | 1.774 C (3.193 F) | +0.028 C (+0.050 F) | 65.0%
lead 5 | weighted | 1967 | 1.528 C (2.750 F) | -0.038 C (-0.069 F) | 71.5%
lead 6 | plain | 1838 | 1.834 C (3.301 F) | -0.007 C (-0.012 F) | 63.7%
lead 6 | weighted | 1838 | 1.667 C (3.000 F) | -0.461 C (-0.830 F) | 67.3%
lead 7 | plain | 1704 | 1.954 C (3.518 F) | -0.186 C (-0.335 F) | 61.1%
lead 7 | weighted | 1704 | 1.782 C (3.207 F) | -0.525 C (-0.946 F) | 65.9%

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
