# Benchmark results

Server pinned to CPUs 0,1; k6 on CPUs 2,3. Sorted by success RPS (descending). Latencies in ms (k6 `http_req_duration`). CPU% is summed over the server process tree (100% = one core, max 200%); k6 CPU% likewise (k6 pinned to 2 cores, so values near 200% mean the load generator is saturated).

- **achieved RPS**: completed requests / offered-load window; **success RPS**: excluding failed (non-200 / timeout / reset); **dropped**: k6 iterations that could not start (arrival rate not met, usually server saturation or VU cap).

Environment: python 3.13.18, fastapi 0.165.2, uvicorn 0.56.0, granian 2.8.10, gunicorn 27.0.1, uvloop 0.23.0, k6 k6 v1.4.2 (commit/5b725e8a6a, go1.25.4, linux/amd64)  
Limits: nofile=20000, somaxconn=4096, ports=32768	60999

## sequential - /ok

| # | config | server | iface | loop | target | achieved | success | err % | dropped | p50 | p90 | p99 | max | avg CPU % | k6 CPU % | max RSS MB |
|--:|---|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | uvicorn-asgi-uvloop-httptools | uvicorn | asgi | uvloop | 10,000 | 9,938 | 9,938 | 0.00 | 1,851 | 0.2 | 12.4 | 55.1 | 102.7 | 95 | 125 | 144 |
| 2 | uvicorn-asgi-asyncio-httptools | uvicorn | asgi | asyncio | 10,000 | 9,888 | 9,888 | 0.00 | 3,348 | 0.2 | 13.5 | 61.2 | 100.8 | 100 | 129 | 141 |
| 3 | gunicorn-asgi-native-uvloop | gunicorn | asgi | uvloop | 10,000 | 9,879 | 9,879 | 0.00 | 3,641 | 0.2 | 17.0 | 66.2 | 115.8 | 105 | 129 | 138 |
| 4 | uvicorn-asgi-zuvloop-httptools | uvicorn | asgi | zuvloop | 10,000 | 9,853 | 9,853 | 0.00 | 4,419 | 0.2 | 16.5 | 66.0 | 111.2 | 82 | 128 | 142 |
| 5 | gunicorn-asgi-native-asyncio | gunicorn | asgi | asyncio | 10,000 | 9,843 | 9,843 | 0.00 | 4,701 | 0.2 | 17.4 | 67.0 | 106.8 | 113 | 132 | 133 |
| 6 | gunicorn-uvicorn-worker | gunicorn | asgi | uvloop | 10,000 | 9,834 | 9,834 | 0.00 | 4,644 | 0.2 | 16.4 | 65.9 | 102.7 | 97 | 132 | 134 |
| 7 | uvicorn-asgi-asyncio-h11 | uvicorn | asgi | asyncio | 10,000 | 9,804 | 9,804 | 0.00 | 5,887 | 0.7 | 22.7 | 69.2 | 123.6 | 152 | 126 | 140 |
| 8 | gunicorn-uvicorn-h11-worker | gunicorn | asgi | asyncio | 10,000 | 9,803 | 9,803 | 0.00 | 5,916 | 0.6 | 25.8 | 78.7 | 223.2 | 153 | 129 | 131 |
| 9 | granian-asgi-rloop | granian | asgi | rloop | 10,000 | 9,789 | 9,789 | 0.00 | 6,330 | 0.5 | 17.9 | 71.1 | 144.4 | 118 | 132 | 158 |
| 10 | uvicorn-asgi-uvloop-h11 | uvicorn | asgi | uvloop | 10,000 | 9,773 | 9,773 | 0.00 | 6,815 | 0.5 | 24.4 | 85.9 | 338.6 | 144 | 126 | 145 |
| 11 | granian-asgi-uvloop | granian | asgi | uvloop | 10,000 | 9,762 | 9,762 | 0.00 | 7,138 | 0.5 | 18.1 | 70.5 | 132.8 | 121 | 133 | 159 |
| 12 | granian-asgi-asyncio | granian | asgi | asyncio | 10,000 | 9,693 | 9,693 | 0.00 | 9,218 | 0.6 | 21.6 | 81.6 | 149.9 | 124 | 133 | 157 |
| 13 | uvicorn-asgi-zuvloop-zttp | uvicorn | asgi | zuvloop | 10,000 | 9,687 | 9,687 | 0.00 | 8,972 | 0.3 | 20.8 | 76.1 | 134.4 | 87 | 137 | 143 |
| 14 | uvicorn-asgi-uvloop-zttp | uvicorn | asgi | uvloop | 10,000 | 9,644 | 9,644 | 0.00 | 10,699 | 0.3 | 23.4 | 81.9 | 138.0 | 98 | 140 | 146 |

## sequential - /sleep/250

| # | config | server | iface | loop | target | achieved | success | err % | dropped | p50 | p90 | p99 | max | avg CPU % | k6 CPU % | max RSS MB |
|--:|---|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | granian-asgi-rloop | granian | asgi | rloop | 10,000 | 9,019 | 9,019 | 0.00 | 29,431 | 262.2 | 416.3 | 683.3 | 955.1 | 124 | 128 | 266 |
| 2 | gunicorn-uvicorn-worker | gunicorn | asgi | uvloop | 10,000 | 9,000 | 9,000 | 0.00 | 29,992 | 279.6 | 428.9 | 725.9 | 978.7 | 131 | 119 | 215 |
| 3 | granian-asgi-asyncio | granian | asgi | asyncio | 10,000 | 8,951 | 8,951 | 0.00 | 31,481 | 277.8 | 458.9 | 692.3 | 895.9 | 139 | 129 | 280 |
| 4 | granian-asgi-uvloop | granian | asgi | uvloop | 10,000 | 8,823 | 8,823 | 0.00 | 34,259 | 284.9 | 478.0 | 784.2 | 990.5 | 137 | 132 | 286 |
| 5 | uvicorn-asgi-asyncio-httptools | uvicorn | asgi | asyncio | 10,000 | 8,811 | 8,811 | 0.00 | 35,659 | 286.9 | 480.6 | 696.8 | 1,048.1 | 134 | 123 | 228 |
| 6 | uvicorn-asgi-uvloop-h11 | uvicorn | asgi | uvloop | 10,000 | 8,744 | 8,744 | 0.00 | 37,689 | 335.6 | 528.6 | 752.4 | 1,157.2 | 166 | 122 | 225 |
| 7 | uvicorn-asgi-uvloop-httptools | uvicorn | asgi | uvloop | 10,000 | 8,717 | 8,717 | 0.00 | 38,494 | 296.3 | 532.0 | 775.6 | 1,083.1 | 136 | 133 | 228 |
| 8 | uvicorn-asgi-zuvloop-httptools | uvicorn | asgi | zuvloop | 10,000 | 8,686 | 8,686 | 0.00 | 39,413 | 299.2 | 526.3 | 755.8 | 1,046.0 | 129 | 126 | 228 |
| 9 | gunicorn-asgi-native-uvloop | gunicorn | asgi | uvloop | 10,000 | 8,666 | 8,666 | 0.00 | 40,029 | 335.6 | 537.5 | 756.3 | 994.2 | 153 | 122 | 259 |
| 10 | uvicorn-asgi-uvloop-zttp | uvicorn | asgi | uvloop | 10,000 | 8,620 | 8,620 | 0.00 | 41,396 | 312.2 | 501.8 | 766.3 | 1,024.6 | 137 | 128 | 227 |
| 11 | uvicorn-asgi-zuvloop-zttp | uvicorn | asgi | zuvloop | 10,000 | 8,620 | 8,620 | 0.00 | 41,406 | 290.8 | 513.6 | 724.1 | 989.1 | 126 | 127 | 226 |
| 12 | gunicorn-asgi-native-asyncio | gunicorn | asgi | asyncio | 10,000 | 8,548 | 8,548 | 0.00 | 43,140 | 344.1 | 551.3 | 753.9 | 1,009.9 | 154 | 120 | 258 |
| 13 | gunicorn-uvicorn-h11-worker | gunicorn | asgi | asyncio | 10,000 | 8,055 | 8,055 | 0.00 | 58,352 | 412.2 | 581.5 | 765.7 | 1,173.0 | 171 | 119 | 214 |
| 14 | uvicorn-asgi-asyncio-h11 | uvicorn | asgi | asyncio | 10,000 | 7,858 | 7,858 | 0.00 | 64,257 | 431.4 | 614.9 | 858.8 | 1,265.8 | 174 | 115 | 224 |

## sequential - /sleep/1000

| # | config | server | iface | loop | target | achieved | success | err % | dropped | p50 | p90 | p99 | max | avg CPU % | k6 CPU % | max RSS MB |
|--:|---|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | granian-asgi-uvloop | granian | asgi | uvloop | 10,000 | 8,387 | 8,387 | 0.00 | 48,402 | 1,154.2 | 1,600.2 | 2,267.6 | 2,841.0 | 134 | 137 | 586 |
| 2 | granian-asgi-rloop | granian | asgi | rloop | 10,000 | 8,175 | 8,175 | 0.00 | 48,829 | 1,112.6 | 1,722.9 | 2,481.1 | 3,228.5 | 119 | 137 | 577 |
| 3 | granian-asgi-asyncio | granian | asgi | asyncio | 10,000 | 8,003 | 8,003 | 0.00 | 59,916 | 1,241.4 | 2,216.6 | 2,777.8 | 3,506.8 | 130 | 138 | 571 |
| 4 | uvicorn-asgi-asyncio-httptools | uvicorn | asgi | asyncio | 10,000 | 7,878 | 7,878 | 0.00 | 63,654 | 1,363.4 | 1,889.7 | 2,465.6 | 3,186.6 | 144 | 122 | 461 |
| 5 | uvicorn-asgi-zuvloop-zttp | uvicorn | asgi | zuvloop | 10,000 | 7,478 | 7,478 | 0.00 | 68,767 | 1,426.2 | 2,100.7 | 2,569.6 | 3,556.1 | 133 | 132 | 447 |
| 6 | uvicorn-asgi-uvloop-zttp | uvicorn | asgi | uvloop | 10,000 | 7,460 | 7,460 | 0.00 | 76,205 | 1,440.1 | 2,048.0 | 2,452.2 | 3,432.2 | 145 | 120 | 442 |
| 7 | uvicorn-asgi-zuvloop-httptools | uvicorn | asgi | zuvloop | 10,000 | 7,449 | 7,449 | 0.00 | 76,528 | 1,439.9 | 2,069.5 | 2,474.0 | 3,293.2 | 128 | 136 | 456 |
| 8 | gunicorn-uvicorn-worker | gunicorn | asgi | uvloop | 10,000 | 7,442 | 7,442 | 0.00 | 67,492 | 1,424.8 | 2,061.5 | 2,444.8 | 3,503.1 | 134 | 132 | 440 |
| 9 | uvicorn-asgi-uvloop-httptools | uvicorn | asgi | uvloop | 10,000 | 7,401 | 7,401 | 0.00 | 77,960 | 1,427.4 | 2,118.1 | 2,819.9 | 3,631.1 | 137 | 126 | 451 |
| 10 | gunicorn-asgi-native-uvloop | gunicorn | asgi | uvloop | 10,000 | 7,215 | 7,164 | 0.71 | 83,536 | 1,571.2 | 2,033.1 | 3,047.9 | 9,503.8 | 132 | 103 | 560 |
| 11 | uvicorn-asgi-uvloop-h11 | uvicorn | asgi | uvloop | 10,000 | 6,794 | 6,794 | 0.00 | 96,166 | 1,707.6 | 2,262.8 | 2,862.8 | 10,000.6 | 156 | 115 | 442 |
| 12 | gunicorn-asgi-native-asyncio | gunicorn | asgi | asyncio | 10,000 | 6,560 | 6,560 | 0.00 | 103,204 | 1,844.1 | 2,522.7 | 3,005.4 | 3,722.7 | 157 | 112 | 580 |
| 13 | gunicorn-uvicorn-h11-worker | gunicorn | asgi | asyncio | 10,000 | 6,507 | 6,507 | 0.00 | 104,792 | 1,878.5 | 2,400.9 | 2,725.9 | 3,633.1 | 156 | 117 | 439 |
| 14 | uvicorn-asgi-asyncio-h11 | uvicorn | asgi | asyncio | 10,000 | 6,338 | 6,338 | 0.00 | 109,873 | 1,895.5 | 2,514.0 | 3,266.1 | 4,286.3 | 158 | 114 | 449 |

## mixed - /ok

| # | config | server | iface | loop | target | achieved | success | err % | dropped | p50 | p90 | p99 | max | avg CPU % | k6 CPU % | max RSS MB |
|--:|---|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | uvicorn-asgi-asyncio-httptools | uvicorn | asgi | asyncio | 3,000 | 2,612 | 2,612 | 0.00 | 11,628 | 2.0 | 76.5 | 361.5 | 908.1 | 130 | 120 | 255 |
| 2 | granian-asgi-uvloop | granian | asgi | uvloop | 3,000 | 2,595 | 2,595 | 0.00 | 12,138 | 1.8 | 54.5 | 376.7 | 858.8 | 127 | 124 | 310 |
| 3 | gunicorn-uvicorn-worker | gunicorn | asgi | uvloop | 3,000 | 2,585 | 2,585 | 0.00 | 12,446 | 1.5 | 82.2 | 363.9 | 875.5 | 120 | 123 | 246 |
| 4 | uvicorn-asgi-zuvloop-httptools | uvicorn | asgi | zuvloop | 3,000 | 2,553 | 2,553 | 0.00 | 13,612 | 1.9 | 104.0 | 362.3 | 845.6 | 118 | 128 | 258 |
| 5 | uvicorn-asgi-uvloop-h11 | uvicorn | asgi | uvloop | 3,000 | 2,542 | 2,542 | 0.00 | 13,741 | 27.3 | 132.2 | 394.2 | 927.8 | 162 | 120 | 254 |
| 6 | gunicorn-asgi-native-uvloop | gunicorn | asgi | uvloop | 3,000 | 2,531 | 2,531 | 0.00 | 14,077 | 9.3 | 139.1 | 375.6 | 831.4 | 143 | 121 | 298 |
| 7 | uvicorn-asgi-uvloop-httptools | uvicorn | asgi | uvloop | 3,000 | 2,527 | 2,527 | 0.00 | 14,200 | 1.2 | 65.1 | 419.8 | 978.8 | 116 | 120 | 257 |
| 8 | uvicorn-asgi-uvloop-zttp | uvicorn | asgi | uvloop | 3,000 | 2,524 | 2,524 | 0.00 | 14,293 | 5.0 | 100.4 | 388.3 | 865.5 | 132 | 127 | 260 |
| 9 | granian-asgi-asyncio | granian | asgi | asyncio | 3,000 | 2,511 | 2,511 | 0.00 | 14,662 | 5.9 | 86.2 | 394.4 | 970.6 | 137 | 132 | 315 |
| 10 | uvicorn-asgi-zuvloop-zttp | uvicorn | asgi | zuvloop | 3,000 | 2,497 | 2,497 | 0.00 | 15,066 | 3.4 | 127.9 | 352.4 | 978.7 | 122 | 129 | 262 |
| 11 | granian-asgi-rloop | granian | asgi | rloop | 3,000 | 2,492 | 2,492 | 0.00 | 15,231 | 3.2 | 72.0 | 415.8 | 937.7 | 127 | 128 | 312 |
| 12 | gunicorn-asgi-native-asyncio | gunicorn | asgi | asyncio | 3,000 | 2,437 | 2,437 | 0.00 | 16,898 | 23.4 | 184.8 | 376.8 | 816.5 | 156 | 121 | 302 |
| 13 | gunicorn-uvicorn-h11-worker | gunicorn | asgi | asyncio | 3,000 | 2,356 | 2,356 | 0.00 | 19,316 | 54.5 | 169.4 | 365.0 | 937.7 | 166 | 120 | 251 |
| 14 | uvicorn-asgi-asyncio-h11 | uvicorn | asgi | asyncio | 3,000 | 2,202 | 2,202 | 0.00 | 23,946 | 71.4 | 220.9 | 441.9 | 791.2 | 168 | 119 | 261 |

## mixed - /sleep/250

| # | config | server | iface | loop | target | achieved | success | err % | dropped | p50 | p90 | p99 | max | avg CPU % | k6 CPU % | max RSS MB |
|--:|---|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | granian-asgi-uvloop | granian | asgi | uvloop | 3,000 | 2,784 | 2,784 | 0.00 | 6,478 | 256.9 | 435.6 | 675.5 | 931.8 | 127 | 124 | 310 |
| 2 | uvicorn-asgi-asyncio-httptools | uvicorn | asgi | asyncio | 3,000 | 2,770 | 2,770 | 0.00 | 6,863 | 266.0 | 484.0 | 694.0 | 1,063.4 | 130 | 120 | 255 |
| 3 | gunicorn-asgi-native-uvloop | gunicorn | asgi | uvloop | 3,000 | 2,734 | 2,734 | 0.00 | 7,974 | 288.8 | 482.2 | 710.9 | 975.9 | 143 | 121 | 298 |
| 4 | gunicorn-uvicorn-worker | gunicorn | asgi | uvloop | 3,000 | 2,726 | 2,726 | 0.00 | 8,218 | 268.8 | 470.0 | 712.7 | 962.1 | 120 | 123 | 246 |
| 5 | uvicorn-asgi-uvloop-httptools | uvicorn | asgi | uvloop | 3,000 | 2,713 | 2,713 | 0.00 | 8,625 | 264.2 | 462.0 | 734.6 | 1,021.4 | 116 | 120 | 257 |
| 6 | uvicorn-asgi-uvloop-zttp | uvicorn | asgi | uvloop | 3,000 | 2,709 | 2,709 | 0.00 | 8,726 | 282.8 | 491.3 | 799.9 | 1,025.8 | 132 | 127 | 260 |
| 7 | uvicorn-asgi-zuvloop-httptools | uvicorn | asgi | zuvloop | 3,000 | 2,701 | 2,701 | 0.00 | 8,967 | 270.7 | 492.5 | 770.2 | 1,324.7 | 118 | 128 | 258 |
| 8 | granian-asgi-asyncio | granian | asgi | asyncio | 3,000 | 2,676 | 2,676 | 0.00 | 9,712 | 271.2 | 448.9 | 708.3 | 1,170.3 | 137 | 132 | 315 |
| 9 | granian-asgi-rloop | granian | asgi | rloop | 3,000 | 2,650 | 2,650 | 0.00 | 10,488 | 263.1 | 439.3 | 736.7 | 1,185.6 | 127 | 128 | 312 |
| 10 | uvicorn-asgi-uvloop-h11 | uvicorn | asgi | uvloop | 3,000 | 2,650 | 2,650 | 0.00 | 10,509 | 344.4 | 545.2 | 771.2 | 1,280.4 | 162 | 120 | 254 |
| 11 | uvicorn-asgi-zuvloop-zttp | uvicorn | asgi | zuvloop | 3,000 | 2,623 | 2,623 | 0.00 | 11,340 | 276.5 | 525.3 | 722.3 | 1,060.9 | 122 | 129 | 262 |
| 12 | gunicorn-asgi-native-asyncio | gunicorn | asgi | asyncio | 3,000 | 2,606 | 2,606 | 0.00 | 11,813 | 345.7 | 532.2 | 802.9 | 1,077.3 | 156 | 121 | 302 |
| 13 | gunicorn-uvicorn-h11-worker | gunicorn | asgi | asyncio | 3,000 | 2,463 | 2,463 | 0.00 | 16,115 | 401.3 | 613.3 | 820.4 | 1,272.3 | 166 | 120 | 251 |
| 14 | uvicorn-asgi-asyncio-h11 | uvicorn | asgi | asyncio | 3,000 | 2,359 | 2,359 | 0.00 | 19,231 | 428.1 | 667.1 | 946.9 | 1,256.3 | 168 | 119 | 261 |

## mixed - /sleep/1000

| # | config | server | iface | loop | target | achieved | success | err % | dropped | p50 | p90 | p99 | max | avg CPU % | k6 CPU % | max RSS MB |
|--:|---|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | gunicorn-uvicorn-worker | gunicorn | asgi | uvloop | 3,000 | 2,904 | 2,904 | 0.00 | 2,878 | 1,021.6 | 1,283.6 | 1,504.9 | 1,676.5 | 120 | 123 | 246 |
| 2 | granian-asgi-uvloop | granian | asgi | uvloop | 3,000 | 2,900 | 2,900 | 0.00 | 2,996 | 1,011.1 | 1,254.8 | 1,430.5 | 1,732.2 | 127 | 124 | 310 |
| 3 | granian-asgi-asyncio | granian | asgi | asyncio | 3,000 | 2,892 | 2,892 | 0.00 | 3,237 | 1,030.4 | 1,272.6 | 1,498.1 | 1,824.4 | 137 | 132 | 315 |
| 4 | uvicorn-asgi-zuvloop-zttp | uvicorn | asgi | zuvloop | 3,000 | 2,889 | 2,889 | 0.00 | 3,323 | 1,056.2 | 1,308.5 | 1,480.9 | 1,762.8 | 122 | 129 | 262 |
| 5 | granian-asgi-rloop | granian | asgi | rloop | 3,000 | 2,882 | 2,882 | 0.00 | 3,547 | 1,020.8 | 1,293.8 | 1,540.6 | 1,765.4 | 127 | 128 | 312 |
| 6 | uvicorn-asgi-uvloop-httptools | uvicorn | asgi | uvloop | 3,000 | 2,880 | 2,880 | 0.00 | 3,609 | 1,021.1 | 1,306.5 | 1,485.9 | 1,766.5 | 116 | 120 | 257 |
| 7 | gunicorn-asgi-native-uvloop | gunicorn | asgi | uvloop | 3,000 | 2,872 | 2,872 | 0.00 | 3,840 | 1,042.2 | 1,280.5 | 1,510.3 | 1,672.7 | 143 | 121 | 298 |
| 8 | uvicorn-asgi-uvloop-zttp | uvicorn | asgi | uvloop | 3,000 | 2,866 | 2,866 | 0.00 | 4,024 | 1,046.6 | 1,319.1 | 1,579.2 | 1,795.4 | 132 | 127 | 260 |
| 9 | gunicorn-uvicorn-h11-worker | gunicorn | asgi | asyncio | 3,000 | 2,859 | 2,859 | 0.00 | 4,220 | 1,143.9 | 1,412.7 | 1,568.9 | 1,883.2 | 166 | 120 | 251 |
| 10 | uvicorn-asgi-asyncio-httptools | uvicorn | asgi | asyncio | 3,000 | 2,854 | 2,854 | 0.00 | 4,376 | 1,025.4 | 1,311.4 | 1,491.5 | 1,800.4 | 130 | 120 | 255 |
| 11 | gunicorn-asgi-native-asyncio | gunicorn | asgi | asyncio | 3,000 | 2,842 | 2,842 | 0.00 | 4,748 | 1,092.7 | 1,320.3 | 1,579.4 | 1,962.9 | 156 | 121 | 302 |
| 12 | uvicorn-asgi-zuvloop-httptools | uvicorn | asgi | zuvloop | 3,000 | 2,829 | 2,829 | 0.00 | 5,128 | 1,033.8 | 1,285.5 | 1,553.3 | 1,875.5 | 118 | 128 | 258 |
| 13 | uvicorn-asgi-asyncio-h11 | uvicorn | asgi | asyncio | 3,000 | 2,822 | 2,822 | 0.00 | 5,340 | 1,216.0 | 1,445.9 | 1,650.2 | 1,980.5 | 168 | 119 | 261 |
| 14 | uvicorn-asgi-uvloop-h11 | uvicorn | asgi | uvloop | 3,000 | 2,822 | 2,822 | 0.00 | 5,353 | 1,111.5 | 1,344.1 | 1,540.7 | 4,238.6 | 162 | 120 | 254 |
